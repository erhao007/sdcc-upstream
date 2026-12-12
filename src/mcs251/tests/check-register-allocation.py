#!/usr/bin/env python3
"""Check that each MCS target uses only its architectural byte registers."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path


HIGH_MCS251_REGISTER = re.compile(
    r"^[ \t]*[a-z]+[ \t]+[^;\n]*\br(?:8|9|1[0-5])\b",
    re.IGNORECASE | re.MULTILINE,
)
INVALID_BYTE_REGISTER = re.compile(
    r"^[ \t]*[a-z]+[ \t]+[^;\n]*\br(?:1[6-9]|2[0-9]|3[01])\b",
    re.IGNORECASE | re.MULTILINE,
)
INVALID_HIGH_CJNE = re.compile(
    r"^[ \t]*cjne[ \t]+[^;\n]*\br(?:8|9|1[0-5])\b",
    re.IGNORECASE | re.MULTILINE,
)
INVALID_HIGH_CARRY_SOURCE = re.compile(
    r"^[ \t]*(?:addc|subb)[ \t]+a,[ \t]*r(?:8|9|1[0-5])[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
INVALID_HIGH_XCH = re.compile(
    r"^[ \t]*xch[ \t]+a,[ \t]*r(?:8|9|1[0-5])[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
INVALID_HIGH_DJNZ = re.compile(
    r"^[ \t]*djnz[ \t]+r(?:8|9|1[0-5])(?:[ \t]*,|\b)",
    re.IGNORECASE | re.MULTILINE,
)
ALIASED_REGISTER_ALLOCATION = re.compile(
    r"Allocated to registers[^\n]*\br1[01]\b",
    re.IGNORECASE,
)
INVALID_HIGH_BANK_ALIAS = re.compile(
    r"\bar(?:8|9|1[0-5])\b",
    re.IGNORECASE,
)
# In MCS-251 Source mode these accumulator-memory forms only encode R0-R7 as
# the high operand (or none at all): ADD/ADDC/SUBB A,Rn, ANL/ORL/XRL A,Rn,
# CJNE A,Rn, and the CJNE Rn,#imm forms.  Any emitted occurrence with an
# R8-R15 operand is an illegal instruction the assembler would reject.
INVALID_HIGH_FIXED_ACC_OP = re.compile(
    r"^[ \t]*(?:(?:add|addc|subb|anl|orl|xrl)[ \t]+a,[ \t]*|"
    r"cjne[ \t]+(?:a,[ \t]*)?)r(?:8|9|1[0-5])\b",
    re.IGNORECASE | re.MULTILINE,
)
HIGH_IMMEDIATE_BYTE_PAIRS = (
    ("wr8", "0xbc", "0xde"),
    ("wr12", "0x78", "0x9a"),
    ("wr14", "0x34", "0x56"),
)
LOW_IMMEDIATE_BYTE_PAIRS = (
    ("wr2", "0x56", "0x78"),
    ("wr4", "0x12", "0x34"),
)
REMAINING_IMMEDIATE_BYTE_PAIRS = (
    ("wr6", "0x13", "0x57"),
    ("wr0", "0xac", "0xe1"),
)


def compile_source(
    sdcc, source, port, output, extra_flags=(), assemble=False
):
    command = [
        str(sdcc),
        f"-m{port}",
        "--std=gnu17",
        "--model-small",
        "--opt-code-speed",
        *extra_flags,
        "-c" if assemble else "-S",
        "-o",
        str(output),
        str(source),
    ]
    completed = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if completed.returncode:
        raise AssertionError(
            f"command failed ({completed.returncode}): "
            f"{' '.join(command)}\n{completed.stdout}"
        )


def function_body(assembly, name):
    match = re.search(
        rf"^_{re.escape(name)}:$\n(.*?)(?=^;-{{20,}}$|\Z)",
        assembly,
        re.MULTILINE | re.DOTALL,
    )
    if not match:
        raise AssertionError(f"function {name} is missing from assembly")
    return match.group(1)


def code_area_size(relocation):
    match = re.search(
        r"^A CSEG size ([0-9a-fA-F]+) flags ",
        relocation.read_text(errors="replace"),
        re.MULTILINE,
    )
    if not match:
        raise AssertionError(f"CSEG size is missing from {relocation}")
    return int(match.group(1), 16)


def listed_instructions(listing):
    """Yield (encoded-byte-count, instruction) pairs from an ASxxxx list."""
    line_pattern = re.compile(
        r"^[ \t]*[0-9a-fA-F]{6}[ \t]+"
        r"([`*+pqrsuv]?[0-9a-fA-F]{2}(?:[ `*+pqrsuv][0-9a-fA-F]{2})*)[ \t]{2,}"
        r"(?:\[[ \t]*[0-9]+\][ \t]+)?[0-9]+[ \t]+(.*)$"
    )
    for line in listing.read_text(errors="replace").splitlines():
        match = line_pattern.match(line)
        if not match:
            continue
        encoded = re.findall(r"[0-9a-fA-F]{2}", match.group(1))
        yield len(encoded), match.group(2).strip()


def selected_move_bytes(listing, native):
    selected_source = (
        r"(?:_lt2_dword_values|"
        r"_lt2_word_values[ \t]*\+[ \t]*"
        r"(?:0x000(?:8|a|c)|0x0010))"
    )
    if native:
        pattern = re.compile(
            r"^mov[ \t]+(?:dr12|wr8|wr12|wr14),[^;]*" + selected_source,
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r(?:8|9|12|13|14|15),[^;]*" + selected_source,
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_store_bytes(listing, native):
    selected_destination = r"_lt2_(?:dword|word)_results"
    if native:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*" + selected_destination +
            r"[^,;]*,[ \t]*(?:dr12|wr8|wr12|wr14)$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*" + selected_destination +
            r"[^,;]*,[ \t]*r(?:8|9|12|13|14|15)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_high_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_reverse_high_result"
            r"[^,;]*,[ \t]*dr12$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_reverse_high_result"
            r"[^,;]*,[ \t]*r(?:12|13|14|15)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr14_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+_lt2_reverse_wr14_result,[ \t]*wr14$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_reverse_wr14_result"
            r"[^,;]*,[ \t]*r(?:14|15)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr12_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+_lt2_reverse_wr12_result,[ \t]*wr12$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_reverse_wr12_result"
            r"[^,;]*,[ \t]*r(?:12|13)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr8_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+_lt2_reverse_wr8_result,[ \t]*wr8$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_reverse_wr8_result"
            r"[^,;]*,[ \t]*r(?:8|9)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr8_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+wr8,[ \t]*_lt2_reverse_wr8_load_source$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r(?:8|9),[^;]*_lt2_reverse_wr8_load_source",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_dr12_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+dr12,[ \t]*_lt2_reverse_dr12_load_source$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r(?:12|13|14|15),"
            r"[^;]*_lt2_reverse_dr12_load_source",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr14_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+wr14,[ \t]*_lt2_reverse_wr14_load_PARM_4$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r(?:14|15),[^;]*"
            r"_lt2_reverse_wr14_load_PARM_4",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr12_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+wr12,[ \t]*_lt2_reverse_wr12_load_source$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r(?:12|13),[^;]*"
            r"_lt2_reverse_wr12_load_source",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr4_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr4,[ \t]*wr14$" if native else
        r"^mov[ \t]+r(?:4|5),[ \t]*r(?:14|15)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr6_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr6,[ \t]*wr14$" if native else
        r"^mov[ \t]+r(?:6|7),[ \t]*r(?:14|15)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr8_wr14_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr8,[ \t]*wr14$" if native else
        r"^mov[ \t]+(?:r9,[ \t]*r15|r8,[ \t]*r14)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr12_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr12,[ \t]*wr14$" if native else
        r"^mov[ \t]+r(?:12|13),[ \t]*r(?:14|15)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_reverse_wr14_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr14,[ \t]*wr12$" if native else
        r"^mov[ \t]+r(?:14|15),[ \t]*r(?:12|13)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr2_wr14_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr2,[ \t]*wr14$" if native else
        r"^mov[ \t]+(?:r3,[ \t]*r15|r2,[ \t]*r14)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr14_wr8_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr14,[ \t]*wr8$" if native else
        r"^mov[ \t]+(?:r15,[ \t]*r9|r14,[ \t]*r8)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr12_wr4_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr12,[ \t]*wr4$" if native else
        r"^mov[ \t]+(?:r13,[ \t]*r5|r12,[ \t]*r4)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr12_wr2_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr12,[ \t]*wr2$" if native else
        r"^mov[ \t]+(?:r13,[ \t]*r3|r12,[ \t]*r2)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_function_register_copy_bytes(
    listing, function_name, native, native_instruction, byte_instructions
):
    pattern = re.compile(
        native_instruction if native else byte_instructions,
        re.IGNORECASE,
    )
    line_pattern = re.compile(
        r"^[ \t]*[0-9a-fA-F]{6}[ \t]+"
        r"([`*+pqrsuv]?[0-9a-fA-F]{2}(?:[ `*+pqrsuv][0-9a-fA-F]{2})*)[ \t]{2,}"
        r"(?:\[[ \t]*[0-9]+\][ \t]+)?[0-9]+[ \t]+(.*)$"
    )
    label_pattern = re.compile(
        r"^[ \t]*[0-9a-fA-F]{6}[ \t]+[0-9]+[ \t]+"
        r"_[A-Za-z][A-Za-z0-9_]*:[ \t]*$"
    )
    function_pattern = re.compile(
        r"^[ \t]*[0-9a-fA-F]{6}[ \t]+[0-9]+[ \t]+"
        rf"_{re.escape(function_name)}:[ \t]*$"
    )
    in_function = False
    matches = []
    for line in listing.read_text(errors="replace").splitlines():
        if function_pattern.match(line):
            in_function = True
            continue
        if in_function and label_pattern.match(line):
            break
        if not in_function:
            continue
        match = line_pattern.match(line)
        if not match:
            continue
        encoded = re.findall(r"[0-9a-fA-F]{2}", match.group(1))
        if pattern.search(match.group(2).strip()):
            matches.append(len(encoded))
    return len(matches), sum(matches)


def selected_wr14_wr4_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr14_wr4_register_copy",
        native,
        r"^mov[ \t]+wr14,[ \t]*wr4$",
        r"^mov[ \t]+(?:r15,[ \t]*r5|r14,[ \t]*r4)$",
    )


def selected_wr8_wr4_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr8_wr4_register_copy",
        native,
        r"^mov[ \t]+wr8,[ \t]*wr4$",
        r"^mov[ \t]+(?:r9,[ \t]*r5|r8,[ \t]*r4)$",
    )


def selected_wr12_wr6_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr12_wr6_register_copy",
        native,
        r"^mov[ \t]+wr12,[ \t]*wr6$",
        r"^mov[ \t]+(?:r13,[ \t]*r7|r12,[ \t]*r6)$",
    )


def selected_wr14_wr6_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr14_wr6_register_copy",
        native,
        r"^mov[ \t]+wr14,[ \t]*wr6$",
        r"^mov[ \t]+(?:r15,[ \t]*r7|r14,[ \t]*r6)$",
    )


def selected_wr14_wr2_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr14_wr2_register_copy",
        native,
        r"^mov[ \t]+wr14,[ \t]*wr2$",
        r"^mov[ \t]+(?:r15,[ \t]*r3|r14,[ \t]*r2)$",
    )


def selected_wr8_wr6_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr8_wr6_register_copy",
        native,
        r"^mov[ \t]+wr8,[ \t]*wr6$",
        r"^mov[ \t]+(?:r9,[ \t]*r7|r8,[ \t]*r6)$",
    )


def selected_wr8_wr2_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr8_wr2_register_copy",
        native,
        r"^mov[ \t]+wr8,[ \t]*wr2$",
        r"^mov[ \t]+(?:r9,[ \t]*r3|r8,[ \t]*r2)$",
    )


def selected_wr12_wr8_register_copy_bytes(listing, native):
    return selected_function_register_copy_bytes(
        listing,
        "lt2_wr12_wr8_register_copy",
        native,
        r"^mov[ \t]+wr12,[ \t]*wr8$",
        r"^mov[ \t]+(?:r13,[ \t]*r9|r12,[ \t]*r8)$",
    )


def selected_wr4_wr12_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr4,[ \t]*wr12$" if native else
        r"^mov[ \t]+r(?:4|5),[ \t]*r(?:12|13)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr6_wr12_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr6,[ \t]*wr12$" if native else
        r"^mov[ \t]+(?:r7,[ \t]*r13|r6,[ \t]*r12)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr2_wr12_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr2,[ \t]*wr12$" if native else
        r"^mov[ \t]+(?:r3,[ \t]*r13|r2,[ \t]*r12)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_wr8_wr12_register_copy_bytes(listing, native):
    pattern = re.compile(
        r"^mov[ \t]+wr8,[ \t]*wr12$" if native else
        r"^mov[ \t]+(?:r9,[ \t]*r13|r8,[ \t]*r12)$",
        re.IGNORECASE,
    )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_explicit_low_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+(?:dr4|wr2|wr4),[^;]*"
            r"_lt2_(?:dword|word)_values",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+(?:r[4-7],[^;]*_lt2_dword_values|"
            r"r[2-5],[^;]*_lt2_word_values)",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_explicit_low_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_(?:dword|word)_results"
            r"[^,;]*,[ \t]*(?:dr4|wr2|wr4)$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+(?:"
            r"[^,;]*_lt2_dword_results[^,;]*0x0008[^,;]*,"
            r"[ \t]*r[4-7]|"
            r"[^,;]*_lt2_word_results[^,;]*,[ \t]*r[2-5])$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_explicit_wr6_load_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+wr6,[^;]*_lt2_wr6_explicit_values",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r[67],[^;]*_lt2_wr6_explicit_values",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_explicit_wr6_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_wr6_explicit_values"
            r"[^,;]*,[ \t]*wr6$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_wr6_explicit_values"
            r"[^,;]*,[ \t]*r[67]$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_pointer_wr6_load_bytes(listing, native):
    selected_source = (
        r"_lt2_(?:wr6_pointer_roundtrip_PARM_3|pointer_slot)"
    )
    if native:
        pattern = re.compile(
            r"^mov[ \t]+wr6,[^;]*" + selected_source +
            r"[^;]*\+[ \t]*(?:0x0001|1)\)?$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+r[67],[^;]*" + selected_source +
            r"[^;]*\+[ \t]*(?:0x000[12]|[12])\)?$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_pointer_wr6_store_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_pointer_slot[^,;]*"
            r"\+[ \t]*(?:0x0001|1)\)?[ \t]*,[ \t]*wr6$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+[^,;]*_lt2_pointer_slot[^,;]*"
            r"\+[ \t]*(?:0x000[12]|[12])\)?[ \t]*,[ \t]*r[67]$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_high_immediate_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+(?:"
            r"wr8,#\(\(0xbc[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0xde\)|"
            r"wr12,#\(\(0x78[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0x9a\)|"
            r"wr14,#\(\(0x34[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0x56\))$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+(?:r8,#0xbc|r9,#0xde|r12,#0x78|r13,#0x9a|"
            r"r14,#0x34|r15,#0x56)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_low_immediate_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+(?:"
            r"wr2,#\(\(0x56[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0x78\)|"
            r"wr4,#\(\(0x12[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0x34\))$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+(?:r2,#0x56|r3,#0x78|r4,#0x12|r5,#0x34)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def selected_remaining_immediate_bytes(listing, native):
    if native:
        pattern = re.compile(
            r"^mov[ \t]+(?:"
            r"wr6,#\(\(0x13[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0x57\)|"
            r"wr0,#\(\(0xac[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*0xe1\))$",
            re.IGNORECASE,
        )
    else:
        pattern = re.compile(
            r"^mov[ \t]+(?:r6,#0x13|r7,#0x57|r0,#0xac|r1,#0xe1)$",
            re.IGNORECASE,
        )
    matches = [size for size, instruction in listed_instructions(listing)
               if pattern.search(instruction)]
    return len(matches), sum(matches)


def require_high_immediate_byte_order(assembly):
    """Require ABI big-endian construction of native WR immediates."""
    for register, high_byte, low_byte in HIGH_IMMEDIATE_BYTE_PAIRS:
        if high_byte == low_byte:
            raise AssertionError(
                "LT-2 high-register immediate byte-order oracle requires "
                f"asymmetric bytes for {register.upper()}"
            )
        if not re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({high_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{low_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the high-register native immediate "
                f"move {register.upper()} with big-endian bytes "
                f"{high_byte}/{low_byte}:\n{assembly}"
            )
        if re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({low_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{high_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reversed the high-register immediate byte order "
                f"for {register.upper()}:\n{assembly}"
            )


def require_low_immediate_byte_order(assembly):
    """Require ABI big-endian construction of low native WR immediates."""
    for register, high_byte, low_byte in LOW_IMMEDIATE_BYTE_PAIRS:
        if high_byte == low_byte:
            raise AssertionError(
                "LT-2 low-register immediate byte-order oracle requires "
                f"asymmetric bytes for {register.upper()}"
            )
        if not re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({high_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{low_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the low-register native immediate "
                f"move {register.upper()} with big-endian bytes "
                f"{high_byte}/{low_byte}:\n{assembly}"
            )
        if re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({low_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{high_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reversed the low-register immediate byte order "
                f"for {register.upper()}:\n{assembly}"
            )


def require_remaining_immediate_byte_order(assembly):
    """Require ABI big-endian construction of the remaining WR immediates."""
    for register, high_byte, low_byte in REMAINING_IMMEDIATE_BYTE_PAIRS:
        if high_byte == low_byte:
            raise AssertionError(
                "LT-2 remaining immediate byte-order oracle requires "
                f"asymmetric bytes for {register.upper()}"
            )
        if not re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({high_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{low_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the remaining native immediate "
                f"move {register.upper()} with big-endian bytes "
                f"{high_byte}/{low_byte}:\n{assembly}"
            )
        if re.search(
            rf"^[ \t]*mov[ \t]+{register},[ \t]*#"
            rf"\(\({low_byte}[ \t]*<<[ \t]*8\)[ \t]*\|[ \t]*"
            rf"{high_byte}\)[ \t]*$",
            assembly,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reversed the remaining immediate byte order "
                f"for {register.upper()}:\n{assembly}"
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdcc", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--native-move-source", required=True)
    args = parser.parse_args()

    sdcc = Path(args.sdcc).resolve()
    source = Path(args.source).resolve()
    native_move_source = Path(args.native_move_source).resolve()
    for path in (sdcc, source, native_move_source):
        if not path.exists():
            parser.error(f"required path does not exist: {path}")

    with tempfile.TemporaryDirectory(
        prefix="sdcc-mcs251-register-allocation-"
    ) as temporary:
        workspace = Path(temporary)
        assembly = {}

        configurations = (
            ("mcs251", "mcs251", ()),
            ("mcs251-stack-auto", "mcs251", ("--stack-auto",)),
            (
                "mcs251-xstack-size",
                "mcs251",
                ("--xstack", "--opt-code-size"),
            ),
            ("mcs51", "mcs51", ()),
            ("mcs51-stack-auto", "mcs51", ("--stack-auto",)),
        )
        for name, port, extra_flags in configurations:
            asm_path = workspace / f"{name}.asm"
            rel_path = workspace / f"{name}.rel"
            compile_source(
                sdcc, source, port, asm_path, extra_flags
            )
            compile_source(
                sdcc, source, port, rel_path, extra_flags, assemble=True
            )
            assembly[name] = asm_path.read_text()

        native_move_assembly = {}
        native_move_relocation = {}
        native_move_listing = {}
        for name, extra_flags in (
            ("optimized", ()),
            ("no-peep", ("--no-peep",)),
            ("stack-optimized", ("--stack-auto",)),
            ("stack-no-peep", ("--stack-auto", "--no-peep")),
        ):
            asm_path = workspace / f"native-move-{name}.asm"
            rel_path = workspace / f"native-move-{name}.rel"
            compile_source(
                sdcc, native_move_source, "mcs251", asm_path, extra_flags
            )
            compile_source(
                sdcc, native_move_source, "mcs251", rel_path,
                extra_flags, assemble=True
            )
            native_move_assembly[name] = asm_path.read_text()
            native_move_relocation[name] = rel_path
            native_move_listing[name] = rel_path.with_suffix(".lst")

        optimized_native_move = native_move_assembly["optimized"]
        optimized_dword = function_body(
            optimized_native_move, "lt2_native_dword_load"
        )
        optimized_word = function_body(
            optimized_native_move, "lt2_native_word_load"
        )
        optimized_forward_wr12_offset_load = function_body(
            optimized_native_move, "lt2_forward_wr12_offset_load"
        )
        baseline_forward_wr12_offset_load = function_body(
            native_move_assembly["no-peep"],
            "lt2_forward_wr12_offset_load",
        )
        optimized_volatile_forward_wr12_offset_load = function_body(
            optimized_native_move,
            "lt2_volatile_forward_wr12_offset_load_guard",
        )
        optimized_high_immediate = function_body(
            optimized_native_move, "lt2_high_immediate_init"
        )
        optimized_high_reloc = function_body(
            optimized_native_move, "lt2_high_reloc_init_guard"
        )
        optimized_remaining_immediate = function_body(
            optimized_native_move, "lt2_remaining_immediate_init"
        )
        optimized_remaining_reloc = function_body(
            optimized_native_move, "lt2_remaining_reloc_init_guard"
        )
        optimized_volatile_dword_load = function_body(
            optimized_native_move, "lt2_volatile_dword_load_guard"
        )
        optimized_volatile_word_load = function_body(
            optimized_native_move, "lt2_volatile_word_load_guard"
        )
        optimized_wr6_load = function_body(
            optimized_native_move, "lt2_wr6_explicit_load"
        )
        optimized_volatile_wr6_load = function_body(
            optimized_native_move, "lt2_volatile_wr6_explicit_load_guard"
        )
        optimized_wr6_store = function_body(
            optimized_native_move, "lt2_wr6_explicit_store"
        )
        optimized_pointer_wr6 = function_body(
            optimized_native_move, "lt2_wr6_pointer_roundtrip"
        )
        optimized_volatile_wr6_store = function_body(
            optimized_native_move, "lt2_volatile_wr6_explicit_store_guard"
        )
        optimized_volatile_pointer_wr6 = function_body(
            optimized_native_move, "lt2_volatile_wr6_pointer_guard"
        )
        optimized_dword_store = function_body(
            optimized_native_move, "lt2_native_dword_store"
        )
        optimized_word_store = function_body(
            optimized_native_move, "lt2_native_word_store"
        )
        optimized_volatile_store = function_body(
            optimized_native_move, "lt2_volatile_store_guard"
        )
        optimized_reverse_high_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_high_store",
        )
        baseline_reverse_high_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_high_store",
        )
        optimized_volatile_reverse_high_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_high_store_guard",
        )
        optimized_reverse_wr14_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_wr14_store",
        )
        baseline_reverse_wr14_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_wr14_store",
        )
        optimized_volatile_reverse_wr14_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_wr14_store_guard",
        )
        optimized_reverse_wr12_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_wr12_store",
        )
        baseline_reverse_wr12_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_wr12_store",
        )
        optimized_volatile_reverse_wr12_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_wr12_store_guard",
        )
        optimized_reverse_wr8_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_wr8_store",
        )
        baseline_reverse_wr8_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_wr8_store",
        )
        optimized_volatile_reverse_wr8_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_wr8_store_guard",
        )
        optimized_reverse_dr12_load = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_dr12_load",
        )
        baseline_reverse_dr12_load = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_dr12_load",
        )
        optimized_volatile_reverse_dr12_load = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_dr12_load_guard",
        )
        optimized_reverse_wr14_load = function_body(
            optimized_native_move, "lt2_reverse_wr14_load"
        )
        baseline_reverse_wr14_load = function_body(
            native_move_assembly["no-peep"], "lt2_reverse_wr14_load"
        )
        optimized_volatile_reverse_wr14_load = function_body(
            optimized_native_move,
            "lt2_volatile_reverse_wr14_load_guard",
        )
        optimized_reverse_wr12_load = function_body(
            optimized_native_move, "lt2_reverse_wr12_load"
        )
        baseline_reverse_wr12_load = function_body(
            native_move_assembly["no-peep"], "lt2_reverse_wr12_load"
        )
        optimized_volatile_reverse_wr12_load = function_body(
            optimized_native_move,
            "lt2_volatile_reverse_wr12_load_guard",
        )
        optimized_reverse_wr4_register_copy = function_body(
            optimized_native_move, "lt2_reverse_wr4_register_copy"
        )
        baseline_reverse_wr4_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_reverse_wr4_register_copy",
        )
        optimized_reverse_wr6_register_copy = function_body(
            optimized_native_move, "lt2_reverse_wr6_register_copy"
        )
        baseline_reverse_wr6_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_reverse_wr6_register_copy",
        )
        optimized_reverse_wr8_wr14_register_copy = function_body(
            optimized_native_move, "lt2_wr8_wr14_register_copy"
        )
        baseline_reverse_wr8_wr14_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr8_wr14_register_copy",
        )
        optimized_wr2_wr14_register_copy = function_body(
            optimized_native_move, "lt2_wr2_wr14_register_copy"
        )
        baseline_wr2_wr14_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr2_wr14_register_copy",
        )
        optimized_wr14_wr8_register_copy = function_body(
            optimized_native_move, "lt2_wr14_wr8_register_copy"
        )
        baseline_wr14_wr8_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr14_wr8_register_copy",
        )
        optimized_wr12_wr4_register_copy = function_body(
            optimized_native_move, "lt2_wr12_wr4_register_copy"
        )
        baseline_wr12_wr4_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr12_wr4_register_copy",
        )
        optimized_wr12_wr2_register_copy = function_body(
            optimized_native_move, "lt2_wr12_wr2_register_copy"
        )
        baseline_wr12_wr2_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr12_wr2_register_copy",
        )
        optimized_wr14_wr4_register_copy = function_body(
            optimized_native_move, "lt2_wr14_wr4_register_copy"
        )
        baseline_wr14_wr4_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr14_wr4_register_copy",
        )
        optimized_wr8_wr4_register_copy = function_body(
            optimized_native_move, "lt2_wr8_wr4_register_copy"
        )
        baseline_wr8_wr4_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr8_wr4_register_copy",
        )
        optimized_wr12_wr6_register_copy = function_body(
            optimized_native_move, "lt2_wr12_wr6_register_copy"
        )
        baseline_wr12_wr6_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr12_wr6_register_copy",
        )
        optimized_wr14_wr6_register_copy = function_body(
            optimized_native_move, "lt2_wr14_wr6_register_copy"
        )
        baseline_wr14_wr6_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr14_wr6_register_copy",
        )
        optimized_wr14_wr2_register_copy = function_body(
            optimized_native_move, "lt2_wr14_wr2_register_copy"
        )
        baseline_wr14_wr2_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr14_wr2_register_copy",
        )
        optimized_wr8_wr6_register_copy = function_body(
            optimized_native_move, "lt2_wr8_wr6_register_copy"
        )
        baseline_wr8_wr6_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr8_wr6_register_copy",
        )
        optimized_wr8_wr2_register_copy = function_body(
            optimized_native_move, "lt2_wr8_wr2_register_copy"
        )
        baseline_wr8_wr2_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr8_wr2_register_copy",
        )
        optimized_wr12_wr8_register_copy = function_body(
            optimized_native_move, "lt2_wr12_wr8_register_copy"
        )
        baseline_wr12_wr8_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr12_wr8_register_copy",
        )
        optimized_reverse_wr14_register_copy = function_body(
            optimized_native_move, "lt2_reverse_wr14_register_copy"
        )
        baseline_reverse_wr14_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_reverse_wr14_register_copy",
        )
        optimized_wr4_wr12_register_copy = function_body(
            optimized_native_move, "lt2_wr4_wr12_register_copy"
        )
        baseline_wr4_wr12_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr4_wr12_register_copy",
        )
        optimized_wr6_wr12_register_copy = function_body(
            optimized_native_move, "lt2_wr6_wr12_register_copy"
        )
        baseline_wr6_wr12_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr6_wr12_register_copy",
        )
        optimized_wr2_wr12_register_copy = function_body(
            optimized_native_move, "lt2_wr2_wr12_register_copy"
        )
        baseline_wr2_wr12_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr2_wr12_register_copy",
        )
        optimized_wr8_wr12_register_copy = function_body(
            optimized_native_move, "lt2_wr8_wr12_register_copy"
        )
        baseline_wr8_wr12_register_copy = function_body(
            native_move_assembly["no-peep"],
            "lt2_wr8_wr12_register_copy",
        )
        optimized_reverse_wr8_load = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_reverse_wr8_load",
        )
        baseline_reverse_wr8_load = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_reverse_wr8_load",
        )
        optimized_volatile_reverse_wr8_load = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_reverse_wr8_load_guard",
        )
        optimized_stack_wr14_load = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr14_load",
        )
        baseline_stack_wr14_load = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr14_load",
        )
        optimized_stack_wr12_inc = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr12_inc",
        )
        baseline_stack_wr12_inc = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr12_inc",
        )
        optimized_stack_wr12_a_reload = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr12_a_reload",
        )
        baseline_stack_wr12_a_reload = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr12_a_reload",
        )
        optimized_stack_wr14_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr14_store",
        )
        baseline_stack_wr14_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr14_store",
        )
        optimized_stack_wr12_clear_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr12_clear_store",
        )
        baseline_stack_wr12_clear_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr12_clear_store",
        )
        optimized_stack_wr8_clear_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr8_clear_store",
        )
        baseline_stack_wr8_clear_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr8_clear_store",
        )
        optimized_stack_wr6_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr6_zero_store",
        )
        baseline_stack_wr6_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr6_zero_store",
        )
        optimized_volatile_stack_wr6_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_stack_wr6_zero_store_guard",
        )
        baseline_volatile_stack_wr6_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_volatile_stack_wr6_zero_store_guard",
        )
        optimized_stack_wr4_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr4_zero_store",
        )
        baseline_stack_wr4_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr4_zero_store",
        )
        optimized_volatile_stack_wr4_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_stack_wr4_zero_store_guard",
        )
        baseline_volatile_stack_wr4_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_volatile_stack_wr4_zero_store_guard",
        )
        optimized_stack_wr2_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_stack_wr2_zero_store",
        )
        baseline_stack_wr2_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_stack_wr2_zero_store",
        )
        optimized_volatile_stack_wr2_zero_store = function_body(
            native_move_assembly["stack-optimized"],
            "lt2_volatile_stack_wr2_zero_store_guard",
        )
        baseline_volatile_stack_wr2_zero_store = function_body(
            native_move_assembly["stack-no-peep"],
            "lt2_volatile_stack_wr2_zero_store_guard",
        )
        if not re.search(
            r"^[ \t]*mov[ \t]+_lt2_reverse_high_result,[ \t]*dr12[ \t]*$",
            optimized_reverse_high_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native DR12 store:\n"
                f"{optimized_reverse_high_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_reverse_high_result"
            r"[^,;\n]*,[ \t]*r(?:12|13|14|15)[ \t]*$",
            optimized_reverse_high_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order DR12 store left byte writes behind:\n"
                f"{optimized_reverse_high_store}"
            )
        for offset, register in ((3, 15), (2, 14), (1, 13), (0, 12)):
            address = (
                r"_lt2_reverse_high_result" if offset == 0 else
                rf"\(_lt2_reverse_high_result[ \t]*\+[ \t]*{offset}\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                baseline_reverse_high_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order DR12 byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_high_store}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+_lt2_volatile_reverse_high_result,"
            r"[ \t]*dr12[ \t]*$",
            optimized_volatile_reverse_high_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order DR12 store crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_high_store}"
            )
        for offset, register in ((3, 15), (2, 14), (1, 13), (0, 12)):
            address = (
                r"_lt2_volatile_reverse_high_result" if offset == 0 else
                rf"\(_lt2_volatile_reverse_high_result[ \t]*\+[ \t]*"
                rf"{offset}\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                optimized_volatile_reverse_high_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order DR12 store lost its byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_high_store}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+_lt2_reverse_wr14_result,[ \t]*wr14[ \t]*$",
            optimized_reverse_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR14 store:\n"
                f"{optimized_reverse_wr14_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_reverse_wr14_result"
            r"[^,;\n]*,[ \t]*r(?:14|15)[ \t]*$",
            optimized_reverse_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR14 store left byte writes behind:\n"
                f"{optimized_reverse_wr14_store}"
            )
        for offset, register in ((1, 15), (0, 14)):
            address = (
                r"_lt2_reverse_wr14_result" if offset == 0 else
                r"\(_lt2_reverse_wr14_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                baseline_reverse_wr14_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR14 byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr14_store}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+_lt2_volatile_reverse_wr14_result,"
            r"[ \t]*wr14[ \t]*$",
            optimized_volatile_reverse_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR14 store crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr14_store}"
            )
        for offset, register in ((1, 15), (0, 14)):
            address = (
                r"_lt2_volatile_reverse_wr14_result" if offset == 0 else
                r"\(_lt2_volatile_reverse_wr14_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                optimized_volatile_reverse_wr14_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR14 store lost its byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr14_store}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+_lt2_reverse_wr12_result,[ \t]*wr12[ \t]*$",
            optimized_reverse_wr12_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR12 store:\n"
                f"{optimized_reverse_wr12_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_reverse_wr12_result"
            r"[^,;\n]*,[ \t]*r(?:12|13)[ \t]*$",
            optimized_reverse_wr12_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR12 store left byte writes behind:\n"
                f"{optimized_reverse_wr12_store}"
            )
        for offset, register in ((1, 13), (0, 12)):
            address = (
                r"_lt2_reverse_wr12_result" if offset == 0 else
                r"\(_lt2_reverse_wr12_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                baseline_reverse_wr12_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR12 byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr12_store}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+_lt2_volatile_reverse_wr12_result,"
            r"[ \t]*wr12[ \t]*$",
            optimized_volatile_reverse_wr12_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR12 store crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr12_store}"
            )
        for offset, register in ((1, 13), (0, 12)):
            address = (
                r"_lt2_volatile_reverse_wr12_result" if offset == 0 else
                r"\(_lt2_volatile_reverse_wr12_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                optimized_volatile_reverse_wr12_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR12 store lost its byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr12_store}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+_lt2_reverse_wr8_result,[ \t]*wr8[ \t]*$",
            optimized_reverse_wr8_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR8 store:\n"
                f"{optimized_reverse_wr8_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_reverse_wr8_result"
            r"[^,;\n]*,[ \t]*r(?:8|9)[ \t]*$",
            optimized_reverse_wr8_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR8 store left byte writes behind:\n"
                f"{optimized_reverse_wr8_store}"
            )
        for offset, register in ((1, 9), (0, 8)):
            address = (
                r"_lt2_reverse_wr8_result" if offset == 0 else
                r"\(_lt2_reverse_wr8_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                baseline_reverse_wr8_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR8 byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr8_store}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+_lt2_volatile_reverse_wr8_result,"
            r"[ \t]*wr8[ \t]*$",
            optimized_volatile_reverse_wr8_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR8 store crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr8_store}"
            )
        for offset, register in ((1, 9), (0, 8)):
            address = (
                r"_lt2_volatile_reverse_wr8_result" if offset == 0 else
                r"\(_lt2_volatile_reverse_wr8_result[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{address},[ \t]*r{register}[ \t]*$",
                optimized_volatile_reverse_wr8_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR8 store lost its byte-store "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr8_store}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+dr12,[ \t]*_lt2_reverse_dr12_load_source"
            r"[ \t]*$",
            optimized_reverse_dr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native DR12 load:\n"
                f"{optimized_reverse_dr12_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:12|13|14|15),[^;\n]*"
            r"_lt2_reverse_dr12_load_source[ \t]*$",
            optimized_reverse_dr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order DR12 load left byte reads behind:\n"
                f"{optimized_reverse_dr12_load}"
            )
        for offset, register in ((3, 15), (2, 14), (1, 13), (0, 12)):
            address = (
                r"_lt2_reverse_dr12_load_source" if offset == 0 else
                rf"\(_lt2_reverse_dr12_load_source[ \t]*\+[ \t]*{offset}\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                baseline_reverse_dr12_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order DR12 byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_dr12_load}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+dr12,[ \t]*"
            r"_lt2_volatile_reverse_dr12_load_source[ \t]*$",
            optimized_volatile_reverse_dr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order DR12 load crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_dr12_load}"
            )
        for offset, register in ((3, 15), (2, 14), (1, 13), (0, 12)):
            address = (
                r"_lt2_volatile_reverse_dr12_load_source"
                if offset == 0 else
                rf"\(_lt2_volatile_reverse_dr12_load_source"
                rf"[ \t]*\+[ \t]*{offset}\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                optimized_volatile_reverse_dr12_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order DR12 load lost its byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_dr12_load}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*"
            r"_lt2_reverse_wr14_load_PARM_4[ \t]*$",
            optimized_reverse_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR14 load:\n"
                f"{optimized_reverse_wr14_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:14|15),[^;\n]*"
            r"_lt2_reverse_wr14_load_PARM_4[ \t]*$",
            optimized_reverse_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR14 load left byte reads behind:\n"
                f"{optimized_reverse_wr14_load}"
            )
        for offset, register in ((1, 15), (0, 14)):
            address = (
                r"_lt2_reverse_wr14_load_PARM_4" if offset == 0 else
                r"\(_lt2_reverse_wr14_load_PARM_4[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                baseline_reverse_wr14_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR14 byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr14_load}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*"
            r"_lt2_volatile_reverse_wr14_load_guard_PARM_4[ \t]*$",
            optimized_volatile_reverse_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR14 load crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr14_load}"
            )
        for offset, register in ((1, 15), (0, 14)):
            address = (
                r"_lt2_volatile_reverse_wr14_load_guard_PARM_4"
                if offset == 0 else
                r"\(_lt2_volatile_reverse_wr14_load_guard_PARM_4"
                r"[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                optimized_volatile_reverse_wr14_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR14 load lost its byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr14_load}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*"
            r"_lt2_reverse_wr12_load_source[ \t]*$",
            optimized_reverse_wr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR12 load:\n"
                f"{optimized_reverse_wr12_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:12|13),[^;\n]*"
            r"_lt2_reverse_wr12_load_source[ \t]*$",
            optimized_reverse_wr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR12 load left byte reads behind:\n"
                f"{optimized_reverse_wr12_load}"
            )
        for offset, register in ((1, 13), (0, 12)):
            address = (
                r"_lt2_reverse_wr12_load_source" if offset == 0 else
                r"\(_lt2_reverse_wr12_load_source[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                baseline_reverse_wr12_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR12 byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr12_load}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*"
            r"_lt2_volatile_reverse_wr12_load_source[ \t]*$",
            optimized_volatile_reverse_wr12_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR12 load crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr12_load}"
            )
        for offset, register in ((1, 13), (0, 12)):
            address = (
                r"_lt2_volatile_reverse_wr12_load_source"
                if offset == 0 else
                r"\(_lt2_volatile_reverse_wr12_load_source"
                r"[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                optimized_volatile_reverse_wr12_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR12 load lost its byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr12_load}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr4,[ \t]*wr14[ \t]*$",
            optimized_reverse_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR4<-WR14 "
                f"register copy:\n{optimized_reverse_wr4_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:4|5),[ \t]*r(?:14|15)[ \t]*$",
            optimized_reverse_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR4<-WR14 register copy left byte "
                f"moves behind:\n{optimized_reverse_wr4_register_copy}"
            )
        for destination, source in ((5, 15), (4, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_reverse_wr4_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR4<-WR14 "
                    f"register-copy tripwire (R{destination}<-R{source} "
                    f"missing):\n{baseline_reverse_wr4_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*wr14[ \t]*$",
            optimized_reverse_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR6<-WR14 "
                f"register copy:\n{optimized_reverse_wr6_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:6|7),[ \t]*r(?:14|15)[ \t]*$",
            optimized_reverse_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR6<-WR14 register copy left byte "
                f"moves behind:\n{optimized_reverse_wr6_register_copy}"
            )
        for destination, source in ((7, 15), (6, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_reverse_wr6_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR6<-WR14 "
                    f"register-copy tripwire (R{destination}<-R{source} "
                    f"missing):\n{baseline_reverse_wr6_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*wr14[ \t]*$",
            optimized_reverse_wr8_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR8<-WR14 "
                f"register copy:\n{optimized_reverse_wr8_wr14_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:8|9),[ \t]*r(?:14|15)[ \t]*$",
            optimized_reverse_wr8_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR8<-WR14 register copy left byte "
                f"moves behind:\n{optimized_reverse_wr8_wr14_register_copy}"
            )
        for destination, source in ((9, 15), (8, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_reverse_wr8_wr14_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR8<-WR14 "
                    f"register-copy tripwire (R{destination}<-R{source} "
                    f"missing):\n{baseline_reverse_wr8_wr14_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr2,[ \t]*wr14[ \t]*$",
            optimized_wr2_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR2<-WR14 register copy:\n"
                f"{optimized_wr2_wr14_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:2|3),[ \t]*r(?:14|15)[ \t]*$",
            optimized_wr2_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR2<-WR14 register copy left byte moves behind:\n"
                f"{optimized_wr2_wr14_register_copy}"
            )
        for destination, source in ((3, 15), (2, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr2_wr14_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR2<-WR14 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr2_wr14_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*wr8[ \t]*$",
            optimized_wr14_wr8_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR14<-WR8 register copy:\n"
                f"{optimized_wr14_wr8_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:15|14),[ \t]*r(?:9|8)[ \t]*$",
            optimized_wr14_wr8_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR14<-WR8 register copy left byte moves behind:\n"
                f"{optimized_wr14_wr8_register_copy}"
            )
        for destination, source in ((15, 9), (14, 8)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr14_wr8_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR14<-WR8 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr14_wr8_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*wr4[ \t]*$",
            optimized_wr12_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR12<-WR4 register copy:\n"
                f"{optimized_wr12_wr4_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:13|12),[ \t]*r(?:5|4)[ \t]*$",
            optimized_wr12_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12<-WR4 register copy left byte moves behind:\n"
                f"{optimized_wr12_wr4_register_copy}"
            )
        for destination, source in ((13, 5), (12, 4)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr12_wr4_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR12<-WR4 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr12_wr4_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*wr2[ \t]*$",
            optimized_wr12_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR12<-WR2 register copy:\n"
                f"{optimized_wr12_wr2_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:13|12),[ \t]*r(?:3|2)[ \t]*$",
            optimized_wr12_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12<-WR2 register copy left byte moves behind:\n"
                f"{optimized_wr12_wr2_register_copy}"
            )
        for destination, source in ((13, 3), (12, 2)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr12_wr2_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR12<-WR2 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr12_wr2_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*wr8[ \t]*$",
            optimized_wr12_wr8_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR12<-WR8 register copy:\n"
                f"{optimized_wr12_wr8_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:13|12),[ \t]*r(?:9|8)[ \t]*$",
            optimized_wr12_wr8_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12<-WR8 register copy left byte moves behind:\n"
                f"{optimized_wr12_wr8_register_copy}"
            )
        for destination, source in ((13, 9), (12, 8)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr12_wr8_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR12<-WR8 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr12_wr8_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*wr4[ \t]*$",
            optimized_wr14_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR14<-WR4 register copy:\n"
                f"{optimized_wr14_wr4_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:15|14),[ \t]*r(?:5|4)[ \t]*$",
            optimized_wr14_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR14<-WR4 register copy left byte moves behind:\n"
                f"{optimized_wr14_wr4_register_copy}"
            )
        for destination, source in ((15, 5), (14, 4)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr14_wr4_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR14<-WR4 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr14_wr4_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*wr4[ \t]*$",
            optimized_wr8_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR8<-WR4 register copy:\n"
                f"{optimized_wr8_wr4_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:9|8),[ \t]*r(?:5|4)[ \t]*$",
            optimized_wr8_wr4_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8<-WR4 register copy left byte moves behind:\n"
                f"{optimized_wr8_wr4_register_copy}"
            )
        for destination, source in ((9, 5), (8, 4)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr8_wr4_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR8<-WR4 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr8_wr4_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*wr6[ \t]*$",
            optimized_wr12_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR12<-WR6 register copy:\n"
                f"{optimized_wr12_wr6_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:13|12),[ \t]*r(?:7|6)[ \t]*$",
            optimized_wr12_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12<-WR6 register copy left byte moves behind:\n"
                f"{optimized_wr12_wr6_register_copy}"
            )
        for destination, source in ((13, 7), (12, 6)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr12_wr6_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR12<-WR6 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr12_wr6_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*wr6[ \t]*$",
            optimized_wr14_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR14<-WR6 register copy:\n"
                f"{optimized_wr14_wr6_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:15|14),[ \t]*r(?:7|6)[ \t]*$",
            optimized_wr14_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR14<-WR6 register copy left byte moves behind:\n"
                f"{optimized_wr14_wr6_register_copy}"
            )
        for destination, source in ((15, 7), (14, 6)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr14_wr6_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR14<-WR6 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr14_wr6_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*wr2[ \t]*$",
            optimized_wr14_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR14<-WR2 register copy:\n"
                f"{optimized_wr14_wr2_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:15|14),[ \t]*r(?:3|2)[ \t]*$",
            optimized_wr14_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR14<-WR2 register copy left byte moves behind:\n"
                f"{optimized_wr14_wr2_register_copy}"
            )
        for destination, source in ((15, 3), (14, 2)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr14_wr2_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR14<-WR2 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr14_wr2_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*wr6[ \t]*$",
            optimized_wr8_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR8<-WR6 register copy:\n"
                f"{optimized_wr8_wr6_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:9|8),[ \t]*r(?:7|6)[ \t]*$",
            optimized_wr8_wr6_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8<-WR6 register copy left byte moves behind:\n"
                f"{optimized_wr8_wr6_register_copy}"
            )
        for destination, source in ((9, 7), (8, 6)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr8_wr6_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR8<-WR6 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr8_wr6_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*wr2[ \t]*$",
            optimized_wr8_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR8<-WR2 register copy:\n"
                f"{optimized_wr8_wr2_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:9|8),[ \t]*r(?:3|2)[ \t]*$",
            optimized_wr8_wr2_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8<-WR2 register copy left byte moves behind:\n"
                f"{optimized_wr8_wr2_register_copy}"
            )
        for destination, source in ((9, 3), (8, 2)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr8_wr2_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR8<-WR2 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr8_wr2_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*wr14[ \t]*$",
            optimized_reverse_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR12<-WR14 "
                f"register copy:\n{optimized_reverse_wr14_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:12|13),[ \t]*r(?:14|15)[ \t]*$",
            optimized_reverse_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR12<-WR14 register copy left byte "
                f"moves behind:\n{optimized_reverse_wr14_load}"
            )
        for destination, source in ((13, 15), (12, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_reverse_wr14_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR12<-WR14 "
                    f"register-copy tripwire (R{destination}<-R{source} "
                    f"missing):\n{baseline_reverse_wr14_load}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*wr12[ \t]*$",
            optimized_reverse_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR14<-WR12 "
                f"register copy:\n{optimized_reverse_wr14_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:14|15),[ \t]*r(?:12|13)[ \t]*$",
            optimized_reverse_wr14_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR14<-WR12 register copy left byte "
                f"moves behind:\n{optimized_reverse_wr14_register_copy}"
            )
        for destination, source in ((15, 13), (14, 12)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_reverse_wr14_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR14<-WR12 "
                    f"register-copy tripwire (R{destination}<-R{source} "
                    f"missing):\n{baseline_reverse_wr14_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr4,[ \t]*wr12[ \t]*$",
            optimized_wr4_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR4<-WR12 register copy:\n"
                f"{optimized_wr4_wr12_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:4|5),[ \t]*r(?:12|13)[ \t]*$",
            optimized_wr4_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR4<-WR12 register copy left byte moves behind:\n"
                f"{optimized_wr4_wr12_register_copy}"
            )
        for destination, source in ((5, 13), (4, 12)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr4_wr12_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR4<-WR12 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr4_wr12_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*wr12[ \t]*$",
            optimized_wr6_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR6<-WR12 register copy:\n"
                f"{optimized_wr6_wr12_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:6|7),[ \t]*r(?:12|13)[ \t]*$",
            optimized_wr6_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR6<-WR12 register copy left byte moves behind:\n"
                f"{optimized_wr6_wr12_register_copy}"
            )
        for destination, source in ((7, 13), (6, 12)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr6_wr12_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR6<-WR12 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr6_wr12_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr2,[ \t]*wr12[ \t]*$",
            optimized_wr2_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR2<-WR12 register copy:\n"
                f"{optimized_wr2_wr12_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:2|3),[ \t]*r(?:12|13)[ \t]*$",
            optimized_wr2_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR2<-WR12 register copy left byte moves behind:\n"
                f"{optimized_wr2_wr12_register_copy}"
            )
        for destination, source in ((3, 13), (2, 12)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr2_wr12_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR2<-WR12 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr2_wr12_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*wr12[ \t]*$",
            optimized_wr8_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the native WR8<-WR12 register copy:\n"
                f"{optimized_wr8_wr12_register_copy}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:8|9),[ \t]*r(?:12|13)[ \t]*$",
            optimized_wr8_wr12_register_copy,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8<-WR12 register copy left byte moves behind:\n"
                f"{optimized_wr8_wr12_register_copy}"
            )
        for destination, source in ((9, 13), (8, 12)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{destination},[ \t]*"
                rf"r{source}[ \t]*$",
                baseline_wr8_wr12_register_copy,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its WR8<-WR12 register-copy "
                    f"tripwire (R{destination}<-R{source} missing):\n"
                    f"{baseline_wr8_wr12_register_copy}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*_lt2_reverse_wr8_load_source"
            r"[ \t]*$",
            optimized_reverse_wr8_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the reverse-order native WR8 load:\n"
                f"{optimized_reverse_wr8_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:8|9),[^;\n]*"
            r"_lt2_reverse_wr8_load_source[ \t]*$",
            optimized_reverse_wr8_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR8 load left byte reads behind:\n"
                f"{optimized_reverse_wr8_load}"
            )
        for offset, register in ((1, 9), (0, 8)):
            address = (
                r"_lt2_reverse_wr8_load_source" if offset == 0 else
                r"\(_lt2_reverse_wr8_load_source[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                baseline_reverse_wr8_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its reverse-order WR8 byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_reverse_wr8_load}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*"
            r"_lt2_volatile_reverse_wr8_load_source[ \t]*$",
            optimized_volatile_reverse_wr8_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 reverse-order WR8 load crossed the volatile guard:\n"
                f"{optimized_volatile_reverse_wr8_load}"
            )
        for offset, register in ((1, 9), (0, 8)):
            address = (
                r"_lt2_volatile_reverse_wr8_load_source"
                if offset == 0 else
                r"\(_lt2_volatile_reverse_wr8_load_source"
                r"[ \t]*\+[ \t]*1\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*{address}[ \t]*$",
                optimized_volatile_reverse_wr8_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile reverse-order WR8 load lost its byte-load "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_reverse_wr8_load}"
                )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr14,[ \t]*@spx-0x(?:0004|0008)[ \t]*$",
            optimized_stack_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "LT-2 did not select both stack-relative native WR14 loads:\n"
                f"{optimized_stack_wr14_load}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*@spx-0x(?:0006|000a)[ \t]*$",
            optimized_stack_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "LT-2 did not select both high-bank stack-relative native "
                f"WR12 loads:\n{optimized_stack_wr14_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:14|15),[ \t]*a[ \t]*$",
            optimized_stack_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 stack-relative WR14 load left byte moves behind:\n"
                f"{optimized_stack_wr14_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x(?:0005|0009)[ \t]*$\n"
            r"[ \t]*mov[ \t]+r13,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x(?:0006|000a)[ \t]*$\n"
            r"[ \t]*mov[ \t]+r12,[ \t]*a[ \t]*$",
            optimized_stack_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 high-bank stack-relative WR12 load left byte moves "
                f"behind:\n{optimized_stack_wr14_load}"
            )
        for offset, register in ((3, 15), (4, 14), (7, 15), (8, 14)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x{offset:04x}[ \t]*$"
                rf"\n[ \t]*mov[ \t]+r{register},[ \t]*a[ \t]*$",
                baseline_stack_wr14_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its stack-relative WR14 "
                    f"byte-load tripwire (offset {offset}, R{register}):\n"
                    f"{baseline_stack_wr14_load}"
                )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x(?:0005|0009)[ \t]*$\n"
            r"[ \t]*mov[ \t]+r13,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x(?:0006|000a)[ \t]*$\n"
            r"[ \t]*mov[ \t]+r12,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r15[ \t]*$",
            baseline_stack_wr14_load,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "no-peep baseline lost its high-bank stack-relative WR12 "
                f"byte-load tripwire:\n{baseline_stack_wr14_load}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*@spx-0x0006[ \t]*$\n"
            r"[ \t]*inc[ \t]+r15[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r15[ \t]*$",
            optimized_stack_wr12_inc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not fold the high-bank WR12 load before the "
                f"R15 increment:\n{optimized_stack_wr12_inc}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x0005[ \t]*$\n"
            r"[ \t]*mov[ \t]+r13,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x0006[ \t]*$\n"
            r"[ \t]*mov[ \t]+r12,[ \t]*a[ \t]*$",
            optimized_stack_wr12_inc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12 increment path left byte stack loads behind:\n"
                f"{optimized_stack_wr12_inc}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x0005[ \t]*$\n"
            r"[ \t]*mov[ \t]+r13,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x0006[ \t]*$\n"
            r"[ \t]*mov[ \t]+r12,[ \t]*a[ \t]*$\n"
            r"[ \t]*inc[ \t]+r15[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r15[ \t]*$",
            baseline_stack_wr12_inc,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost the WR12 increment-path byte-load "
                f"tripwire:\n{baseline_stack_wr12_inc}"
            )
        # This fixture reads volatile _BitInt locals.  The A-reload context
        # does not authorize widening their stack accesses.
        if re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*@spx-0x0004[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r2[ \t]*$",
            optimized_stack_wr12_a_reload,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 widened a volatile WR12 load before the "
                f"A reload:\n{optimized_stack_wr12_a_reload}"
            )
        a_reload_bytes = re.search(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x0003[ \t]*$\n"
            r"[ \t]*mov[ \t]+r13,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x0004[ \t]*$\n"
            r"[ \t]*mov[ \t]+r12,[ \t]*a[ \t]*$",
            optimized_stack_wr12_a_reload,
            re.IGNORECASE | re.MULTILINE,
        )
        if not a_reload_bytes:
            # Register allocation is host-order dependent in this pressure
            # fixture.  Windows may visit the two non-volatile operands in
            # the opposite order and keep them byte-wise; that remains
            # correct as long as the volatile source was not widened into a
            # native WR12 access.  Keep the strict canonical pair on hosts
            # that emit it and validate the portable byte-wise fallback.
            bytewise_offsets = all(
                re.search(
                    rf"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x{offset:04x}[ \t]*$\n"
                    rf"[ \t]*mov[ \t]+r(?:[0-9]+),[ \t]*a[ \t]*$",
                    optimized_stack_wr12_a_reload,
                    re.IGNORECASE | re.MULTILINE,
                )
                for offset in (3, 4)
            )
            if not bytewise_offsets:
                raise AssertionError(
                    "LT-2 WR12 A-reload path lost byte-wise stack loads:\n"
                    f"{optimized_stack_wr12_a_reload}"
                )
        baseline_a_reload_bytes = all(
            re.search(
                rf"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x{offset:04x}[ \t]*$\n"
                rf"[ \t]*mov[ \t]+r(?:[0-9]+),[ \t]*a[ \t]*$",
                baseline_stack_wr12_a_reload,
                re.IGNORECASE | re.MULTILINE,
            )
            for offset in (3, 4)
        )
        if not baseline_a_reload_bytes:
            raise AssertionError(
                "no-peep baseline lost byte-wise WR12 A-reload "
                f"tripwire:\n{baseline_stack_wr12_a_reload}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,[ \t]*wr14[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "LT-2 did not select both stack-relative native WR14 stores:\n"
                f"{optimized_stack_wr14_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,r15[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r14[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 stack-relative WR14 store left byte moves behind:\n"
                f"{optimized_stack_wr14_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0007,[ \t]*wr12[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not fold the high-bank WR12 stack store before "
                f"the A reload:\n{optimized_stack_wr14_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,r13[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0006,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r12[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0007,a[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 high-bank WR12 stack store left byte moves behind:\n"
                f"{optimized_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,r15[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r14[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            baseline_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "no-peep baseline lost its stack-relative WR14 byte-store "
                f"tripwire:\n{baseline_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,r13[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0006,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r12[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0007,a[ \t]*$",
            baseline_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost its high-bank WR12 byte-store "
                f"tripwire:\n{baseline_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr8,[ \t]*@spx-0x[0-9a-f]+[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "LT-2 did not fold the WR8 stack load:\n"
                f"{optimized_stack_wr14_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x[0-9a-f]+[ \t]*$\n"
            r"[ \t]*mov[ \t]+r9,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x[0-9a-f]+[ \t]*$\n"
            r"[ \t]*mov[ \t]+r8,[ \t]*a[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8 stack load left byte moves behind:\n"
                f"{optimized_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,[ \t]*@spx-0x[0-9a-f]+[ \t]*$\n"
            r"[ \t]*mov[ \t]+r9,[ \t]*a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,[ \t]*@spx-0x[0-9a-f]+[ \t]*$\n"
            r"[ \t]*mov[ \t]+r8,[ \t]*a[ \t]*$",
            baseline_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost its WR8 stack-load tripwire:\n"
                f"{baseline_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,[ \t]*wr8[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "LT-2 did not fold the WR8 stack store:\n"
                f"{optimized_stack_wr14_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,r9[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r8[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            optimized_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8 stack store left byte moves behind:\n"
                f"{optimized_stack_wr14_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,r9[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r8[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            baseline_stack_wr14_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost its WR8 stack-store tripwire:\n"
                f"{baseline_stack_wr14_store}"
            )
        # notVolatile conservatively checks the whole match.  These two
        # CLR-A fixtures contain a following volatile byte store as context;
        # keep their byte pairs rather than bypassing the iCode guard.
        if re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0008,[ \t]*wr12[ \t]*$\n"
            r"[ \t]*clr[ \t]+a[ \t]*$",
            optimized_stack_wr12_clear_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded WR12 across volatile CLR-A context:\n"
                f"{optimized_stack_wr12_clear_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+a,r13[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0007,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r12[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0008,a[ \t]*$",
            optimized_stack_wr12_clear_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR12 volatile CLR-A context lost byte stack stores:\n"
                f"{optimized_stack_wr12_clear_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,r13[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0007,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r12[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0008,a[ \t]*$",
            baseline_stack_wr12_clear_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost its WR12 CLR-A byte-store tripwire:\n"
                f"{baseline_stack_wr12_clear_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,#0x00[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0004,a[ \t]*$",
            baseline_stack_wr12_clear_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost the CLR-A materialization tripwire:\n"
                f"{baseline_stack_wr12_clear_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,[ \t]*wr8[ \t]*$",
            optimized_stack_wr8_clear_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 0:
            raise AssertionError(
                "LT-2 folded WR8 across volatile CLR-A context:\n"
                f"{optimized_stack_wr8_clear_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+a,r9[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r8[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            optimized_stack_wr8_clear_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR8 volatile CLR-A context lost byte stack stores:\n"
                f"{optimized_stack_wr8_clear_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,r9[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r8[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            baseline_stack_wr8_clear_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost its WR8 CLR-A byte-store tripwire:\n"
                f"{baseline_stack_wr8_clear_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+a,#0x00[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x[0-9a-f]+,a[ \t]*$",
            baseline_stack_wr8_clear_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "no-peep baseline lost the WR8 CLR-A materialization tripwire:\n"
                f"{baseline_stack_wr8_clear_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr6[ \t]*$",
            optimized_stack_wr6_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not fold the zero-offset WR6 stack store:\n"
                f"{optimized_stack_wr6_zero_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+a,r7[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r6[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0001,a[ \t]*$",
            optimized_stack_wr6_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 zero-offset WR6 stack store left byte moves behind:\n"
                f"{optimized_stack_wr6_zero_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+a,r7[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx,a[ \t]*$\n"
            r"[ \t]*mov[ \t]+a,r6[ \t]*$\n"
            r"[ \t]*mov[ \t]+@spx-0x0001,a[ \t]*$",
            baseline_stack_wr6_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "no-peep baseline lost its zero-offset WR6 byte-store tripwire:\n"
                f"{baseline_stack_wr6_zero_store}"
            )
        for body, label in (
            (
                optimized_volatile_stack_wr6_zero_store,
                "optimized volatile zero-offset WR6 stack store",
            ),
            (
                baseline_volatile_stack_wr6_zero_store,
                "no-peep volatile zero-offset WR6 stack store",
            ),
        ):
            if not re.search(
                r"^[ \t]*mov[ \t]+a,r7[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx,a[ \t]*$\n"
                r"[ \t]*mov[ \t]+a,r6[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx-0x0001,a[ \t]*$",
                body,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"{label} lost its byte-store tripwire:\n{body}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr6[ \t]*$",
            optimized_volatile_stack_wr6_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded a volatile zero-offset WR6 stack store:\n"
                f"{optimized_volatile_stack_wr6_zero_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr4[ \t]*$",
            optimized_stack_wr4_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not fold the zero-offset WR4 stack store:\n"
                f"{optimized_stack_wr4_zero_store}"
            )
        for body, label in (
            (
                baseline_stack_wr4_zero_store,
                "no-peep baseline zero-offset WR4 stack store",
            ),
            (
                optimized_volatile_stack_wr4_zero_store,
                "optimized volatile zero-offset WR4 stack store",
            ),
            (
                baseline_volatile_stack_wr4_zero_store,
                "no-peep volatile zero-offset WR4 stack store",
            ),
        ):
            if not re.search(
                r"^[ \t]*mov[ \t]+a,r5[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx,a[ \t]*$\n"
                r"[ \t]*mov[ \t]+a,r4[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx-0x0001,a[ \t]*$",
                body,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"{label} lost its byte-store tripwire:\n{body}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr4[ \t]*$",
            optimized_volatile_stack_wr4_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded a volatile zero-offset WR4 stack store:\n"
                f"{optimized_volatile_stack_wr4_zero_store}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr2[ \t]*$",
            optimized_stack_wr2_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not fold the zero-offset WR2 stack store:\n"
                f"{optimized_stack_wr2_zero_store}"
            )
        for body, label in (
            (
                baseline_stack_wr2_zero_store,
                "no-peep baseline zero-offset WR2 stack store",
            ),
            (
                optimized_volatile_stack_wr2_zero_store,
                "optimized volatile zero-offset WR2 stack store",
            ),
            (
                baseline_volatile_stack_wr2_zero_store,
                "no-peep volatile zero-offset WR2 stack store",
            ),
        ):
            if not re.search(
                r"^[ \t]*mov[ \t]+a,r3[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx,a[ \t]*$\n"
                r"[ \t]*mov[ \t]+a,r2[ \t]*$\n"
                r"[ \t]*mov[ \t]+@spx-0x0001,a[ \t]*$",
                body,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"{label} lost its byte-store tripwire:\n{body}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+@spx-0x0001,[ \t]*wr2[ \t]*$",
            optimized_volatile_stack_wr2_zero_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded a volatile zero-offset WR2 stack store:\n"
                f"{optimized_volatile_stack_wr2_zero_store}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+dr12,[ \t]*[^;\n]*_lt2_dword_values",
            optimized_dword,
            re.IGNORECASE | re.MULTILINE,
        )) < 2:
            raise AssertionError(
                "LT-2 did not select both native DR12 memory loads:\n"
                f"{optimized_dword}"
            )
        for register in ("wr8", "wr12", "wr14"):
            if not re.search(
                rf"^[ \t]*mov[ \t]+{register},[ \t]*"
                rf"[^;\n]*_lt2_word_values",
                optimized_word,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"LT-2 did not select native {register.upper()} "
                    f"memory load:\n{optimized_word}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*[^;\n]*"
            r"_lt2_dword_values[^;\n]*\+[ \t]*"
            r"(?:0x0002|2)\)?[ \t]*$",
            optimized_forward_wr12_offset_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select the forward nonzero-offset native "
                "WR12 load:\n"
                f"{optimized_forward_wr12_offset_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+r(?:12|13),[^;\n]*"
            r"_lt2_dword_values",
            optimized_forward_wr12_offset_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 forward nonzero-offset WR12 load left byte reads "
                f"behind:\n{optimized_forward_wr12_offset_load}"
            )
        for register, offset in ((12, 0), (13, 1)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_dword_values[^;\n]*"
                rf"\+[ \t]*(?:0x0002|2)[^;\n]*\+[ \t]*{offset}",
                baseline_forward_wr12_offset_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost the forward nonzero-offset "
                    f"WR12 byte-load tripwire (R{register} missing):\n"
                    f"{baseline_forward_wr12_offset_load}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+wr12,[ \t]*[^;\n]*"
            r"_lt2_volatile_dword_values",
            optimized_volatile_forward_wr12_offset_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 forward nonzero-offset WR12 load crossed the "
                "volatile guard:\n"
                f"{optimized_volatile_forward_wr12_offset_load}"
            )
        for register in (12, 13):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                r"[^;\n]*_lt2_volatile_dword_values",
                optimized_volatile_forward_wr12_offset_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile forward nonzero-offset WR12 load lost its "
                    f"byte-load tripwire (R{register} missing):\n"
                    f"{optimized_volatile_forward_wr12_offset_load}"
                )
        require_high_immediate_byte_order(optimized_high_immediate)
        swapped_high_immediate = "\n".join(
            f"\tmov\t{register},#(({low_byte} << 8) | {high_byte})"
            for register, high_byte, low_byte in HIGH_IMMEDIATE_BYTE_PAIRS
        )
        try:
            require_high_immediate_byte_order(swapped_high_immediate)
        except AssertionError:
            pass
        else:
            raise AssertionError(
                "LT-2 byte-order oracle accepted deliberately swapped "
                "high-register immediates"
            )
        require_low_immediate_byte_order(optimized_high_immediate)
        swapped_low_immediate = "\n".join(
            f"\tmov\t{register},#(({low_byte} << 8) | {high_byte})"
            for register, high_byte, low_byte in LOW_IMMEDIATE_BYTE_PAIRS
        )
        try:
            require_low_immediate_byte_order(swapped_low_immediate)
        except AssertionError:
            pass
        else:
            raise AssertionError(
                "LT-2 byte-order oracle accepted deliberately swapped "
                "low-register immediates"
            )
        print(
            "PASS: LT-2 immediate byte-order oracle rejects deliberately "
            "swapped WR expressions"
        )
        require_remaining_immediate_byte_order(optimized_remaining_immediate)
        swapped_remaining_immediate = "\n".join(
            f"\tmov\t{register},#(({low_byte} << 8) | {high_byte})"
            for register, high_byte, low_byte
            in REMAINING_IMMEDIATE_BYTE_PAIRS
        )
        try:
            require_remaining_immediate_byte_order(
                swapped_remaining_immediate
            )
        except AssertionError:
            pass
        else:
            raise AssertionError(
                "LT-2 byte-order oracle accepted deliberately swapped "
                "remaining WR expressions"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+wr(?:0|6),[ \t]*#",
            optimized_remaining_reloc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded a remaining relocatable byte expression into "
                f"a native immediate move:\n{optimized_remaining_reloc}"
            )
        for low_register, high_register, offset in (
            ("r7", "r6", "0x0000"),
            ("r1", "r0", "0x0006"),
        ):
            address = (
                r"_lt2_reloc_targets" if offset == "0x0000" else
                rf"\(_lt2_reloc_targets[ \t]*\+[ \t]*{offset}\)"
            )
            if not re.search(
                rf"^[ \t]*mov[ \t]+{low_register},[ \t]*#{address}.*\n"
                rf"[ \t]*mov[ \t]+{high_register},[ \t]*#"
                rf"\({address}[ \t]*>>[ \t]*8\)",
                optimized_remaining_reloc,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "LT-2 remaining relocation fail-closed tripwire lost "
                    f"its byte pair {low_register}/{high_register}:\n"
                    f"{optimized_remaining_reloc}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+wr(?:2|4|8|12|14),[ \t]*#",
            optimized_high_reloc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 folded a relocatable byte expression into a native "
                f"immediate move:\n{optimized_high_reloc}"
            )
        for low_register, high_register, offset in (
            ("r15", "r14", "0x0002"),
            ("r13", "r12", "0x0003"),
            ("r9", "r8", "0x0004"),
        ):
            if not re.search(
                rf"^[ \t]*mov[ \t]+{low_register},[ \t]*#"
                rf"\(_lt2_reloc_targets[ \t]*\+[ \t]*{offset}\)"
                rf".*\n[ \t]*mov[ \t]+{high_register},[ \t]*#"
                rf"\(\(_lt2_reloc_targets[ \t]*\+[ \t]*{offset}\)"
                rf"[ \t]*>>[ \t]*8\)",
                optimized_high_reloc,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "LT-2 relocation fail-closed tripwire lost its byte "
                    f"pair {low_register}/{high_register}:\n"
                    f"{optimized_high_reloc}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+r5,[ \t]*#_lt2_reloc_targets.*\n"
            r"[ \t]*mov[ \t]+r4,[ \t]*#\(_lt2_reloc_targets"
            r"[ \t]*>>[ \t]*8\)",
            optimized_high_reloc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 relocation fail-closed tripwire lost its byte pair "
                f"r5/r4:\n{optimized_high_reloc}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+r3,[ \t]*#"
            r"\(_lt2_reloc_targets[ \t]*\+[ \t]*0x0001\).*\n"
            r"[ \t]*mov[ \t]+r2,[ \t]*#"
            r"\(\(_lt2_reloc_targets[ \t]*\+[ \t]*0x0001\)"
            r"[ \t]*>>[ \t]*8\)",
            optimized_high_reloc,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 relocation fail-closed tripwire lost its byte pair "
                f"r3/r2:\n{optimized_high_reloc}"
            )
        if not re.search(
            r"^[ \t]*mov[ \t]+dr4,[ \t]*[^;\n]*_lt2_dword_values",
            optimized_dword,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select explicit-offset DR4 memory load:\n"
                f"{optimized_dword}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr2,[ \t]*[^;\n]*_lt2_word_values",
            optimized_word,
            re.IGNORECASE | re.MULTILINE,
        )) < 2 or not re.search(
            r"^[ \t]*mov[ \t]+wr4,[ \t]*[^;\n]*_lt2_word_values",
            optimized_word,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select explicit-offset WR2/WR4 memory loads:\n"
                f"{optimized_word}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*"
            r"[^;\n]*_lt2_wr6_explicit_values",
            optimized_wr6_load,
            re.IGNORECASE | re.MULTILINE,
        )) != 4:
            raise AssertionError(
                "LT-2 did not select all explicit-offset WR6 memory loads:\n"
                f"{optimized_wr6_load}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*"
            r"[^;\n]*_lt2_volatile_wr6_explicit_values",
            optimized_volatile_wr6_load,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR6 load crossed the volatile guard:\n"
                f"{optimized_volatile_wr6_load}"
            )
        for register in (6, 7):
            if len(re.findall(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_volatile_wr6_explicit_values",
                optimized_volatile_wr6_load,
                re.IGNORECASE | re.MULTILINE,
            )) != 4:
                raise AssertionError(
                    "volatile WR6 load lost its byte-load tripwire "
                    f"(R{register} count changed):\n"
                    f"{optimized_volatile_wr6_load}"
                )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_wr6_explicit_values"
            r"[^,;\n]*,[ \t]*wr6[ \t]*$",
            optimized_wr6_store,
            re.IGNORECASE | re.MULTILINE,
        )) != 4:
            raise AssertionError(
                "LT-2 did not select all explicit-offset WR6 memory stores:\n"
                f"{optimized_wr6_store}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*"
            r"_lt2_volatile_wr6_explicit_values[^,;\n]*,"
            r"[ \t]*wr6[ \t]*$",
            optimized_volatile_wr6_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 WR6 store crossed the volatile guard:\n"
                f"{optimized_volatile_wr6_store}"
            )
        for register in (6, 7):
            if len(re.findall(
                r"^[ \t]*mov[ \t]+[^,;\n]*"
                r"_lt2_volatile_wr6_explicit_values[^,;\n]*,"
                rf"[ \t]*r{register}[ \t]*$",
                optimized_volatile_wr6_store,
                re.IGNORECASE | re.MULTILINE,
            )) != 4:
                raise AssertionError(
                    "volatile WR6 store lost its byte-store tripwire "
                    f"(R{register} count changed):\n"
                    f"{optimized_volatile_wr6_store}"
                )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*[^;\n]*"
            r"_lt2_(?:wr6_pointer_roundtrip_PARM_3|pointer_slot)"
            r"[^;\n]*\+[ \t]*(?:0x0001|1)\)?[ \t]*$",
            optimized_pointer_wr6,
            re.IGNORECASE | re.MULTILINE,
        )) != 2:
            raise AssertionError(
                "LT-2 did not select both nonzero-offset WR6 pointer loads:\n"
                f"{optimized_pointer_wr6}"
            )
        if len(re.findall(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_pointer_slot[^,;\n]*"
            r"\+[ \t]*(?:0x0001|1)\)?[ \t]*,[ \t]*wr6[ \t]*$",
            optimized_pointer_wr6,
            re.IGNORECASE | re.MULTILINE,
        )) != 1:
            raise AssertionError(
                "LT-2 did not select the nonzero-offset WR6 pointer store:\n"
                f"{optimized_pointer_wr6}"
            )
        if re.search(
            r"^[ \t]*mov[ \t]+wr6,[ \t]*[^;\n]*"
            r"_lt2_volatile_pointer_slot",
            optimized_volatile_pointer_wr6,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 nonzero-offset WR6 load crossed the volatile guard:\n"
                f"{optimized_volatile_pointer_wr6}"
            )
        for register, offset in ((6, 1), (7, 2)):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*[^;\n]*"
                rf"_lt2_volatile_pointer_slot[^;\n]*\+[ \t]*{offset}\)?",
                optimized_volatile_pointer_wr6,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile nonzero-offset pointer load lost its byte "
                    f"tripwire (R{register} missing):\n"
                    f"{optimized_volatile_pointer_wr6}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_dword_results[^,;\n]*,"
            r"[ \t]*dr12[ \t]*$",
            optimized_dword_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select native DR12 memory store:\n"
                f"{optimized_dword_store}"
            )
        for register in ("wr8", "wr12", "wr14"):
            if not re.search(
                r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_word_results[^,;\n]*,"
                rf"[ \t]*{register}[ \t]*$",
                optimized_word_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"LT-2 did not select native {register.upper()} "
                    f"memory store:\n{optimized_word_store}"
                )
        if not re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_dword_results[^,;\n]*,"
            r"[ \t]*dr4[ \t]*$",
            optimized_dword_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 did not select explicit-offset DR4 memory store:\n"
                f"{optimized_dword_store}"
            )
        for register in ("wr2", "wr4"):
            if not re.search(
                r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_word_results[^,;\n]*,"
                rf"[ \t]*{register}[ \t]*$",
                optimized_word_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"LT-2 did not select explicit-offset "
                    f"{register.upper()} memory store:\n"
                    f"{optimized_word_store}"
                )
        if re.search(
            r"^[ \t]*mov[ \t]+[^,;\n]*_lt2_volatile_(?:dword|word)_results"
            r"[^,;\n]*,[ \t]*(?:dr|wr)[0-9]+[ \t]*$",
            optimized_volatile_store,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "LT-2 native store crossed the volatile guard:\n"
                f"{optimized_volatile_store}"
            )
        for register in (2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*mov[ \t]+[^,;\n]*_lt2_volatile_dword_results"
                rf"[^,;\n]*,[ \t]*r{register}[ \t]*$",
                optimized_volatile_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile dword store lost its byte-store tripwire "
                    f"(R{register} missing):\n{optimized_volatile_store}"
                )

        for name, body in (
            ("dword", optimized_volatile_dword_load),
            ("word", optimized_volatile_word_load),
        ):
            if re.search(
                r"^[ \t]*mov[ \t]+(?:dr|wr)[0-9]+,"
                rf"[ \t]*[^;\n]*_lt2_volatile_{name}_values",
                body,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "LT-2 native load crossed the volatile guard:\n"
                    f"{body}"
                )
        for register in (4, 5, 6, 7, 12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_volatile_dword_values",
                optimized_volatile_dword_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile dword load lost its byte-load tripwire "
                    f"(R{register} missing):\n"
                    f"{optimized_volatile_dword_load}"
                )
        for register in (2, 3, 4, 5, 8, 9, 12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_volatile_word_values",
                optimized_volatile_word_load,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "volatile word load lost its byte-load tripwire "
                    f"(R{register} missing):\n"
                    f"{optimized_volatile_word_load}"
                )

        baseline_dword = function_body(
            native_move_assembly["no-peep"], "lt2_native_dword_load"
        )
        baseline_word = function_body(
            native_move_assembly["no-peep"], "lt2_native_word_load"
        )
        baseline_dword_store = function_body(
            native_move_assembly["no-peep"], "lt2_native_dword_store"
        )
        baseline_word_store = function_body(
            native_move_assembly["no-peep"], "lt2_native_word_store"
        )
        baseline_pointer_wr6 = function_body(
            native_move_assembly["no-peep"], "lt2_wr6_pointer_roundtrip"
        )
        for register, offset in ((6, 1), (7, 2)):
            if len(re.findall(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*[^;\n]*"
                rf"_lt2_(?:wr6_pointer_roundtrip_PARM_3|pointer_slot)"
                rf"[^;\n]*\+[ \t]*(?:0x000{offset}|{offset})\)?",
                baseline_pointer_wr6,
                re.IGNORECASE | re.MULTILINE,
            )) != 2:
                raise AssertionError(
                    "no-peep baseline lost its nonzero-offset pointer load "
                    f"tripwire (R{register} count changed):\n"
                    f"{baseline_pointer_wr6}"
                )
            if not re.search(
                rf"^[ \t]*mov[ \t]+[^,;\n]*_lt2_pointer_slot[^,;\n]*"
                rf"\+[ \t]*(?:0x000{offset}|{offset})\)?[ \t]*,[ \t]*"
                rf"r{register}[ \t]*$",
                baseline_pointer_wr6,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline lost its nonzero-offset pointer store "
                    f"tripwire (R{register} missing):\n"
                    f"{baseline_pointer_wr6}"
                )
        for register in (12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_dword_values",
                baseline_dword,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the high-bank "
                    f"byte-load sequence (R{register} missing):\n"
                    f"{baseline_dword}"
                )
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_word_values",
                baseline_word,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the high-bank "
                    f"word byte-load sequence (R{register} missing):\n"
                    f"{baseline_word}"
                )
            if not re.search(
                rf"^[ \t]*mov[ \t]+[^,;\n]*_lt2_dword_results"
                rf"[^,;\n]*,[ \t]*r{register}[ \t]*$",
                baseline_dword_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the high-bank "
                    f"dword byte-store sequence (R{register} missing):\n"
                    f"{baseline_dword_store}"
                )
        for register in (8, 9):
            if not re.search(
                rf"^[ \t]*mov[ \t]+r{register},[ \t]*"
                rf"[^;\n]*_lt2_word_values",
                baseline_word,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the WR8 byte-load "
                    f"sequence (R{register} missing):\n{baseline_word}"
                )
            if not re.search(
                rf"^[ \t]*mov[ \t]+[^,;\n]*_lt2_word_results"
                rf"[^,;\n]*,[ \t]*r{register}[ \t]*$",
                baseline_word_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the WR8 byte-store "
                    f"sequence (R{register} missing):\n{baseline_word_store}"
                )

        for register in (12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*mov[ \t]+[^,;\n]*_lt2_word_results"
                rf"[^,;\n]*,[ \t]*r{register}[ \t]*$",
                baseline_word_store,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    "no-peep baseline no longer exposes the high-bank "
                    f"word byte-store sequence (R{register} missing):\n"
                    f"{baseline_word_store}"
                )

        native_count, native_bytes = selected_move_bytes(
            native_move_listing["optimized"], True
        )
        byte_count, byte_bytes = selected_move_bytes(
            native_move_listing["no-peep"], False
        )
        if native_count != 7 or byte_count != 18:
            raise AssertionError(
                "LT-2 isolated native-move accounting lost its expected "
                f"instruction population: native={native_count}, "
                f"byte-baseline={byte_count}"
            )
        isolated_saved = byte_bytes - native_bytes
        if (byte_bytes, native_bytes, isolated_saved) != (54, 21, 33):
            raise AssertionError(
                "LT-2 isolated native-move byte delta changed: "
                f"{byte_bytes}->{native_bytes} (-{isolated_saved})"
            )

        native_store_count, native_store_bytes = selected_store_bytes(
            native_move_listing["optimized"], True
        )
        byte_store_count, byte_store_bytes = selected_store_bytes(
            native_move_listing["no-peep"], False
        )
        if native_store_count != 5 or byte_store_count != 12:
            raise AssertionError(
                "LT-2 isolated native-store accounting lost its expected "
                f"instruction population: native={native_store_count}, "
                f"byte-baseline={byte_store_count}"
            )
        isolated_store_saved = byte_store_bytes - native_store_bytes
        if (byte_store_bytes, native_store_bytes,
            isolated_store_saved) != (36, 15, 21):
            raise AssertionError(
                "LT-2 isolated native-store byte delta changed: "
                f"{byte_store_bytes}->{native_store_bytes} "
                f"(-{isolated_store_saved})"
            )

        reverse_native_count, reverse_native_bytes = (
            selected_reverse_high_store_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_byte_count, reverse_byte_bytes = (
            selected_reverse_high_store_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_store_saved = reverse_byte_bytes - reverse_native_bytes
        if (reverse_native_count, reverse_byte_count, reverse_byte_bytes,
            reverse_native_bytes, reverse_store_saved) != (1, 4, 12, 3, 9):
            raise AssertionError(
                "LT-2 reverse-order high-register store delta changed: "
                f"count {reverse_byte_count}->{reverse_native_count}, "
                f"bytes {reverse_byte_bytes}->{reverse_native_bytes} "
                f"(-{reverse_store_saved})"
            )

        reverse_wr14_native_count, reverse_wr14_native_bytes = (
            selected_reverse_wr14_store_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_wr14_byte_count, reverse_wr14_byte_bytes = (
            selected_reverse_wr14_store_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_wr14_saved = (
            reverse_wr14_byte_bytes - reverse_wr14_native_bytes
        )
        if (reverse_wr14_native_count, reverse_wr14_byte_count,
            reverse_wr14_byte_bytes, reverse_wr14_native_bytes,
            reverse_wr14_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR14 store delta changed: "
                f"count {reverse_wr14_byte_count}->"
                f"{reverse_wr14_native_count}, bytes "
                f"{reverse_wr14_byte_bytes}->{reverse_wr14_native_bytes} "
                f"(-{reverse_wr14_saved})"
            )

        reverse_wr12_native_count, reverse_wr12_native_bytes = (
            selected_reverse_wr12_store_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_wr12_byte_count, reverse_wr12_byte_bytes = (
            selected_reverse_wr12_store_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_wr12_saved = (
            reverse_wr12_byte_bytes - reverse_wr12_native_bytes
        )
        if (reverse_wr12_native_count, reverse_wr12_byte_count,
            reverse_wr12_byte_bytes, reverse_wr12_native_bytes,
            reverse_wr12_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR12 store delta changed: "
                f"count {reverse_wr12_byte_count}->"
                f"{reverse_wr12_native_count}, bytes "
                f"{reverse_wr12_byte_bytes}->{reverse_wr12_native_bytes} "
                f"(-{reverse_wr12_saved})"
            )

        reverse_wr8_native_count, reverse_wr8_native_bytes = (
            selected_reverse_wr8_store_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_wr8_byte_count, reverse_wr8_byte_bytes = (
            selected_reverse_wr8_store_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_wr8_saved = (
            reverse_wr8_byte_bytes - reverse_wr8_native_bytes
        )
        if (reverse_wr8_native_count, reverse_wr8_byte_count,
            reverse_wr8_byte_bytes, reverse_wr8_native_bytes,
            reverse_wr8_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR8 store delta changed: "
                f"count {reverse_wr8_byte_count}->"
                f"{reverse_wr8_native_count}, bytes "
                f"{reverse_wr8_byte_bytes}->{reverse_wr8_native_bytes} "
                f"(-{reverse_wr8_saved})"
            )

        reverse_wr8_load_native_count, reverse_wr8_load_native_bytes = (
            selected_reverse_wr8_load_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_wr8_load_byte_count, reverse_wr8_load_byte_bytes = (
            selected_reverse_wr8_load_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_wr8_load_saved = (
            reverse_wr8_load_byte_bytes - reverse_wr8_load_native_bytes
        )
        if (reverse_wr8_load_native_count, reverse_wr8_load_byte_count,
            reverse_wr8_load_byte_bytes, reverse_wr8_load_native_bytes,
            reverse_wr8_load_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR8 load delta changed: "
                f"count {reverse_wr8_load_byte_count}->"
                f"{reverse_wr8_load_native_count}, bytes "
                f"{reverse_wr8_load_byte_bytes}->"
                f"{reverse_wr8_load_native_bytes} "
                f"(-{reverse_wr8_load_saved})"
            )

        reverse_dr12_load_native_count, reverse_dr12_load_native_bytes = (
            selected_reverse_dr12_load_bytes(
                native_move_listing["stack-optimized"], True
            )
        )
        reverse_dr12_load_byte_count, reverse_dr12_load_byte_bytes = (
            selected_reverse_dr12_load_bytes(
                native_move_listing["stack-no-peep"], False
            )
        )
        reverse_dr12_load_saved = (
            reverse_dr12_load_byte_bytes - reverse_dr12_load_native_bytes
        )
        if (reverse_dr12_load_native_count, reverse_dr12_load_byte_count,
            reverse_dr12_load_byte_bytes, reverse_dr12_load_native_bytes,
            reverse_dr12_load_saved) != (1, 4, 12, 3, 9):
            raise AssertionError(
                "LT-2 reverse-order DR12 load delta changed: "
                f"count {reverse_dr12_load_byte_count}->"
                f"{reverse_dr12_load_native_count}, bytes "
                f"{reverse_dr12_load_byte_bytes}->"
                f"{reverse_dr12_load_native_bytes} "
                f"(-{reverse_dr12_load_saved})"
            )

        reverse_wr14_load_native_count, reverse_wr14_load_native_bytes = (
            selected_reverse_wr14_load_bytes(
                native_move_listing["optimized"], True
            )
        )
        reverse_wr14_load_byte_count, reverse_wr14_load_byte_bytes = (
            selected_reverse_wr14_load_bytes(
                native_move_listing["no-peep"], False
            )
        )
        reverse_wr14_load_saved = (
            reverse_wr14_load_byte_bytes - reverse_wr14_load_native_bytes
        )
        if (reverse_wr14_load_native_count, reverse_wr14_load_byte_count,
            reverse_wr14_load_byte_bytes, reverse_wr14_load_native_bytes,
            reverse_wr14_load_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR14 load delta changed: "
                f"count {reverse_wr14_load_byte_count}->"
                f"{reverse_wr14_load_native_count}, bytes "
                f"{reverse_wr14_load_byte_bytes}->"
                f"{reverse_wr14_load_native_bytes} "
                f"(-{reverse_wr14_load_saved})"
            )

        reverse_wr12_load_native_count, reverse_wr12_load_native_bytes = (
            selected_reverse_wr12_load_bytes(
                native_move_listing["optimized"], True
            )
        )
        reverse_wr12_load_byte_count, reverse_wr12_load_byte_bytes = (
            selected_reverse_wr12_load_bytes(
                native_move_listing["no-peep"], False
            )
        )
        reverse_wr12_load_saved = (
            reverse_wr12_load_byte_bytes - reverse_wr12_load_native_bytes
        )
        if (reverse_wr12_load_native_count, reverse_wr12_load_byte_count,
            reverse_wr12_load_byte_bytes, reverse_wr12_load_native_bytes,
            reverse_wr12_load_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 reverse-order WR12 load delta changed: "
                f"count {reverse_wr12_load_byte_count}->"
                f"{reverse_wr12_load_native_count}, bytes "
                f"{reverse_wr12_load_byte_bytes}->"
                f"{reverse_wr12_load_native_bytes} "
                f"(-{reverse_wr12_load_saved})"
            )

        reverse_wr4_register_copy_native_count, \
            reverse_wr4_register_copy_native_bytes = (
                selected_reverse_wr4_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        reverse_wr4_register_copy_byte_count, \
            reverse_wr4_register_copy_byte_bytes = (
                selected_reverse_wr4_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        reverse_wr4_register_copy_saved = (
            reverse_wr4_register_copy_byte_bytes -
            reverse_wr4_register_copy_native_bytes
        )
        if (reverse_wr4_register_copy_native_count,
            reverse_wr4_register_copy_byte_count,
            reverse_wr4_register_copy_byte_bytes,
            reverse_wr4_register_copy_native_bytes,
            reverse_wr4_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 reverse-order WR4<-WR14 register-copy delta changed: "
                f"count {reverse_wr4_register_copy_byte_count}->"
                f"{reverse_wr4_register_copy_native_count}, bytes "
                f"{reverse_wr4_register_copy_byte_bytes}->"
                f"{reverse_wr4_register_copy_native_bytes} "
                f"(-{reverse_wr4_register_copy_saved})"
            )

        reverse_wr6_register_copy_native_count, \
            reverse_wr6_register_copy_native_bytes = (
                selected_reverse_wr6_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        reverse_wr6_register_copy_byte_count, \
            reverse_wr6_register_copy_byte_bytes = (
                selected_reverse_wr6_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        reverse_wr6_register_copy_saved = (
            reverse_wr6_register_copy_byte_bytes -
            reverse_wr6_register_copy_native_bytes
        )
        if (reverse_wr6_register_copy_native_count,
            reverse_wr6_register_copy_byte_count,
            reverse_wr6_register_copy_byte_bytes,
            reverse_wr6_register_copy_native_bytes,
            reverse_wr6_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 reverse-order WR6<-WR14 register-copy delta changed: "
                f"count {reverse_wr6_register_copy_byte_count}->"
                f"{reverse_wr6_register_copy_native_count}, bytes "
                f"{reverse_wr6_register_copy_byte_bytes}->"
                f"{reverse_wr6_register_copy_native_bytes} "
                f"(-{reverse_wr6_register_copy_saved})"
            )

        reverse_wr8_wr14_register_copy_native_count, \
            reverse_wr8_wr14_register_copy_native_bytes = (
                selected_reverse_wr8_wr14_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        reverse_wr8_wr14_register_copy_byte_count, \
            reverse_wr8_wr14_register_copy_byte_bytes = (
                selected_reverse_wr8_wr14_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        reverse_wr8_wr14_register_copy_saved = (
            reverse_wr8_wr14_register_copy_byte_bytes -
            reverse_wr8_wr14_register_copy_native_bytes
        )
        if (reverse_wr8_wr14_register_copy_native_count,
            reverse_wr8_wr14_register_copy_byte_count,
            reverse_wr8_wr14_register_copy_byte_bytes,
            reverse_wr8_wr14_register_copy_native_bytes,
            reverse_wr8_wr14_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 reverse-order WR8<-WR14 register-copy delta changed: "
                f"count {reverse_wr8_wr14_register_copy_byte_count}->"
                f"{reverse_wr8_wr14_register_copy_native_count}, bytes "
                f"{reverse_wr8_wr14_register_copy_byte_bytes}->"
                f"{reverse_wr8_wr14_register_copy_native_bytes} "
                f"(-{reverse_wr8_wr14_register_copy_saved})"
            )

        wr2_wr14_register_copy_native_count, \
            wr2_wr14_register_copy_native_bytes = (
                selected_wr2_wr14_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr2_wr14_register_copy_byte_count, \
            wr2_wr14_register_copy_byte_bytes = (
                selected_wr2_wr14_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr2_wr14_register_copy_saved = (
            wr2_wr14_register_copy_byte_bytes -
            wr2_wr14_register_copy_native_bytes
        )
        if (wr2_wr14_register_copy_native_count,
            wr2_wr14_register_copy_byte_count,
            wr2_wr14_register_copy_byte_bytes,
            wr2_wr14_register_copy_native_bytes,
            wr2_wr14_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR2<-WR14 register-copy delta changed: "
                f"count {wr2_wr14_register_copy_byte_count}->"
                f"{wr2_wr14_register_copy_native_count}, bytes "
                f"{wr2_wr14_register_copy_byte_bytes}->"
                f"{wr2_wr14_register_copy_native_bytes} "
                f"(-{wr2_wr14_register_copy_saved})"
            )

        wr14_wr8_register_copy_native_count, \
            wr14_wr8_register_copy_native_bytes = (
                selected_wr14_wr8_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr14_wr8_register_copy_byte_count, \
            wr14_wr8_register_copy_byte_bytes = (
                selected_wr14_wr8_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr14_wr8_register_copy_saved = (
            wr14_wr8_register_copy_byte_bytes -
            wr14_wr8_register_copy_native_bytes
        )
        if (wr14_wr8_register_copy_native_count,
            wr14_wr8_register_copy_byte_count,
            wr14_wr8_register_copy_byte_bytes,
            wr14_wr8_register_copy_native_bytes,
            wr14_wr8_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR14<-WR8 register-copy delta changed: "
                f"count {wr14_wr8_register_copy_byte_count}->"
                f"{wr14_wr8_register_copy_native_count}, bytes "
                f"{wr14_wr8_register_copy_byte_bytes}->"
                f"{wr14_wr8_register_copy_native_bytes} "
                f"(-{wr14_wr8_register_copy_saved})"
            )

        wr12_wr4_register_copy_native_count, \
            wr12_wr4_register_copy_native_bytes = (
                selected_wr12_wr4_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr12_wr4_register_copy_byte_count, \
            wr12_wr4_register_copy_byte_bytes = (
                selected_wr12_wr4_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr12_wr4_register_copy_saved = (
            wr12_wr4_register_copy_byte_bytes -
            wr12_wr4_register_copy_native_bytes
        )
        if (wr12_wr4_register_copy_native_count,
            wr12_wr4_register_copy_byte_count,
            wr12_wr4_register_copy_byte_bytes,
            wr12_wr4_register_copy_native_bytes,
            wr12_wr4_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR12<-WR4 register-copy delta changed: "
                f"count {wr12_wr4_register_copy_byte_count}->"
                f"{wr12_wr4_register_copy_native_count}, bytes "
                f"{wr12_wr4_register_copy_byte_bytes}->"
                f"{wr12_wr4_register_copy_native_bytes} "
                f"(-{wr12_wr4_register_copy_saved})"
            )

        wr12_wr2_register_copy_native_count, \
            wr12_wr2_register_copy_native_bytes = (
                selected_wr12_wr2_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr12_wr2_register_copy_byte_count, \
            wr12_wr2_register_copy_byte_bytes = (
                selected_wr12_wr2_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr12_wr2_register_copy_saved = (
            wr12_wr2_register_copy_byte_bytes -
            wr12_wr2_register_copy_native_bytes
        )
        if (wr12_wr2_register_copy_native_count,
            wr12_wr2_register_copy_byte_count,
            wr12_wr2_register_copy_byte_bytes,
            wr12_wr2_register_copy_native_bytes,
            wr12_wr2_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR12<-WR2 register-copy delta changed: "
                f"count {wr12_wr2_register_copy_byte_count}->"
                f"{wr12_wr2_register_copy_native_count}, bytes "
                f"{wr12_wr2_register_copy_byte_bytes}->"
                f"{wr12_wr2_register_copy_native_bytes} "
                f"(-{wr12_wr2_register_copy_saved})"
            )

        wr14_wr4_register_copy_native_count, \
            wr14_wr4_register_copy_native_bytes = (
                selected_wr14_wr4_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr14_wr4_register_copy_byte_count, \
            wr14_wr4_register_copy_byte_bytes = (
                selected_wr14_wr4_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr14_wr4_register_copy_saved = (
            wr14_wr4_register_copy_byte_bytes -
            wr14_wr4_register_copy_native_bytes
        )
        if (wr14_wr4_register_copy_native_count,
            wr14_wr4_register_copy_byte_count,
            wr14_wr4_register_copy_byte_bytes,
            wr14_wr4_register_copy_native_bytes,
            wr14_wr4_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR14<-WR4 register-copy delta changed: "
                f"count {wr14_wr4_register_copy_byte_count}->"
                f"{wr14_wr4_register_copy_native_count}, bytes "
                f"{wr14_wr4_register_copy_byte_bytes}->"
                f"{wr14_wr4_register_copy_native_bytes} "
                f"(-{wr14_wr4_register_copy_saved})"
            )

        wr8_wr4_register_copy_native_count, \
            wr8_wr4_register_copy_native_bytes = (
                selected_wr8_wr4_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr8_wr4_register_copy_byte_count, \
            wr8_wr4_register_copy_byte_bytes = (
                selected_wr8_wr4_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr8_wr4_register_copy_saved = (
            wr8_wr4_register_copy_byte_bytes -
            wr8_wr4_register_copy_native_bytes
        )
        if (wr8_wr4_register_copy_native_count,
            wr8_wr4_register_copy_byte_count,
            wr8_wr4_register_copy_byte_bytes,
            wr8_wr4_register_copy_native_bytes,
            wr8_wr4_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR8<-WR4 register-copy delta changed: "
                f"count {wr8_wr4_register_copy_byte_count}->"
                f"{wr8_wr4_register_copy_native_count}, bytes "
                f"{wr8_wr4_register_copy_byte_bytes}->"
                f"{wr8_wr4_register_copy_native_bytes} "
                f"(-{wr8_wr4_register_copy_saved})"
            )

        wr12_wr6_register_copy_native_count, \
            wr12_wr6_register_copy_native_bytes = (
                selected_wr12_wr6_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr12_wr6_register_copy_byte_count, \
            wr12_wr6_register_copy_byte_bytes = (
                selected_wr12_wr6_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr12_wr6_register_copy_saved = (
            wr12_wr6_register_copy_byte_bytes -
            wr12_wr6_register_copy_native_bytes
        )
        if (wr12_wr6_register_copy_native_count,
            wr12_wr6_register_copy_byte_count,
            wr12_wr6_register_copy_byte_bytes,
            wr12_wr6_register_copy_native_bytes,
            wr12_wr6_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR12<-WR6 register-copy delta changed: "
                f"count {wr12_wr6_register_copy_byte_count}->"
                f"{wr12_wr6_register_copy_native_count}, bytes "
                f"{wr12_wr6_register_copy_byte_bytes}->"
                f"{wr12_wr6_register_copy_native_bytes} "
                f"(-{wr12_wr6_register_copy_saved})"
            )

        wr14_wr6_register_copy_native_count, \
            wr14_wr6_register_copy_native_bytes = (
                selected_wr14_wr6_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr14_wr6_register_copy_byte_count, \
            wr14_wr6_register_copy_byte_bytes = (
                selected_wr14_wr6_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr14_wr6_register_copy_saved = (
            wr14_wr6_register_copy_byte_bytes -
            wr14_wr6_register_copy_native_bytes
        )
        if (wr14_wr6_register_copy_native_count,
            wr14_wr6_register_copy_byte_count,
            wr14_wr6_register_copy_byte_bytes,
            wr14_wr6_register_copy_native_bytes,
            wr14_wr6_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR14<-WR6 register-copy delta changed: "
                f"count {wr14_wr6_register_copy_byte_count}->"
                f"{wr14_wr6_register_copy_native_count}, bytes "
                f"{wr14_wr6_register_copy_byte_bytes}->"
                f"{wr14_wr6_register_copy_native_bytes} "
                f"(-{wr14_wr6_register_copy_saved})"
            )

        wr14_wr2_register_copy_native_count, \
            wr14_wr2_register_copy_native_bytes = (
                selected_wr14_wr2_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr14_wr2_register_copy_byte_count, \
            wr14_wr2_register_copy_byte_bytes = (
                selected_wr14_wr2_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr14_wr2_register_copy_saved = (
            wr14_wr2_register_copy_byte_bytes -
            wr14_wr2_register_copy_native_bytes
        )
        if (wr14_wr2_register_copy_native_count,
            wr14_wr2_register_copy_byte_count,
            wr14_wr2_register_copy_byte_bytes,
            wr14_wr2_register_copy_native_bytes,
            wr14_wr2_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR14<-WR2 register-copy delta changed: "
                f"count {wr14_wr2_register_copy_byte_count}->"
                f"{wr14_wr2_register_copy_native_count}, bytes "
                f"{wr14_wr2_register_copy_byte_bytes}->"
                f"{wr14_wr2_register_copy_native_bytes} "
                f"(-{wr14_wr2_register_copy_saved})"
            )

        wr8_wr6_register_copy_native_count, \
            wr8_wr6_register_copy_native_bytes = (
                selected_wr8_wr6_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr8_wr6_register_copy_byte_count, \
            wr8_wr6_register_copy_byte_bytes = (
                selected_wr8_wr6_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr8_wr6_register_copy_saved = (
            wr8_wr6_register_copy_byte_bytes -
            wr8_wr6_register_copy_native_bytes
        )
        if (wr8_wr6_register_copy_native_count,
            wr8_wr6_register_copy_byte_count,
            wr8_wr6_register_copy_byte_bytes,
            wr8_wr6_register_copy_native_bytes,
            wr8_wr6_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR8<-WR6 register-copy delta changed: "
                f"count {wr8_wr6_register_copy_byte_count}->"
                f"{wr8_wr6_register_copy_native_count}, bytes "
                f"{wr8_wr6_register_copy_byte_bytes}->"
                f"{wr8_wr6_register_copy_native_bytes} "
                f"(-{wr8_wr6_register_copy_saved})"
            )

        wr8_wr2_register_copy_native_count, \
            wr8_wr2_register_copy_native_bytes = (
                selected_wr8_wr2_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr8_wr2_register_copy_byte_count, \
            wr8_wr2_register_copy_byte_bytes = (
                selected_wr8_wr2_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr8_wr2_register_copy_saved = (
            wr8_wr2_register_copy_byte_bytes -
            wr8_wr2_register_copy_native_bytes
        )
        if (wr8_wr2_register_copy_native_count,
            wr8_wr2_register_copy_byte_count,
            wr8_wr2_register_copy_byte_bytes,
            wr8_wr2_register_copy_native_bytes,
            wr8_wr2_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR8<-WR2 register-copy delta changed: "
                f"count {wr8_wr2_register_copy_byte_count}->"
                f"{wr8_wr2_register_copy_native_count}, bytes "
                f"{wr8_wr2_register_copy_byte_bytes}->"
                f"{wr8_wr2_register_copy_native_bytes} "
                f"(-{wr8_wr2_register_copy_saved})"
            )

        wr12_wr8_register_copy_native_count, \
            wr12_wr8_register_copy_native_bytes = (
                selected_wr12_wr8_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr12_wr8_register_copy_byte_count, \
            wr12_wr8_register_copy_byte_bytes = (
                selected_wr12_wr8_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr12_wr8_register_copy_saved = (
            wr12_wr8_register_copy_byte_bytes -
            wr12_wr8_register_copy_native_bytes
        )
        if (wr12_wr8_register_copy_native_count,
            wr12_wr8_register_copy_byte_count,
            wr12_wr8_register_copy_byte_bytes,
            wr12_wr8_register_copy_native_bytes,
            wr12_wr8_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR12<-WR8 register-copy delta changed: "
                f"count {wr12_wr8_register_copy_byte_count}->"
                f"{wr12_wr8_register_copy_native_count}, bytes "
                f"{wr12_wr8_register_copy_byte_bytes}->"
                f"{wr12_wr8_register_copy_native_bytes} "
                f"(-{wr12_wr8_register_copy_saved})"
            )

        reverse_wr12_register_copy_native_count, \
            reverse_wr12_register_copy_native_bytes = (
                selected_reverse_wr12_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        reverse_wr12_register_copy_byte_count, \
            reverse_wr12_register_copy_byte_bytes = (
                selected_reverse_wr12_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        reverse_wr12_register_copy_saved = (
            reverse_wr12_register_copy_byte_bytes -
            reverse_wr12_register_copy_native_bytes
        )
        if (reverse_wr12_register_copy_native_count,
            reverse_wr12_register_copy_byte_count,
            reverse_wr12_register_copy_byte_bytes,
            reverse_wr12_register_copy_native_bytes,
            reverse_wr12_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 reverse-order WR12<-WR14 register-copy delta changed: "
                f"count {reverse_wr12_register_copy_byte_count}->"
                f"{reverse_wr12_register_copy_native_count}, bytes "
                f"{reverse_wr12_register_copy_byte_bytes}->"
                f"{reverse_wr12_register_copy_native_bytes} "
                f"(-{reverse_wr12_register_copy_saved})"
            )

        reverse_wr14_register_copy_native_count, \
            reverse_wr14_register_copy_native_bytes = (
                selected_reverse_wr14_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        reverse_wr14_register_copy_byte_count, \
            reverse_wr14_register_copy_byte_bytes = (
                selected_reverse_wr14_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        reverse_wr14_register_copy_saved = (
            reverse_wr14_register_copy_byte_bytes -
            reverse_wr14_register_copy_native_bytes
        )
        if (reverse_wr14_register_copy_native_count,
            reverse_wr14_register_copy_byte_count,
            reverse_wr14_register_copy_byte_bytes,
            reverse_wr14_register_copy_native_bytes,
            reverse_wr14_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 reverse-order WR14<-WR12 register-copy delta changed: "
                f"count {reverse_wr14_register_copy_byte_count}->"
                f"{reverse_wr14_register_copy_native_count}, bytes "
                f"{reverse_wr14_register_copy_byte_bytes}->"
                f"{reverse_wr14_register_copy_native_bytes} "
                f"(-{reverse_wr14_register_copy_saved})"
            )

        wr4_wr12_register_copy_native_count, \
            wr4_wr12_register_copy_native_bytes = (
                selected_wr4_wr12_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr4_wr12_register_copy_byte_count, \
            wr4_wr12_register_copy_byte_bytes = (
                selected_wr4_wr12_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr4_wr12_register_copy_saved = (
            wr4_wr12_register_copy_byte_bytes -
            wr4_wr12_register_copy_native_bytes
        )
        if (wr4_wr12_register_copy_native_count,
            wr4_wr12_register_copy_byte_count,
            wr4_wr12_register_copy_byte_bytes,
            wr4_wr12_register_copy_native_bytes,
            wr4_wr12_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR4<-WR12 register-copy delta changed: "
                f"count {wr4_wr12_register_copy_byte_count}->"
                f"{wr4_wr12_register_copy_native_count}, bytes "
                f"{wr4_wr12_register_copy_byte_bytes}->"
                f"{wr4_wr12_register_copy_native_bytes} "
                f"(-{wr4_wr12_register_copy_saved})"
            )

        wr6_wr12_register_copy_native_count, \
            wr6_wr12_register_copy_native_bytes = (
                selected_wr6_wr12_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr6_wr12_register_copy_byte_count, \
            wr6_wr12_register_copy_byte_bytes = (
                selected_wr6_wr12_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr6_wr12_register_copy_saved = (
            wr6_wr12_register_copy_byte_bytes -
            wr6_wr12_register_copy_native_bytes
        )
        if (wr6_wr12_register_copy_native_count,
            wr6_wr12_register_copy_byte_count,
            wr6_wr12_register_copy_byte_bytes,
            wr6_wr12_register_copy_native_bytes,
            wr6_wr12_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR6<-WR12 register-copy delta changed: "
                f"count {wr6_wr12_register_copy_byte_count}->"
                f"{wr6_wr12_register_copy_native_count}, bytes "
                f"{wr6_wr12_register_copy_byte_bytes}->"
                f"{wr6_wr12_register_copy_native_bytes} "
                f"(-{wr6_wr12_register_copy_saved})"
            )

        wr2_wr12_register_copy_native_count, \
            wr2_wr12_register_copy_native_bytes = (
                selected_wr2_wr12_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr2_wr12_register_copy_byte_count, \
            wr2_wr12_register_copy_byte_bytes = (
                selected_wr2_wr12_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr2_wr12_register_copy_saved = (
            wr2_wr12_register_copy_byte_bytes -
            wr2_wr12_register_copy_native_bytes
        )
        if (wr2_wr12_register_copy_native_count,
            wr2_wr12_register_copy_byte_count,
            wr2_wr12_register_copy_byte_bytes,
            wr2_wr12_register_copy_native_bytes,
            wr2_wr12_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR2<-WR12 register-copy delta changed: "
                f"count {wr2_wr12_register_copy_byte_count}->"
                f"{wr2_wr12_register_copy_native_count}, bytes "
                f"{wr2_wr12_register_copy_byte_bytes}->"
                f"{wr2_wr12_register_copy_native_bytes} "
                f"(-{wr2_wr12_register_copy_saved})"
            )

        wr8_wr12_register_copy_native_count, \
            wr8_wr12_register_copy_native_bytes = (
                selected_wr8_wr12_register_copy_bytes(
                    native_move_listing["optimized"], True
                )
            )
        wr8_wr12_register_copy_byte_count, \
            wr8_wr12_register_copy_byte_bytes = (
                selected_wr8_wr12_register_copy_bytes(
                    native_move_listing["no-peep"], False
                )
            )
        wr8_wr12_register_copy_saved = (
            wr8_wr12_register_copy_byte_bytes -
            wr8_wr12_register_copy_native_bytes
        )
        if (wr8_wr12_register_copy_native_count,
            wr8_wr12_register_copy_byte_count,
            wr8_wr12_register_copy_byte_bytes,
            wr8_wr12_register_copy_native_bytes,
            wr8_wr12_register_copy_saved) != (1, 2, 4, 2, 2):
            raise AssertionError(
                "LT-2 WR8<-WR12 register-copy delta changed: "
                f"count {wr8_wr12_register_copy_byte_count}->"
                f"{wr8_wr12_register_copy_native_count}, bytes "
                f"{wr8_wr12_register_copy_byte_bytes}->"
                f"{wr8_wr12_register_copy_native_bytes} "
                f"(-{wr8_wr12_register_copy_saved})"
            )

        low_native_count, low_native_bytes = selected_explicit_low_load_bytes(
            native_move_listing["optimized"], True
        )
        low_byte_count, low_byte_bytes = selected_explicit_low_load_bytes(
            native_move_listing["no-peep"], False
        )
        low_load_saved = low_byte_bytes - low_native_bytes
        if (low_native_count, low_byte_count, low_byte_bytes,
            low_native_bytes, low_load_saved) != (4, 10, 30, 12, 18):
            raise AssertionError(
                "LT-2 explicit-offset low-register load delta changed: "
                f"count {low_byte_count}->{low_native_count}, bytes "
                f"{low_byte_bytes}->{low_native_bytes} (-{low_load_saved})"
            )

        low_store_native_count, low_store_native_bytes = (
            selected_explicit_low_store_bytes(
                native_move_listing["optimized"], True
            )
        )
        low_store_byte_count, low_store_byte_bytes = (
            selected_explicit_low_store_bytes(
                native_move_listing["no-peep"], False
            )
        )
        low_store_saved = low_store_byte_bytes - low_store_native_bytes
        if (low_store_native_count, low_store_byte_count,
            low_store_byte_bytes, low_store_native_bytes,
            low_store_saved) != (4, 8, 24, 12, 12):
            raise AssertionError(
                "LT-2 explicit-offset low-register store delta changed: "
                f"count {low_store_byte_count}->{low_store_native_count}, "
                f"bytes {low_store_byte_bytes}->{low_store_native_bytes} "
                f"(-{low_store_saved})"
            )

        wr6_native_count, wr6_native_bytes = selected_explicit_wr6_load_bytes(
            native_move_listing["optimized"], True
        )
        wr6_byte_count, wr6_byte_bytes = selected_explicit_wr6_load_bytes(
            native_move_listing["no-peep"], False
        )
        wr6_load_saved = wr6_byte_bytes - wr6_native_bytes
        if (wr6_native_count, wr6_byte_count, wr6_byte_bytes,
            wr6_native_bytes, wr6_load_saved) != (4, 8, 24, 12, 12):
            raise AssertionError(
                "LT-2 explicit-offset WR6 load delta changed: "
                f"count {wr6_byte_count}->{wr6_native_count}, bytes "
                f"{wr6_byte_bytes}->{wr6_native_bytes} "
                f"(-{wr6_load_saved})"
            )

        wr6_store_native_count, wr6_store_native_bytes = (
            selected_explicit_wr6_store_bytes(
                native_move_listing["optimized"], True
            )
        )
        wr6_store_byte_count, wr6_store_byte_bytes = (
            selected_explicit_wr6_store_bytes(
                native_move_listing["no-peep"], False
            )
        )
        wr6_store_saved = wr6_store_byte_bytes - wr6_store_native_bytes
        if (wr6_store_native_count, wr6_store_byte_count,
            wr6_store_byte_bytes, wr6_store_native_bytes,
            wr6_store_saved) != (4, 8, 24, 12, 12):
            raise AssertionError(
                "LT-2 explicit-offset WR6 store delta changed: "
                f"count {wr6_store_byte_count}->{wr6_store_native_count}, "
                f"bytes {wr6_store_byte_bytes}->{wr6_store_native_bytes} "
                f"(-{wr6_store_saved})"
            )

        pointer_load_native_count, pointer_load_native_bytes = (
            selected_pointer_wr6_load_bytes(
                native_move_listing["optimized"], True
            )
        )
        pointer_load_byte_count, pointer_load_byte_bytes = (
            selected_pointer_wr6_load_bytes(
                native_move_listing["no-peep"], False
            )
        )
        pointer_load_saved = (
            pointer_load_byte_bytes - pointer_load_native_bytes
        )
        if (pointer_load_native_count, pointer_load_byte_count,
            pointer_load_byte_bytes, pointer_load_native_bytes,
            pointer_load_saved) != (2, 4, 12, 6, 6):
            raise AssertionError(
                "LT-2 nonzero-offset WR6 pointer-load delta changed: "
                f"count {pointer_load_byte_count}->"
                f"{pointer_load_native_count}, bytes "
                f"{pointer_load_byte_bytes}->{pointer_load_native_bytes} "
                f"(-{pointer_load_saved})"
            )

        pointer_store_native_count, pointer_store_native_bytes = (
            selected_pointer_wr6_store_bytes(
                native_move_listing["optimized"], True
            )
        )
        pointer_store_byte_count, pointer_store_byte_bytes = (
            selected_pointer_wr6_store_bytes(
                native_move_listing["no-peep"], False
            )
        )
        pointer_store_saved = (
            pointer_store_byte_bytes - pointer_store_native_bytes
        )
        if (pointer_store_native_count, pointer_store_byte_count,
            pointer_store_byte_bytes, pointer_store_native_bytes,
            pointer_store_saved) != (1, 2, 6, 3, 3):
            raise AssertionError(
                "LT-2 nonzero-offset WR6 pointer-store delta changed: "
                f"count {pointer_store_byte_count}->"
                f"{pointer_store_native_count}, bytes "
                f"{pointer_store_byte_bytes}->{pointer_store_native_bytes} "
                f"(-{pointer_store_saved})"
            )

        high_immediate_native_count, high_immediate_native_bytes = (
            selected_high_immediate_bytes(
                native_move_listing["optimized"], True
            )
        )
        high_immediate_byte_count, high_immediate_byte_bytes = (
            selected_high_immediate_bytes(
                native_move_listing["no-peep"], False
            )
        )
        high_immediate_saved = (
            high_immediate_byte_bytes - high_immediate_native_bytes
        )
        if (high_immediate_native_count, high_immediate_byte_count,
            high_immediate_byte_bytes, high_immediate_native_bytes,
            high_immediate_saved) != (3, 6, 18, 12, 6):
            raise AssertionError(
                "LT-2 high-register immediate move delta changed: "
                f"count {high_immediate_byte_count}->"
                f"{high_immediate_native_count}, bytes "
                f"{high_immediate_byte_bytes}->"
                f"{high_immediate_native_bytes} "
                f"(-{high_immediate_saved})"
            )

        low_immediate_native_count, low_immediate_native_bytes = (
            selected_low_immediate_bytes(
                native_move_listing["optimized"], True
            )
        )
        low_immediate_byte_count, low_immediate_byte_bytes = (
            selected_low_immediate_bytes(
                native_move_listing["no-peep"], False
            )
        )
        low_immediate_saved = (
            low_immediate_byte_bytes - low_immediate_native_bytes
        )
        if (low_immediate_native_count, low_immediate_byte_count,
            low_immediate_byte_bytes, low_immediate_native_bytes,
            low_immediate_saved) != (2, 4, 12, 8, 4):
            raise AssertionError(
                "LT-2 low-register immediate move delta changed: "
                f"count {low_immediate_byte_count}->"
                f"{low_immediate_native_count}, bytes "
                f"{low_immediate_byte_bytes}->"
                f"{low_immediate_native_bytes} "
                f"(-{low_immediate_saved})"
            )

        remaining_native_count, remaining_native_bytes = (
            selected_remaining_immediate_bytes(
                native_move_listing["optimized"], True
            )
        )
        remaining_byte_count, remaining_byte_bytes = (
            selected_remaining_immediate_bytes(
                native_move_listing["no-peep"], False
            )
        )
        remaining_saved = remaining_byte_bytes - remaining_native_bytes
        if (remaining_native_count, remaining_byte_count,
            remaining_byte_bytes, remaining_native_bytes,
            remaining_saved) != (2, 4, 12, 8, 4):
            raise AssertionError(
                "LT-2 remaining immediate move delta changed: "
                f"count {remaining_byte_count}->{remaining_native_count}, "
                f"bytes {remaining_byte_bytes}->{remaining_native_bytes} "
                f"(-{remaining_saved})"
            )

        optimized_size = code_area_size(
            native_move_relocation["optimized"]
        )
        baseline_size = code_area_size(
            native_move_relocation["no-peep"]
        )
        fixture_saved = baseline_size - optimized_size
        print(
            "PASS: LT-2 high-bank native MOV selection; isolated loads "
            f"{byte_bytes}->{native_bytes} bytes (-{isolated_saved}); "
            f"isolated stores {byte_store_bytes}->{native_store_bytes} "
            f"bytes (-{isolated_store_saved}); whole-fixture --no-peep context "
            f"{baseline_size}->{optimized_size} bytes (-{fixture_saved}); "
            f"explicit-offset low loads {low_byte_bytes}->{low_native_bytes} "
            f"bytes (-{low_load_saved}); stores "
            f"{low_store_byte_bytes}->{low_store_native_bytes} bytes "
            f"(-{low_store_saved}); WR6 explicit-offset loads "
            f"{wr6_byte_bytes}->{wr6_native_bytes} bytes "
            f"(-{wr6_load_saved}); stores "
            f"{wr6_store_byte_bytes}->{wr6_store_native_bytes} bytes "
            f"(-{wr6_store_saved}); nonzero-offset pointer loads "
            f"{pointer_load_byte_bytes}->{pointer_load_native_bytes} bytes "
            f"(-{pointer_load_saved}); stores "
            f"{pointer_store_byte_bytes}->{pointer_store_native_bytes} bytes "
            f"(-{pointer_store_saved}); high-register immediate moves "
            f"{high_immediate_byte_bytes}->{high_immediate_native_bytes} "
            f"bytes (-{high_immediate_saved}); low-register immediate "
            f"moves {low_immediate_byte_bytes}->{low_immediate_native_bytes} "
            f"bytes (-{low_immediate_saved}); remaining immediate moves "
            f"{remaining_byte_bytes}->{remaining_native_bytes} bytes "
            f"(-{remaining_saved}); reverse-order high-register store "
            f"{reverse_byte_bytes}->{reverse_native_bytes} bytes "
            f"(-{reverse_store_saved}); reverse-order WR14 store "
            f"{reverse_wr14_byte_bytes}->{reverse_wr14_native_bytes} bytes "
            f"(-{reverse_wr14_saved}); reverse-order WR12 store "
            f"{reverse_wr12_byte_bytes}->{reverse_wr12_native_bytes} bytes "
            f"(-{reverse_wr12_saved}); reverse-order WR8 store "
            f"{reverse_wr8_byte_bytes}->{reverse_wr8_native_bytes} bytes "
            f"(-{reverse_wr8_saved}); reverse-order WR8 load "
            f"{reverse_wr8_load_byte_bytes}->"
            f"{reverse_wr8_load_native_bytes} bytes "
            f"(-{reverse_wr8_load_saved})"
            f"; reverse-order DR12 load "
            f"{reverse_dr12_load_byte_bytes}->"
            f"{reverse_dr12_load_native_bytes} bytes "
            f"(-{reverse_dr12_load_saved})"
            f"; reverse-order WR14 load "
            f"{reverse_wr14_load_byte_bytes}->"
            f"{reverse_wr14_load_native_bytes} bytes "
            f"(-{reverse_wr14_load_saved})"
            f"; reverse-order WR12 load "
            f"{reverse_wr12_load_byte_bytes}->"
            f"{reverse_wr12_load_native_bytes} bytes "
            f"(-{reverse_wr12_load_saved})"
            f"; reverse-order WR4<-WR14 register copy "
            f"{reverse_wr4_register_copy_byte_bytes}->"
            f"{reverse_wr4_register_copy_native_bytes} bytes "
            f"(-{reverse_wr4_register_copy_saved}); reverse-order "
            f"WR6<-WR14 register copy "
            f"{reverse_wr6_register_copy_byte_bytes}->"
            f"{reverse_wr6_register_copy_native_bytes} bytes "
            f"(-{reverse_wr6_register_copy_saved}); reverse-order WR8<-WR14 "
            f"register copy {reverse_wr8_wr14_register_copy_byte_bytes}->"
            f"{reverse_wr8_wr14_register_copy_native_bytes} bytes "
            f"(-{reverse_wr8_wr14_register_copy_saved}); reverse-order "
            f"WR2<-WR14 register copy "
            f"{wr2_wr14_register_copy_byte_bytes}->"
            f"{wr2_wr14_register_copy_native_bytes} bytes "
            f"(-{wr2_wr14_register_copy_saved}); reverse-order "
            f"WR14<-WR8 register copy "
            f"{wr14_wr8_register_copy_byte_bytes}->"
            f"{wr14_wr8_register_copy_native_bytes} bytes "
            f"(-{wr14_wr8_register_copy_saved}); reverse-order "
            f"WR12<-WR4 register copy "
            f"{wr12_wr4_register_copy_byte_bytes}->"
            f"{wr12_wr4_register_copy_native_bytes} bytes "
            f"(-{wr12_wr4_register_copy_saved}); WR12<-WR2 register "
            f"copy {wr12_wr2_register_copy_byte_bytes}->"
            f"{wr12_wr2_register_copy_native_bytes} bytes "
            f"(-{wr12_wr2_register_copy_saved}); WR14<-WR4 register "
            f"copy {wr14_wr4_register_copy_byte_bytes}->"
            f"{wr14_wr4_register_copy_native_bytes} bytes "
            f"(-{wr14_wr4_register_copy_saved}); WR8<-WR4 register "
            f"copy {wr8_wr4_register_copy_byte_bytes}->"
            f"{wr8_wr4_register_copy_native_bytes} bytes "
            f"(-{wr8_wr4_register_copy_saved}); WR12<-WR6 register "
            f"copy {wr12_wr6_register_copy_byte_bytes}->"
            f"{wr12_wr6_register_copy_native_bytes} bytes "
            f"(-{wr12_wr6_register_copy_saved}); WR14<-WR6 register "
            f"copy {wr14_wr6_register_copy_byte_bytes}->"
            f"{wr14_wr6_register_copy_native_bytes} bytes "
            f"(-{wr14_wr6_register_copy_saved}); WR14<-WR2 register "
            f"copy "
            f"{wr14_wr2_register_copy_byte_bytes}->"
            f"{wr14_wr2_register_copy_native_bytes} bytes "
            f"(-{wr14_wr2_register_copy_saved}); WR8<-WR6 register "
            f"copy {wr8_wr6_register_copy_byte_bytes}->"
            f"{wr8_wr6_register_copy_native_bytes} bytes "
            f"(-{wr8_wr6_register_copy_saved}); "
            f"WR8<-WR2 register copy "
            f"{wr8_wr2_register_copy_byte_bytes}->"
            f"{wr8_wr2_register_copy_native_bytes} bytes "
            f"(-{wr8_wr2_register_copy_saved}); WR12<-WR8 register "
            f"copy {wr12_wr8_register_copy_byte_bytes}->"
            f"{wr12_wr8_register_copy_native_bytes} bytes "
            f"(-{wr12_wr8_register_copy_saved}); reverse-order "
            f"WR12<-WR14 register copy "
            f"{reverse_wr12_register_copy_byte_bytes}->"
            f"{reverse_wr12_register_copy_native_bytes} bytes "
            f"(-{reverse_wr12_register_copy_saved}); reverse-order "
            f"WR14<-WR12 register copy "
            f"{reverse_wr14_register_copy_byte_bytes}->"
            f"{reverse_wr14_register_copy_native_bytes} bytes "
            f"(-{reverse_wr14_register_copy_saved}); WR4<-WR12 register "
            f"copy {wr4_wr12_register_copy_byte_bytes}->"
            f"{wr4_wr12_register_copy_native_bytes} bytes "
            f"(-{wr4_wr12_register_copy_saved}); WR6<-WR12 register "
            f"copy {wr6_wr12_register_copy_byte_bytes}->"
            f"{wr6_wr12_register_copy_native_bytes} bytes "
            f"(-{wr6_wr12_register_copy_saved}); WR2<-WR12 register "
            f"copy {wr2_wr12_register_copy_byte_bytes}->"
            f"{wr2_wr12_register_copy_native_bytes} bytes "
            f"(-{wr2_wr12_register_copy_saved}); WR8<-WR12 register "
            f"copy {wr8_wr12_register_copy_byte_bytes}->"
            f"{wr8_wr12_register_copy_native_bytes} bytes "
            f"(-{wr8_wr12_register_copy_saved})"
        )

        if not HIGH_MCS251_REGISTER.search(assembly["mcs251"]):
            raise AssertionError(
                "MCS251 register pressure did not allocate R8-R15"
            )
        for name in ("mcs51", "mcs51-stack-auto"):
            if HIGH_MCS251_REGISTER.search(assembly[name]):
                raise AssertionError(
                    f"MCS251 byte registers leaked into {name}"
                )

        isr = function_body(
            assembly["mcs251"], "mcs251_register_pressure_isr"
        )
        for register in (8, 9, 12, 13, 14, 15):
            if not re.search(
                rf"^[ \t]*push[ \t]+r{register}[ \t]*$",
                isr,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"MCS251 calling ISR did not preserve R{register}"
                )
            if not re.search(
                rf"^[ \t]*pop[ \t]+r{register}[ \t]*$",
                isr,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"MCS251 calling ISR did not restore R{register}"
                )
        for register in ("b", "acc"):
            if not re.search(
                rf"^[ \t]*push[ \t]+{register}[ \t]*$",
                isr,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"MCS251 calling ISR did not preserve {register}"
                )
            if not re.search(
                rf"^[ \t]*pop[ \t]+{register}[ \t]*$",
                isr,
                re.IGNORECASE | re.MULTILINE,
            ):
                raise AssertionError(
                    f"MCS251 calling ISR did not restore {register}"
                )

        caller = function_body(
            assembly["mcs251"], "mcs251_byte_register_call_pressure"
        )
        if not HIGH_MCS251_REGISTER.search(caller):
            raise AssertionError(
                "MCS251 call pressure did not keep values in R8-R15"
            )
        if not re.search(
            r"^[ \t]*push[ \t]+r(?:8|9|1[0-5])[ \t]*$",
            caller,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 caller did not preserve a live fixed register"
            )
        if not re.search(
            r"^[ \t]*pop[ \t]+r(?:8|9|1[0-5])[ \t]*$",
            caller,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 caller did not restore a live fixed register"
            )

        dword_pressure = function_body(
            assembly["mcs251"], "mcs251_dword_register_pressure"
        )
        if not re.search(
            r"^[ \t]*(?:add|sub)[ \t]+(?:"
            r"dr12,[ \t]*dr(?:0|4|8|12|16|20|24|28)|"
            r"dr(?:0|4|8|12|16|20|24|28),[ \t]*dr12)[ \t]*$",
            dword_pressure,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 dword pressure did not use DR12 in native "
                f"arithmetic:\n{dword_pressure}"
            )

        word_pressure = function_body(
            assembly["mcs251"], "mcs251_word_register_pressure"
        )
        if not re.search(
            r"^[ \t]*(?:add|sub)[ \t]+(?:"
            r"wr(?:8|12|14),[ \t]*wr(?:0|2|4|6|8|12|14)|"
            r"wr(?:0|2|4|6|8|12|14),[ \t]*wr(?:8|12|14))[ \t]*$",
            word_pressure,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 word pressure did not use a fixed WR in native "
                f"tuple:\n{word_pressure}"
            )

        word_multiply = function_body(
            assembly["mcs251"], "mcs251_unsigned_word_multiply"
        )
        if not re.search(
            r"^[ \t]*mul[ \t]+wr(?:0|2|4|6|8|12|14),[ \t]*"
            r"wr(?:0|2|4|6|8|12|14)[ \t]*$",
            word_multiply,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 unsigned 16x16 multiply did not select MUL WR,WR:"
                f"\n{word_multiply}"
            )
        if re.search(r"\bmul[ \t]+dr", word_multiply, re.IGNORECASE):
            raise AssertionError(
                "MCS251 emitted the nonexistent MUL DR form:\n"
                f"{word_multiply}"
            )

        high_register_shift = function_body(
            assembly["mcs251"], "mcs251_high_register_shift"
        )
        if not re.search(
            r"^[ \t]*push[ \t]+acc[ \t]*$\n"
            r"^[ \t]*mov[ \t]+a,[ \t]*(r(?:8|9|1[2-5]))[ \t]*$\n"
            r"^[ \t]*pop[ \t]+\1[ \t]*$",
            high_register_shift,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "MCS251 high-register shift did not lower accumulator "
                f"exchange through the stack:\n{high_register_shift}"
            )

        for port, text in assembly.items():
            invalid = INVALID_BYTE_REGISTER.search(text)
            if invalid:
                raise AssertionError(
                    f"{port} emitted an invalid byte register: "
                    f"{invalid.group(0).strip()}"
                )
            invalid_alias = INVALID_HIGH_BANK_ALIAS.search(text)
            if invalid_alias:
                raise AssertionError(
                    f"{port} emitted an invalid bank alias: "
                    f"{invalid_alias.group(0)}"
                )

        for name in (
            "mcs251",
            "mcs251-stack-auto",
            "mcs251-xstack-size",
        ):
            invalid_cjne = INVALID_HIGH_CJNE.search(assembly[name])
            if invalid_cjne:
                raise AssertionError(
                    f"{name} emitted CJNE with an R8-R15 operand: "
                    f"{invalid_cjne.group(0).strip()}"
                )

            invalid_carry = INVALID_HIGH_CARRY_SOURCE.search(assembly[name])
            if invalid_carry:
                raise AssertionError(
                    f"{name} emitted a carry instruction with R8-R15: "
                    f"{invalid_carry.group(0).strip()}"
                )

            invalid_xch = INVALID_HIGH_XCH.search(assembly[name])
            if invalid_xch:
                raise AssertionError(
                    f"{name} emitted XCH with R8-R15: "
                    f"{invalid_xch.group(0).strip()}"
                )

            invalid_djnz = INVALID_HIGH_DJNZ.search(assembly[name])
            if invalid_djnz:
                raise AssertionError(
                    f"{name} emitted DJNZ with R8-R15: "
                    f"{invalid_djnz.group(0).strip()}"
                )

            invalid_acc = INVALID_HIGH_FIXED_ACC_OP.search(assembly[name])
            if invalid_acc:
                raise AssertionError(
                    f"{name} emitted an R0-R7 accumulator op with an "
                    f"R8-R15 operand: {invalid_acc.group(0).strip()}"
                )

            aliased = ALIASED_REGISTER_ALLOCATION.search(assembly[name])
            if aliased:
                raise AssertionError(
                    f"{name} allocated the R10/B or R11/ACC alias as an "
                    f"independent register: {aliased.group(0).strip()}"
                )

        print(
            "PASS: MCS251 allocates fixed byte registers without "
            "changing MCS51"
        )


if __name__ == "__main__":
    main()
