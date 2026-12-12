#!/usr/bin/env python3
"""LT-2: preserve live A and exact stack bytes across word-store folds."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from itertools import product


CASES = ((0, False), (2, False), (4, False), (6, False), (2, True), (4, True))
MODES = (
    ("small", ()),
    ("large", ("--model-large",)),
    ("stack-auto", ("--stack-auto",)),
    ("large-stack-auto", ("--model-large", "--stack-auto")),
)
RELOADS = (
    ("original", None, None), ("acc", "acc", None),
    ("r11", "r11", None), ("direct", "0xe0", None),
    ("expression", "(0xd0 + 0x10)", None), ("symbol", "_acc_alias", None),
    ("register", "r15", 0x5a), ("immediate", "#0x5a", 0x5a),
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
        raise AssertionError(
            f"command failed ({result.returncode}): {command}\n{result.stdout}"
        )
    return result.stdout


def check_values(output, expected_a, restart):
    memory = {}
    for match in re.finditer(
        r"^0x([0-9a-f]+)[ \t]+((?:[0-9a-f]{2}[ \t]+)+)",
        output, re.MULTILINE | re.IGNORECASE,
    ):
        address = int(match[1], 16)
        memory.update((address + i, int(byte, 16))
                      for i, byte in enumerate(match[2].split()))
    if memory.get(0x40) != 0x55:
        raise AssertionError(f"missing completion marker:\n{output}")
    for i, (reg, zero) in enumerate(CASES):
        expected = (0xa0 + reg, 0xb0 + reg, 0x69, 0x69)
        actual = tuple(memory.get(0x47 + i * 4 + j) for j in range(4))
        value = expected[0] if expected_a is None else expected_a
        if actual != expected or memory.get(0x41 + i) != value:
            raise AssertionError(
                f"WR{reg} zero_offset={zero}: A={memory.get(0x41 + i)!r}, "
                f"stack={actual}, expected A={value}, stack={expected}"
            )
    if tuple(memory.get(p) for p in (0x5f, 0x60)) != ((0x69, 0x69) if restart else (0, 0)):
        raise AssertionError("restart context did not preserve its observable writes")


def fold_sizes(listing, optimized, reload, restart):
    """Measure only the replaced sequence, using assembled address deltas."""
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
            normalized = re.sub(r"\s+", "", instruction[2]).lower()
            bodies[current].append((int(instruction[1], 16), normalized))
    sizes = []
    for i, (reg, zero) in enumerate(CASES):
        start = (f"mov@spx-0x{1 if zero else 3:04x},wr{reg}"
                 if optimized else f"mova,r{reg + 1}")
        instructions = bodies.get(i, [])
        starts = [address for address, text in instructions if text == start]
        ends = [address for address, text in instructions if text == "movdpl,a"]
        if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
            raise AssertionError(f"probe{i} lost its fold tripwire: {instructions}")
        size = ends[0] - starts[0]
        baseline = (11 if zero else 12) + (2 if reload else 0)
        if not (0 < size <= 7 + (2 if reload else 0) if optimized else size == baseline):
            raise AssertionError(f"probe{i}: fold size {size}, baseline {baseline}")
        if restart and optimized and not any(text == "movwr12,@spx-0x0003"
                                             for _, text in instructions):
            raise AssertionError(f"probe{i}: missing native restart tripwire")
        sizes.append(size)
    return sizes


def check(sdcc, s51, source, workspace, instruction_format):
    reports = []
    for (mode, flags), (reload_name, operand, expected_a), restart, optimized in product(
        MODES, RELOADS, (False, True), (False, True),
    ):
        label = f"{instruction_format}-{mode}-{reload_name}-{'restart' if restart else 'single'}-" + (
            "optimized" if optimized else "no-peep")
        ihx = workspace / f"{label}.ihx"
        extra = [] if optimized else ["--no-peep"]
        if operand:
            extra.append(f'-DLT2_RELOAD="{operand}"' if instruction_format == "tab"
                         else f"-DLT2_RELOAD={operand}")
        if restart:
            extra.append("-DLT2_RESTART")
        run([sdcc, "-mmcs251", "--data-loc", "0x40", "--peep-asm",
             *flags, *extra, "-o", ihx, source])
        symbols = ihx.with_suffix(".map").read_text()
        for name, address in (("_status", 0x40), ("_values", 0x41),
                              ("_stack_bytes", 0x47), ("_restart_bytes", 0x5f),
                              ("__start__stack", 0x61)):
            match = re.search(rf"^\s*(?:C:\s*)?([0-9a-fA-F]{{8}})\s+{name}\s",
                              symbols, re.MULTILINE)
            if not match or int(match[1], 16) != address:
                raise AssertionError(f"{label}: invalid control/stack map: {name}")
        console = (
            "set error unknown_code on\nset opt selfjump_stop 0\n"
            "step 100000 vclk\ndump iram 0x40 0x60\nquit\n"
        )
        output = run([s51, "-t251", "-c", "-", "-m", "-S",
                      f"in={os.devnull},out=-", ihx], input=console)
        (workspace / f"{label}.log").write_text(output)
        if "unknown instruction code" in output or "Invalid instruction" in output:
            raise AssertionError(f"{label}: invalid opcode:\n{output}")
        check_values(output, expected_a, restart)
        sizes = fold_sizes(ihx.with_suffix(".lst").read_text(), optimized, operand, restart)
        reports.append({"image": ihx.name, "sha256": hashlib.sha256(
            ihx.read_bytes()).hexdigest(), "runtime_cases": 6, "fold_bytes": sizes})
        print(f"PASS {label}: A/stack/guards 6/6; fold bytes {sizes}")
    return reports


def check_formats(sdcc, s51, source, workspace):
    reports = check(sdcc, s51, source, workspace, "space")
    # Block assembly retains spaces; string assembly follows codegen's tabs.
    def strings(match):
        lines = []
        for line in re.sub(r"/\*.*?\*/", "", match[1], flags=re.DOTALL).splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                lines.append(line)
            elif line == "mov a,LT2_RELOAD":
                lines.append('    "mov\\ta," LT2_RELOAD "\\n"')
            else:
                lines.append("    " + json.dumps(re.sub(r"\s+", "\t", line, count=1) + "\n"))
        return "  __asm__ (\n" + "\n".join(lines) + "\n  );"
    tabbed = workspace / "tab-assembly.c"
    tabbed.write_text(re.sub(r"  __asm\n(.*?)  __endasm;", strings,
                            source.read_text(), flags=re.DOTALL))
    tab_reports = check(sdcc, s51, tabbed, workspace, "tab")
    for space, tab in zip(reports, tab_reports):
        if space["sha256"] != tab["sha256"]:
            raise AssertionError(f"instruction formatting changed image: {space} vs {tab}")
    reports.extend(tab_reports)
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
        with tempfile.TemporaryDirectory(prefix="mcs251-stack-acc-") as directory:
            check_formats(*inputs, Path(directory))


if __name__ == "__main__":
    main()
