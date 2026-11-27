#!/usr/bin/env python3
"""Run MCS-251 switches in logical and physical regions and verify vector addresses."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

EXPECTED = [0x11, 0x22, 0x44, 0x88, 0xEE, 0xEE, 0xEE, 0xA5]
RESULTS_AT = 0x30
DR28_AT = 0x40        # program snapshots the selected vector address here


def build(sdcc, source, out, location):
    command = [
        str(sdcc), "-mmcs251", "--std=gnu17",
        "--model-large", "--opt-code-speed",
        "--code-loc", f"{location:#08x}", "-o", str(out), str(source),
    ]
    completed = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace",
    )
    if completed.returncode:
        raise AssertionError(
            f"build failed ({completed.returncode}): "
            f"{' '.join(command)}\n{completed.stdout}"
        )
    listing = out.with_suffix(".rst").read_text()
    dispatches = re.findall(
        r"^[ \t]*([0-9a-f]{6})[ \t]+89 78[ \t]+[0-9]+[ \t]+ejmp[ \t]+@dr28[ \t]*$",
        listing, re.I | re.M,
    )
    if len(dispatches) != 1:
        raise AssertionError(f"{out.stem}: expected exactly one indirect EJMP dispatch")
    mapping = out.with_suffix(".map").read_text()
    markers = re.findall(r"^C:[ \t]+([0-9a-f]{8})[ \t]+_switch_done\b", mapping, re.I | re.M)
    if len(markers) != 1:
        raise AssertionError(f"{out.stem}: expected one completion marker")
    return int(dispatches[0], 16) + 2, int(markers[0], 16)


def run_in_ucsim(s51, workspace, ihx_name, location, done):
    console = (
        "set error unknown_code on\n"
        "set opt selfjump_stop 0\n"
        f"run {location:#08x} {done:#08x}\n"
        f"dump iram {RESULTS_AT:#04x} {DR28_AT + 3:#04x}\n"
        "quit\n"
    )
    completed = subprocess.run(
        [str(s51), "-t251", "-c", "-", "-S",
         "in=/dev/null,out=-", ihx_name],
        input=console, cwd=workspace,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", timeout=120,
    )
    out = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]|\x1b\[?[0-9]*[a-zA-Z]",
                 "", completed.stdout)
    if completed.returncode or not re.search(
        rf"^Stop at 0x{done:06x}: \(104\) Breakpoint", out, re.M
    ):
        raise AssertionError(f"{ihx_name}: simulator missed the completion marker\n{out}")
    mem = {}
    for m in re.finditer(
            r"^0x([0-9a-f]{2,4})\s+((?:[0-9a-f]{2,4}[ \t]+)+)", out, re.M):
        base = int(m.group(1), 16)
        for i, by in enumerate(m.group(2).split()):
            mem[base + i] = int(by, 16)
    got = [mem.get(RESULTS_AT + i) for i in range(8)]
    dr28 = [mem.get(DR28_AT + i) for i in range(4)]
    return got, dr28


def check_image(label, got, dr28, expected, vector):
    if got != expected:
        raise AssertionError(
            f"{label}: results "
            f"{' '.join('??' if b is None else f'{b:02x}' for b in got)} "
            f"!= expected {' '.join(f'{b:02x}' for b in expected)} "
            "(switch arm or default dispatched incorrectly)")
    expected_snapshot = list(vector.to_bytes(4, "big"))
    if dr28 != expected_snapshot:
        raise AssertionError(f"{label}: DR28 snapshot {dr28!r}, expected {expected_snapshot!r}")


def wide_switch_fixture(workspace):
    path = workspace / "wide-switch.c"
    values = [(index * 197 + 31) & 0xff for index in range(256)]
    selectors = (0, 1, 63, 64, 127, 128, 254, 255)
    cases = "".join(f"case {index}: return {byte};\n" for index, byte in enumerate(values))
    reads = "".join(f"results[{index}] = classify({selector});\n"
                    for index, selector in enumerate(selectors))
    path.write_text(
        "volatile __data __at (0x30) unsigned char results[8];\n"
        "static unsigned char classify(unsigned char s) { switch (s) {\n"
        + cases + "} return 0; }\n"
        "void switch_done(void) { for (;;) results[0] = results[0]; }\n"
        "void main(void) {\n" + reads
        + "__asm\nmov 0x40,dr28\n__endasm;\nswitch_done(); }\n"
    )
    return path, [values[selector] for selector in selectors]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sdcc", required=True, type=Path)
    ap.add_argument("--s51", required=True, type=Path)
    ap.add_argument("--source", required=True, type=Path)
    args = ap.parse_args()
    for tool in (args.sdcc, args.s51):
        tool = tool.resolve()
        if not tool.exists():
            raise AssertionError(f"missing tool: {tool}")
    args.sdcc = args.sdcc.resolve()
    args.s51 = args.s51.resolve()

    with tempfile.TemporaryDirectory(prefix="swrun-") as td:
        tdp = Path(td)

        for location in (0, 0x010000, 0xFE0000, 0xFF0000):
            image = tdp / f"small-{location:06x}.ihx"
            table, done = build(args.sdcc, args.source, image, location)
            got, dr28 = run_in_ucsim(args.s51, tdp, image.name, location, done)
            # classify(3) selects the last vector before the default-arm calls.
            check_image(image.stem, got, dr28, EXPECTED, table + 3 * 4)

        source, expected = wide_switch_fixture(tdp)
        location = 0xFE0000
        image = tdp / "wide-physical.ihx"
        table, done = build(args.sdcc, source, image, location)
        got, dr28 = run_in_ucsim(args.s51, tdp, image.name, location, done)
        check_image(image.stem, got, dr28, expected, table + 255 * 4)

    print("PASS: switch values and selected EJMP vectors agree in four regions and at selector 255")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
