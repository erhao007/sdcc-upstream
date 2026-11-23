#!/usr/bin/env python3
"""Run LT-2 native/mixed workloads and report application CSEG sizes, not speed."""

import argparse
import binascii
import hashlib
import itertools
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
PROFILES = (
    ("default", ()),
    ("size", ("--opt-code-size",)),
    ("speed", ("--opt-code-speed",)),
)
NATIVE_FIXTURES = (
    "NATIVE_MOVE", "VOLATILE_LOAD", "POINTER_MOVE", "REVERSE_STORE", "REVERSE_LOAD",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, log, **kwargs):
    result = subprocess.run(
        [str(arg) for arg in command], stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, errors="replace", timeout=180,
        **kwargs,
    )
    log.write_text(result.stdout)
    if result.returncode:
        raise AssertionError(f"command failed ({result.returncode}): {command}\n"
                             f"{result.stdout[-2000:]}")
    return result.stdout


def symbol(map_text, name):
    match = re.search(rf"^\s*(?:C:\s*)?([0-9a-fA-F]{{8}})\s+{name}\s",
                      map_text, re.MULTILINE)
    if not match:
        raise AssertionError(f"missing linked symbol {name}")
    return int(match[1], 16)


def mixed_expected():
    # Independent host oracles: library CRC, sort, and overlap-safe slicing.
    packet = bytes.fromhex(
        "51 a3 07 92 fe 13 68 40 b2 21 7f 00 df 35 81 66 "
        "c4 19 a0 55 e7 02 73 9c 10 fa 47 8e 24 6d b8 3a")
    x = 0x12345678
    for _ in range(32):
        x = ((x ^ (x >> 7)) * 1664525 + 1013904223) & 0xffffffff
    scan = 0
    for i, byte in enumerate(packet):
        if byte > 0x80:
            scan = (scan + byte * (i + 1)) & 0xffffffff
        elif byte & 1:
            scan ^= byte << ((i & 3) * 8)
        else:
            scan = (scan + byte) & 0xffffffff
    words = sorted(int.from_bytes(packet[i:i + 2], "big") for i in range(0, 32, 2))
    copied = bytearray(packet)
    copied[3:23] = packet[:20]
    copied[1:3] = b"\xa5\xa5"
    values = (x, binascii.crc_hqx(packet, 0xffff), scan,
              sum((i + 1) * word for i, word in enumerate(words)),
              sum((i + 1) * byte for i, byte in enumerate(copied)))
    return {
        0x40: 0x55,
        **{0x41 + i: byte for i, byte in enumerate(
            b"".join(value.to_bytes(4, "big") for value in values))},
        **{0x10120 + i: byte for i, byte in enumerate(copied)},
    }


def check_runtime(output, expected):
    if re.search(r"unknown instruction code|Invalid instruction", output, re.I):
        raise AssertionError(f"invalid opcode:\n{output}")
    memory = {}
    for match in re.finditer(r"^0x([0-9a-f]+)\s+((?:[0-9a-f]{2}[ \t]+)+)",
                             output, re.MULTILINE | re.IGNORECASE):
        memory.update((int(match[1], 16) + i, int(byte, 16))
                      for i, byte in enumerate(match[2].split()))
    wrong = [(hex(address), memory.get(address), byte)
             for address, byte in expected.items() if memory.get(address) != byte]
    if wrong:
        raise AssertionError(f"runtime mismatch (address, actual, expected): {wrong}")


