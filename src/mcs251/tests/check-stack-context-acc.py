#!/usr/bin/env python3
"""Preserve A across SPX word folds followed by an arbitrary MOV into A."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path


MODES = (
    ("small", ()),
    ("large", ("--model-large",)),
    ("stack-auto", ("--stack-auto",)),
    ("large-stack-auto", ("--model-large", "--stack-auto")),
)
CASES = (("load", 12), ("load", 8), ("store", 12), ("store", 8))
RELOADS = (
    ("acc", "acc", 0xa1),
    ("r11", "r11", 0xa1),
    ("direct", "0xe0", 0xa1),
    ("expression", "(0xd0 + 0x10)", 0xa1),
    ("symbol", "_acc_alias", 0xa1),
    ("register", "r15", 0x5a),
    ("immediate", "#0x5a", 0x5a),
)


def run(command, **kwargs):
    command = [str(arg) for arg in command]
    if (os.name == "nt" and command
            and Path(command[0]).stem.lower() == "ucsim_51"):
        image = Path(command[-1])
        if image.is_absolute():
            command[-1] = image.name
            kwargs.setdefault("cwd", str(image.parent))
    result = subprocess.run(
        command, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, errors="replace", timeout=60,
        **kwargs,
    )
    if result.returncode:
        raise AssertionError(f"command failed ({result.returncode}): {command}\n"
                             f"{result.stdout}")
    return result.stdout


def check_values(output, expected_a):
    memory = {}
    for match in re.finditer(
        r"^0x([0-9a-f]+)[ \t]+((?:[0-9a-f]{2}[ \t]+)+)",
        output, re.MULTILINE | re.IGNORECASE,
    ):
        memory.update((int(match[1], 16) + i, int(byte, 16))
                      for i, byte in enumerate(match[2].split()))
    if "unknown instruction code" in output or "Invalid instruction" in output:
        raise AssertionError(f"invalid opcode:\n{output}")
    if memory.get(0x60) != 0x55:
        raise AssertionError(f"missing completion marker:\n{output}")
    for i, (operation, reg) in enumerate(CASES):
        expected = (expected_a, 0xa1, 0xb2, 0xa1, 0xb2, 0x69, 0x69)
        actual = tuple(memory.get(0x61 + i * 7 + j) for j in range(7))
        if actual != expected:
            raise AssertionError(f"{operation} WR{reg}: A/registers/stack/guards "
                                 f"{actual}, expected {expected}")


def fold_sizes(listing, optimized):
    """Measure assembled address deltas, excluding setup and observations."""
    bodies = {}
    current = None
    for line in listing.splitlines():
        label = re.search(r"_probe(\d+):$", line)
        if label:
            current = int(label[1])
            bodies[current] = []
        instruction = re.match(
            r"^\s*([0-9a-fA-F]{6})\s+.*?\s+\d+\s+(mov\s+.*)$", line
        )
        if instruction and current is not None:
            bodies[current].append((int(instruction[1], 16),
                                   re.sub(r"\s+", "", instruction[2]).lower()))
    sizes = []
    for i, (operation, reg) in enumerate(CASES):
        instructions = bodies.get(i, [])
        ends = [address for address, text in instructions if text == "movdpl,a"]
        if len(ends) != 1:
            raise AssertionError(f"probe{i}: missing result capture")
        if optimized:
            start = (f"movwr{reg},@spx-0x0002" if operation == "load"
                     else f"mov@spx-0x0002,wr{reg}")
        else:
            start = "mova,@spx-0x0001" if operation == "load" else f"mova,r{reg+1}"
        starts = [address for address, text in instructions
                  if text == start and address < ends[0]]
        if len(starts) != 1:
            raise AssertionError(f"probe{i}: missing fold tripwire {start}")
        size = ends[0] - starts[0]
        # A restoration retains at least five bytes of savings, even when the
        # following reload reads A.  Other safe rules may remove a dead reload.
        if not (0 < size <= 9 if optimized else size == 14):
            raise AssertionError(f"probe{i}: unexpected fold size {size}")
        sizes.append(size)
    return sizes


def check(sdcc, s51, source, workspace, instruction_format):
    reports = []
    for mode, flags in MODES:
        for reload_name, operand, expected_a in RELOADS:
            for optimized in (False, True):
                label = f"{instruction_format}-{mode}-{reload_name}-" + (
                    "optimized" if optimized else "no-peep")
                ihx = workspace / f"{label}.ihx"
                extra = () if optimized else ("--no-peep",)
                define = (f'-DACC_SOURCE="{operand}"' if instruction_format == "tab"
                          else f"-DACC_SOURCE={operand}")
                compile_log = run([
                    sdcc, "-mmcs251", "--data-loc", "0x60", "--peep-asm",
                    define, *flags, *extra, "-o", ihx, source,
                ])
                (workspace / f"{label}.compile.log").write_text(compile_log)
                symbols = ihx.with_suffix(".map").read_text()
                for name, address in (("_status", 0x60), ("_results", 0x61),
                                      ("__start__stack", 0x7d)):
                    match = re.search(rf"^\s*(?:C:\s*)?([0-9a-fA-F]{{8}})\s+"
                                      rf"{name}\s", symbols, re.MULTILINE)
                    if not match or int(match[1], 16) != address:
                        raise AssertionError(f"{label}: invalid control/stack map: {name}")
                output = run(
                    [s51, "-t251", "-c", "-", "-m", "-S",
                     f"in={os.devnull},out=-", ihx],
                    input="set error unknown_code on\nset opt selfjump_stop 0\n"
                          "step 100000 vclk\ndump iram 0x60 0x7c\nquit\n",
                )
                (workspace / f"{label}.log").write_text(output)
                check_values(output, expected_a)
                sizes = fold_sizes(ihx.with_suffix(".lst").read_text(), optimized)
                reports.append({"image": ihx.name, "sha256": hashlib.sha256(
                    ihx.read_bytes()).hexdigest(), "runtime_cases": len(CASES),
                    "fold_bytes": sizes})
                print(f"PASS {label}: A/registers/stack/guards 4/4; bytes {sizes}")
    return reports


def check_formats(sdcc, s51, source, workspace):
    reports = check(sdcc, s51, source, workspace, "tab")
    # String assembly is normalized by the frontend.  Use block assembly to
    # deliver actual space separators to the dead-move scan and optimizer.
    def block_assembly(match):
        lines = match[1].replace('"mov\\ta," ACC_SOURCE "\\n"',
                                '"mov\\ta,ACC_SOURCE\\n"').splitlines()
        instructions = "".join(json.loads(line.strip()) for line in lines)
        return "  __asm\n" + instructions.replace("\t", " ") + "  __endasm;"

    spaced = workspace / "space-assembly.c"
    spaced.write_text(re.sub(r"  __asm__ \(\n(.*?)\n  \);", block_assembly,
                             source.read_text(), flags=re.DOTALL).replace(
                                 '#define ACC_SOURCE "acc"', '#define ACC_SOURCE acc'))
    space_reports = check(sdcc, s51, spaced, workspace, "space")
    for tab, space in zip(reports, space_reports):
        if tab["sha256"] != space["sha256"]:
            raise AssertionError(f"instruction spacing changed image: {tab} vs {space}")
    reports.extend(space_reports)
    (workspace / "summary.json").write_text(json.dumps(reports, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdcc", required=True, type=Path)
    parser.add_argument("--s51", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    inputs = (args.sdcc.resolve(), args.s51.resolve(), args.source.resolve())
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=False)
        check_formats(*inputs, args.output_dir.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix="mcs251-stack-context-") as directory:
            check_formats(*inputs, Path(directory))


if __name__ == "__main__":
    main()
