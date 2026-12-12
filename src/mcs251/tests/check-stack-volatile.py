#!/usr/bin/env python3
"""Preserve volatile SPX access width/order and native non-volatile folds."""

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
FUNCTIONS = ("word_store", "wide_load", "wide_store", "wide_reload", "mixed_store",
             "pressure_load", "increment_load", "pressure_store")
EXPECTED = (0x4365, 0xd0e0f0c0, 0xf1a19080, 0x1234567f, 0xf1a19080,
            0xc2024240, 0xa2e02468, 1)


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
        stderr=subprocess.STDOUT, text=True, errors="replace", timeout=90,
        **kwargs,
    )
    if result.returncode:
        raise AssertionError(f"command failed ({result.returncode}): {command}\n"
                             f"{result.stdout}")
    return result.stdout


def stack_accesses(assembly, function):
    match = re.search(rf"^_{function}:\n(.*?)(?=^_[\w]+:|\Z)",
                      assembly, re.MULTILINE | re.DOTALL)
    if not match:
        raise AssertionError(f"missing function {function}")
    # MOV operands, width and order must all survive, including offset zero.
    accesses = [re.sub(r"\s+", "", line).lower()
                for line in match[1].splitlines()
                if re.match(r"\s*mov\s+[^;]*@spx", line, re.IGNORECASE)]
    # mixed_store also reads non-volatile parameters; only its destination
    # locals are uniformly qualified, so compare its stores separately.
    if function in ("mixed_store", "pressure_store"):
        return [line for line in accesses if line.startswith("mov@spx")]
    if function == "increment_load":
        return [line for line in accesses if not line.startswith("mov@spx")]
    return accesses


def check_runtime(output):
    memory = {}
    for match in re.finditer(
        r"^0x([0-9a-f]+)[ \t]+((?:[0-9a-f]{2}[ \t]+)+)",
        output, re.MULTILINE | re.IGNORECASE,
    ):
        memory.update((int(match[1], 16) + i, int(byte, 16))
                      for i, byte in enumerate(match[2].split()))
    actual = [memory.get(address) for address in range(0x40, 0x41 + 4 * len(EXPECTED))]
    expected = [0x55, *(byte for value in EXPECTED
                       for byte in value.to_bytes(4, "big"))]
    if actual != expected:
        raise AssertionError(f"runtime bytes {actual}, expected {expected}")
    if "unknown instruction code" in output or "Invalid instruction" in output:
        raise AssertionError(f"invalid opcode:\n{output}")


def check(sdcc, s51, source, workspace):
    reports = []
    for mode, flags in MODES:
        for volatile in (True, False):
            baseline = None
            for optimized in (False, True):
                label = f"{mode}-{'volatile' if volatile else 'plain'}-" + (
                    "optimized" if optimized else "no-peep")
                ihx = workspace / f"{label}.ihx"
                extra = (["-DLT2_STACK_VOLATILE"] if volatile else []) + (
                    [] if optimized else ["--no-peep"])
                run([sdcc, "-mmcs251", "--std=gnu17", "--data-loc", "0x40",
                     *flags, *extra, "-o", ihx, source])
                symbols = ihx.with_suffix(".map").read_text()
                for name, address in (("_status", 0x40), ("_results", 0x41),
                                      ("__start__stack", 0x61)):
                    match = re.search(rf"^\s*(?:C:\s*)?([0-9a-fA-F]{{8}})\s+"
                                      rf"{name}\s", symbols, re.MULTILINE)
                    if not match or int(match[1], 16) != address:
                        raise AssertionError(f"{label}: invalid control/stack map: {name}")
                output = run(
                    [s51, "-t251", "-c", "-", "-m", "-S",
                     f"in={os.devnull},out=-", ihx],
                    input="set error unknown_code on\nset opt selfjump_stop 0\n"
                          "step 200000 vclk\ndump iram 0x40 0x60\nquit\n",
                )
                (workspace / f"{label}.log").write_text(output)
                check_runtime(output)
                assembly = ihx.with_suffix(".asm").read_text()
                accesses = {f: stack_accesses(assembly, f) for f in FUNCTIONS}
                low_bank_spx = [
                    line for lines in accesses.values() for line in lines
                    if re.search(r"\b(?:r0|r1|wr0)\b", line, re.IGNORECASE)
                ]
                if volatile and low_bank_spx:
                    raise AssertionError(
                        f"{label}: volatile SPX access used the reserved "
                        f"R0/R1/WR0 bank: {low_bank_spx}"
                    )
                if volatile and not all(accesses.values()):
                    raise AssertionError(f"missing SPX access tripwire: {accesses}")
                native = sum(bool(re.search(r"mov(?:wr|dr)\d+,|,(?:wr|dr)\d+$", line))
                             for lines in accesses.values() for line in lines)
                if not optimized:
                    baseline = accesses
                if volatile and (native or accesses != baseline):
                    raise AssertionError(f"{label}: volatile SPX width/order changed\n"
                                         f"actual={accesses}\nbaseline={baseline}")
                if not volatile and optimized and not native:
                    raise AssertionError(f"{label}: non-volatile folds disappeared")
                reports.append({"image": ihx.name, "sha256": hashlib.sha256(
                    ihx.read_bytes()).hexdigest(), "accesses": accesses,
                    "low_bank_spx": low_bank_spx,
                    "native_folds": native, "runtime_cases": len(EXPECTED)})
                print(f"PASS {label}: runtime {len(EXPECTED)}/{len(EXPECTED)}; "
                      f"native folds {native}")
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
        check(*inputs, args.output_dir.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix="mcs251-stack-volatile-") as directory:
            check(*inputs, Path(directory))


if __name__ == "__main__":
    main()
