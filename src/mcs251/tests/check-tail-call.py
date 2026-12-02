#!/usr/bin/env python3
"""LT-2 conservative direct-tail-call codegen and semantic gate."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


STATUS_AT = 0x30
STEPS = 1000000
MODES = (
    ("model-small", ("--model-small",), True),
    ("model-large", ("--model-large",), True),
    ("stack-auto", ("--stack-auto",), False),
    ("model-large-stack-auto", ("--model-large", "--stack-auto"), False),
)


def run(command, cwd=None):
    completed = subprocess.run(
        [str(item) for item in command],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    if completed.returncode:
        raise AssertionError(
            f"command failed ({completed.returncode}): "
            f"{' '.join(str(item) for item in command)}\n{completed.stdout}"
        )
    return completed.stdout


def compile_image(sdcc, source, base, flags, peep_return):
    common = [
        sdcc,
        "-mmcs251",
        "--std=gnu17",
        "--data-loc",
        "0x38",
        *flags,
    ]
    if not peep_return:
        common.append("--no-peep-return")

    asm = base.with_suffix(".asm")
    rel = base.with_suffix(".rel")
    ihx = base.with_suffix(".ihx")
    run([*common, "-S", "-o", asm, source])
    run([*common, "-c", "-o", rel, source])
    run([*common, "-o", ihx, source])
    return asm.read_text(errors="replace"), rel, ihx


def compile_assembly(sdcc, source, output, flags):
    run([
        sdcc,
        "-mmcs251",
        "--std=gnu17",
        "--data-loc",
        "0x38",
        *flags,
        "-S",
        "-o",
        output,
        source,
    ])
    return output.read_text(errors="replace")


def function_body(assembly, name):
    match = re.search(
        rf"^_{re.escape(name)}:$\n(.*?)(?=^;-{{20,}}$|\Z)",
        assembly,
        re.MULTILINE | re.DOTALL,
    )
    if not match:
        raise AssertionError(f"assembly function is missing: {name}")
    return match.group(1)


def code_size(relocation):
    match = re.search(
        r"^A CSEG size ([0-9a-fA-F]+) flags ",
        relocation.read_text(errors="replace"),
        re.MULTILINE,
    )
    if not match:
        raise AssertionError(f"CSEG size is missing from {relocation}")
    return int(match.group(1), 16)


def require_call(body, opcode, target, label):
    if not re.search(
        rf"^[ \t]*{opcode}[ \t]+_{re.escape(target)}[ \t]*$",
        body,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError(f"{label}: missing {opcode} _{target}")


def require_direct_fallback(assembly, function, target, label,
                            return_opcode="eret"):
    body = function_body(assembly, function)
    require_call(body, "ecall", target, label)
    if re.search(
        rf"^[ \t]*ejmp[ \t]+_{re.escape(target)}[ \t]*$",
        body,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError(f"{label}: unsafe direct tail jump was emitted")
    if not re.search(
        rf"^[ \t]*{return_opcode}[ \t]*$",
        body,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError(
            f"{label}: fallback lost {return_opcode.upper()} epilogue"
        )
    return body


def check_guard_codegen(assembly):
    critical = require_direct_fallback(
        assembly, "critical_forward", "tail_target", "critical caller"
    )
    for opcode in ("push", "pop"):
        if not re.search(
            rf"^[ \t]*{opcode}[ \t]+psw[ \t]*$",
            critical,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                f"critical caller: missing {opcode.upper()} PSW epilogue guard"
            )

    bank = require_direct_fallback(
        assembly, "bank_forward", "bank_target", "bank-switch caller"
    )
    if len(re.findall(
        r"^[ \t]*mov[ \t]+psw,#[^\n]+$",
        bank,
        re.IGNORECASE | re.MULTILINE,
    )) < 2:
        raise AssertionError(
            "bank-switch caller: missing PSW switch/restore sequence"
        )

    stack_arg = require_direct_fallback(
        assembly, "stack_arg_forward", "stack_target", "stack-argument call"
    )
    if not re.search(r"^[ \t]*push[ \t]+", stack_arg,
                     re.IGNORECASE | re.MULTILINE) or not re.search(
        r"^[ \t]*dec[ \t]+_?spx", stack_arg,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError(
            "stack-argument call: missing argument push/SPX teardown"
        )

    indirect = function_body(assembly, "indirect_forward")
    if not re.search(r"^[ \t]*ecall[ \t]+@dr[0-9]+[ \t]*$", indirect,
                     re.IGNORECASE | re.MULTILINE):
        raise AssertionError("indirect call: missing ECALL @DRn")
    if re.search(r"^[ \t]*ejmp[ \t]+@dr[0-9]+[ \t]*$", indirect,
                 re.IGNORECASE | re.MULTILINE):
        raise AssertionError("indirect call: unsafe indirect EJMP was emitted")
    if not re.search(r"^[ \t]*eret[ \t]*$", indirect,
                     re.IGNORECASE | re.MULTILINE):
        raise AssertionError("indirect call: fallback lost ERET")

    require_direct_fallback(
        assembly, "bit_forward", "bit_target", "bit-return call"
    )
    require_direct_fallback(
        assembly, "aggregate_forward", "aggregate_target",
        "aggregate-return call",
    )
    require_direct_fallback(
        assembly, "longjmp_name_forward", "longjmp", "longjmp-name call"
    )
    isr = require_direct_fallback(
        assembly, "isr_forward", "void_target", "ISR caller", "reti"
    )
    if not re.search(r"^[ \t]*push[ \t]+psw[ \t]*$", isr,
                     re.IGNORECASE | re.MULTILINE):
        raise AssertionError("ISR caller: missing saved-register epilogue")


def check_codegen(label, assembly, expect_tail):
    forward = function_body(assembly, "tail_forward")
    framed = function_body(assembly, "framed_forward")
    literal = function_body(assembly, "literal_zero_call")

    if expect_tail:
        require_call(forward, "ejmp", "tail_target", label)
        if re.search(r"^[ \t]*ecall[ \t]+_tail_target[ \t]*$", forward,
                     re.IGNORECASE | re.MULTILINE):
            raise AssertionError(f"{label}: optimized wrapper retained ECALL")
        if re.search(r"^[ \t]*eret[ \t]*$", forward,
                     re.IGNORECASE | re.MULTILINE):
            raise AssertionError(f"{label}: optimized wrapper retained ERET")
    else:
        require_call(forward, "ecall", "tail_target", label)
        if re.search(r"^[ \t]*ejmp[ \t]+_tail_target[ \t]*$", forward,
                     re.IGNORECASE | re.MULTILINE):
            raise AssertionError(f"{label}: unsafe tail jump was emitted")
        if not re.search(r"^[ \t]*eret[ \t]*$", forward,
                         re.IGNORECASE | re.MULTILINE):
            raise AssertionError(f"{label}: fallback wrapper lost ERET")

    require_call(framed, "ecall", "tail_target", label)
    if re.search(r"^[ \t]*ejmp[ \t]+_tail_target[ \t]*$", framed,
                 re.IGNORECASE | re.MULTILINE):
        raise AssertionError(
            f"{label}: __reentrant frame wrapper was tail-jumped"
        )
    if not re.search(r"^[ \t]*(?:dec[ \t]+_?spx|mov[ \t]+_?spx,)", framed,
                     re.IGNORECASE | re.MULTILINE):
        raise AssertionError(
            f"{label}: __reentrant negative control has no SPX teardown"
        )
    if not re.search(r"^[ \t]*ecall[ \t]+0x0+[ \t]*$", literal,
                     re.IGNORECASE | re.MULTILINE):
        raise AssertionError(
            f"{label}: literal CALL operand was not kept on ECALL"
        )


def simulate(s51, workspace, ihx):
    console = (
        "set error unknown_code on\n"
        "set opt selfjump_stop 0\n"
        f"step {STEPS} vclk\n"
        f"dump iram {STATUS_AT:#04x} {STATUS_AT + 7:#04x}\n"
        "quit\n"
    )
    completed = subprocess.run(
        [str(s51), "-t251", "-c", "-", "-m", "-S",
         f"in={os.devnull},out=-", ihx.name],
        input=console,
        cwd=workspace,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        timeout=120,
    )
    if completed.returncode < 0:
        raise AssertionError(
            f"{ihx.name}: uCsim killed by signal {-completed.returncode}"
        )
    output = re.sub(
        r"\x1b\[[0-9;]*[a-zA-Z]|\x1b\[?[0-9]*[a-zA-Z]", "",
        completed.stdout,
    )
    if "unknown instruction code" in output or "Invalid instruction" in output:
        raise AssertionError(f"{ihx.name}: simulator hit an unknown opcode")
    match = re.search(
        rf"^[ \t]*0x{STATUS_AT:02x}[ \t]+"
        r"((?:[0-9a-fA-F]{2}[ \t]+)+)",
        output,
        re.MULTILINE,
    )
    if not match:
        raise AssertionError(
            f"{ihx.name}: control block missing; output tail: {output[-300:]}"
        )
    values = match.group(1).split()
    status = int(values[0], 16)
    fail_line = ((int(values[2], 16) << 8) | int(values[3], 16)
                 if len(values) >= 4 else None)
    if status != 0x55:
        raise AssertionError(
            f"{ihx.name}: semantic self-check status {status:#04x}, "
            f"failure line {fail_line}"
        )
    if completed.returncode not in (0, 4):
        raise AssertionError(
            f"{ihx.name}: PASS verdict with unexpected simulator exit "
            f"{completed.returncode}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdcc", required=True, type=Path)
    parser.add_argument("--s51", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--guard-source", required=True, type=Path)
    args = parser.parse_args()
    for path in (args.sdcc, args.s51, args.source, args.guard_source):
        if not path.exists():
            parser.error(f"required path does not exist: {path}")
    args.sdcc = args.sdcc.resolve()
    args.s51 = args.s51.resolve()
    args.source = args.source.resolve()
    args.guard_source = args.guard_source.resolve()

    with tempfile.TemporaryDirectory(prefix="sdcc-mcs251-tail-call-") as td:
        workspace = Path(td)
        for mode, flags, expect_tail in MODES:
            optimized_asm, optimized_rel, optimized_ihx = compile_image(
                args.sdcc, args.source, workspace / f"{mode}-optimized",
                flags, True,
            )
            check_codegen(f"{mode}/optimized", optimized_asm, expect_tail)
            simulate(args.s51, workspace, optimized_ihx)

            if expect_tail:
                baseline_asm, baseline_rel, baseline_ihx = compile_image(
                    args.sdcc, args.source, workspace / f"{mode}-baseline",
                    flags, False,
                )
                check_codegen(f"{mode}/baseline", baseline_asm, False)
                simulate(args.s51, workspace, baseline_ihx)
                optimized_size = code_size(optimized_rel)
                baseline_size = code_size(baseline_rel)
                if baseline_size - optimized_size != 2:
                    raise AssertionError(
                        f"{mode}: expected exactly 2 CSEG bytes saved, got "
                        f"{baseline_size}->{optimized_size}"
                    )
                print(
                    f"PASS tail-call [{mode}] semantic equivalence; "
                    f"CSEG {baseline_size}->{optimized_size} bytes (-2)"
                )
            else:
                print(
                    f"PASS tail-call [{mode}] conservative fallback; "
                    "__reentrant/stack-auto paths retain ECALL + epilogue"
                )

        all_callee_asm = compile_assembly(
            args.sdcc,
            args.source,
            workspace / "all-callee-saves.asm",
            ("--model-small", "--all-callee-saves"),
        )
        check_codegen("all-callee-saves", all_callee_asm, False)
        all_callee_forward = function_body(all_callee_asm, "tail_forward")
        if not re.search(r"^[ \t]*push[ \t]+ar7[ \t]*$",
                         all_callee_forward,
                         re.IGNORECASE | re.MULTILINE) or not re.search(
            r"^[ \t]*pop[ \t]+ar7[ \t]*$",
            all_callee_forward,
            re.IGNORECASE | re.MULTILINE,
        ):
            raise AssertionError(
                "all-callee-saves: missing caller save/restore tripwire"
            )
        print(
            "PASS tail-call [all-callee-saves] conservative fallback; "
            "ECALL + save/restore + ERET retained"
        )

        guard_asm = compile_assembly(
            args.sdcc,
            args.guard_source,
            workspace / "fail-closed-guards.asm",
            ("--model-small",),
        )
        check_guard_codegen(guard_asm)
        print(
            "PASS tail-call fail-closed guards: critical, bank switch, "
            "stack arguments, indirect call, bit/aggregate return, "
            "longjmp name and ISR"
        )

    print("PASS: LT-2 direct tail-call gate")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
