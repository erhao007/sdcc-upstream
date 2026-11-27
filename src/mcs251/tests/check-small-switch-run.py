#!/usr/bin/env python3
"""Run small switches in two logical regions and verify the final dispatch address."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

EXPECTED = [0x11, 0x22, 0x44, 0x88, 0xEE, 0xEE, 0xEE, 0xA5]
RESULTS_AT = 0x30
DR28_AT = 0x40        # program snapshots the selected vector address here
STEPS = 4000          # generous: layout holes march as NOPs first


def build(sdcc, source, out, extra_flags):
    command = [
        str(sdcc), "-mmcs251", "--std=gnu17",
        "--model-large", "--opt-code-speed",
        *extra_flags,
        "-o", str(out), str(source),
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
    table = int(dispatches[0], 16) + 2
    # classify(3) selects the last vector before the last default-arm call.
    return out.read_text(), table + 3 * 4


def inject_boot_ejmp(ihx_text, code_loc):
    """Prepend a 0x000000 boot record 'EJMP code_loc' (8A hi mid lo)."""
    if not 0 < code_loc <= 0xFFFFFF:
        raise AssertionError(f"bad code_loc {code_loc:#x}")
    data = bytes([0x8A, (code_loc >> 16) & 0xFF,
                  (code_loc >> 8) & 0xFF, code_loc & 0xFF])
    rec = bytes([len(data), 0, 0, 0]) + data
    chk = (-sum(rec)) & 0xFF
    ela = ":020000040000FA"          # base 0x0000
    boot = f":{len(data):02X}000000{data.hex().upper()}{chk:02X}"
    return ela + "\n" + boot + "\n" + ihx_text


def run_in_ucsim(s51, workspace, ihx_name):
    console = (
        "set error unknown_code on\n"
        "set opt selfjump_stop 0\n"
        f"step {STEPS}\n"
        f"dump iram {RESULTS_AT:#04x} {DR28_AT + 3:#04x}\n"
        "quit\n"
    )
    completed = subprocess.run(
        [str(s51), "-t251", "-c", "-", "-m", "-S",
         "in=/dev/null,out=-", ihx_name],
        input=console, cwd=workspace,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", timeout=120,
    )
    out = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]|\x1b\[?[0-9]*[a-zA-Z]",
                 "", completed.stdout)
    if "unknown instruction code" in out or "Invalid instruction" in out:
        raise AssertionError(f"{ihx_name}: simulator hit an unknown opcode")
    mem = {}
    for m in re.finditer(
            r"^0x([0-9a-f]{2,4})\s+((?:[0-9a-f]{2,4}[ \t]+)+)", out, re.M):
        base = int(m.group(1), 16)
        for i, by in enumerate(m.group(2).split()):
            mem[base + i] = int(by, 16)
    got = [mem.get(RESULTS_AT + i) for i in range(8)]
    dr28 = [mem.get(DR28_AT + i) for i in range(4)]
    return got, dr28


def check_image(label, got, dr28, vector):
    if got != EXPECTED:
        raise AssertionError(
            f"{label}: results "
            f"{' '.join('??' if b is None else f'{b:02x}' for b in got)} "
            f"!= expected {' '.join(f'{b:02x}' for b in EXPECTED)} "
            "(switch arm or default dispatched incorrectly)")
    expected_snapshot = list(vector.to_bytes(4, "big"))
    if dr28 != expected_snapshot:
        raise AssertionError(f"{label}: DR28 snapshot {dr28!r}, expected {expected_snapshot!r}")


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

        _, low_vector = build(args.sdcc, args.source, tdp / "low.ihx", ())
        high_loc = 0x010000
        high_ihx, high_vector = build(
            args.sdcc, args.source, tdp / "high.ihx",
            ("--code-loc", f"{high_loc:#x}"),
        )
        boot_ihx = inject_boot_ejmp(high_ihx, high_loc)
        (tdp / "high_boot.ihx").write_text(boot_ihx)

        got, dr28 = run_in_ucsim(args.s51, tdp, "low.ihx")
        check_image("logical region 0", got, dr28, low_vector)
        got, dr28 = run_in_ucsim(args.s51, tdp, "high_boot.ihx")
        check_image("logical region 1", got, dr28, high_vector)
    print("PASS: small-switch values and selected EJMP vectors agree in both logical regions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