def check(sdcc, s51, native_source, mixed_source, workspace):
    inputs = {str(path): sha256(path) for path in
              (sdcc, s51, Path(__file__).resolve(), native_source, mixed_source)}
    report = {"inputs": inputs, "images": [], "pairs": [], "linked_libraries": {},
              "size_scope": "application .rel CSEG only; excludes linked runtime",
              "speed_verified": False}
    for (mode, flags), (profile, options), fixture in itertools.product(
        MODES, PROFILES, (*NATIVE_FIXTURES, "MIXED")
    ):
        pair = []
        mixed = fixture == "MIXED"
        expected = mixed_expected() if mixed else {0x10100: 0x55}
        source = mixed_source if mixed else native_source
        for optimized in (False, True):
            label = f"{mode}-{profile}-{fixture.lower()}-" + (
                "optimized" if optimized else "no-peep")
            ihx = workspace / f"{label}.ihx"
            command = [sdcc, "-mmcs251", "--std=gnu17", "--data-loc",
                       "0x40" if mixed else "0x38", *flags, *options,
                       *([] if mixed else [f"-DLT2_{fixture}_RUNTIME"]),
                       *([] if optimized else ["--no-peep"]), "-o", ihx, source]
            run(command, ihx.with_suffix(".compile.log"))
            map_text = ihx.with_suffix(".map").read_text()
            if mixed:
                for name, address in (("_status", 0x40), ("_results", 0x41),
                                      ("_copied", 0x10120)):
                    assert symbol(map_text, name) == address, (label, name)
                # Runtime helper parameters occupy OSEG between results and stack.
                stack = symbol(map_text, "__start__stack")
                assert stack == symbol(map_text, "s_SSEG"), label
                assert stack >= max(0x55, symbol(map_text, "s_OSEG") +
                                    symbol(map_text, "l_OSEG")), label
            else:
                assert symbol(map_text, "_lt2_native_move_status") == 0x10100, label
            dumps = ("dump iram 0x40 0x54\ndump xdata 0x10120 0x1013f\n"
                     if mixed else "dump xdata 0x10100 0x10107\n")
            output = run(
                [s51, "-t251", "-c", "-", "-m", "-S",
                 f"in={os.devnull},out=-", ihx], ihx.with_suffix(".log"),
                input="set error unknown_code on\nset opt selfjump_stop 0\n"
                      "step 1000000 vclk\n" + dumps + "quit\n",
            )
            check_runtime(output, expected)
            area = re.search(r"^A CSEG size ([0-9a-fA-F]+) flags ",
                             ihx.with_suffix(".rel").read_text(), re.MULTILINE)
            assert area, label
            libraries = sorted({str(Path(path).resolve()) for path in re.findall(
                r"^([^\s].*\.lib)$", map_text, re.MULTILINE)})
            assert libraries, f"{label}: missing actual linked library provenance"
            for path in libraries:
                digest = sha256(Path(path))
                previous = report["linked_libraries"].setdefault(path, digest)
                assert digest == previous, f"library changed during benchmark: {path}"
            row = {"image": ihx.name, "mode": mode, "profile": profile,
                   "fixture": fixture, "optimized": optimized,
                   "cseg_bytes": int(area[1], 16), "sha256": sha256(ihx),
                   "compile_command": [str(arg) for arg in command],
                   "simulator_rc": 0, "kernel_cases": 5 if mixed else 1,
                   "linked_libraries": libraries}
            pair.append(row)
            report["images"].append(row)
            print(f"PASS {label}: CSEG {row['cseg_bytes']} bytes", flush=True)
        saved = pair[0]["cseg_bytes"] - pair[1]["cseg_bytes"]
        # Fixed workloads are a regression tripwire; a growth needs investigation.
        assert saved > 0, f"{mode}/{profile}/{fixture}: no CSEG reduction ({saved})"
        report["pairs"].append({"mode": mode, "profile": profile, "fixture": fixture,
                                "no_peep": pair[0]["cseg_bytes"],
                                "optimized": pair[1]["cseg_bytes"], "saved": saved})
        (workspace / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    assert all(sha256(Path(path)) == digest for path, digest in inputs.items())
    print(f"PASS: LT-2 benchmarks: {len(report['images'])} images, "
          f"{len(report['pairs'])} size pairs; speed unverified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdcc", required=True, type=Path)
    parser.add_argument("--s51", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    tests = Path(__file__).resolve().parent
    inputs = (args.sdcc.resolve(), args.s51.resolve(),
              tests / "lt2-native-move.c", tests / "lt2-mixed-workloads.c")
    if args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=False)
        check(*inputs, args.output_dir.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix="mcs251-lt2-benchmarks-") as directory:
            check(*inputs, Path(directory))


if __name__ == "__main__":
    main()
