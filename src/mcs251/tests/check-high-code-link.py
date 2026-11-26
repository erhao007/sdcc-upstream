#!/usr/bin/env python3
"""Check that a split high-address build cannot silently execute legacy MOVC."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MODES = {
    "small": (),
    "large": ("--model-large",),
    "small-stack-auto": ("--stack-auto",),
    "large-stack-auto": ("--model-large", "--stack-auto"),
}
PHYSICAL_START = 0xFE0000
PHYSICAL_UPPER = 0xFF3000
LOGICAL_START = 0x001000
LOGICAL_UPPER = 0x003000
# Canonical MCS-251 Source Mode encoding for MOVC A,@A+DPTR.
LEGACY_CODE_READ = 0x93
LOCAL_CODE_READ = ".mcs251_read_code"


def run(command, folder, name, stdin=None):
    with (folder / "commands.jsonl").open("a") as log:
        log.write(json.dumps(list(map(str, command))) + "\n")
    result = subprocess.run(
        command, cwd=folder, input=stdin, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=120,
    )
    (folder / name).write_text(result.stdout)
    return result


def require_success(result, log):
    if result.returncode:
        raise ValueError(f"{log}: tool exited with status {result.returncode}\n{result.stdout}")


def symbol_address(image, symbol):
    mapping = image.with_suffix(".map").read_text()
    matches = re.findall(rf"^C:\s+([0-9a-f]{{8}})\s+{symbol}\b", mapping, re.I | re.M)
    if len(matches) != 1:
        raise ValueError(f"link map needs one address for {symbol}")
    return int(matches[0], 16)


def check_physical_reads(simulator, image, folder):
    upper = symbol_address(image, "_upper_read")
    done = symbol_address(image, "_high_code_link_done")
    if upper != PHYSICAL_UPPER or not PHYSICAL_START <= done < 0xFF0000:
        raise ValueError(f"wrong test placement: upper=0x{upper:06x}, done=0x{done:06x}")

    # Capture just the two calls and their stores. The history reports opcode
    # bytes at actual PCs; uCsim's MOVC memory semantics cannot make this pass.
    script = (
        "set error unknown_code on\nset opt selfjump_stop 0\n"
        f"break 0x{upper:06x}\nrun 0x{PHYSICAL_START:06x}\nclear 0x{upper:06x}\n"
        f"history clear\nrun 0x{upper:06x} 0x{done:06x}\n"
        "history info\nhistory list 10000\ndump xram 0xf800 0xf803\nquit\n"
    )
    (folder / "ucsim.cmd").write_text(script)
    run_result = run(
        [simulator, "-t251", "-c", "-", "-S", f"in={os.devnull},out=-", image.name],
        folder, "ucsim.log", script,
    )
    require_success(run_result, "ucsim.log")
    output = run_result.stdout
    expected_stops = [f"{address:06x}" for address in (upper, done)]
    stops = re.findall(r"^Stop at 0x([0-9a-f]{6}): \(104\) Breakpoint", output, re.M)
    history = re.search(r"^len: (\d+)\nused: (\d+)\ninsts: (\d+)\n", output, re.M)
    if stops != expected_stops or history is None:
        raise ValueError("uCsim did not reach both markers with a history")
    size, used, instructions = map(int, history.groups())
    history_output = output[history.end():]
    dump = re.search(r"^0xf800[ \t]{2,}((?:[0-9a-f]{2} +){3}[0-9a-f]{2})\b",
                     history_output, re.I | re.M)
    if dump is None:
        raise ValueError("FE/FF byte verdict dump is missing")
    trace = history_output[:dump.start()]
    records = re.findall(r"^0x([0-9a-f]{6})\s+([0-9a-f]{2})(?=\s)", trace, re.I | re.M)
    addresses = [int(address, 16) for address, _ in records]
    if not 0 < used < size or len(records) != used or instructions < used:
        raise ValueError("execution history is empty, truncated or malformed")
    if addresses[0] != upper or addresses[-1] != done or addresses.count(upper) != 2:
        raise ValueError("execution history does not cover both calls and the final marker")
    legacy = [address for address, opcode in records[:-1] if int(opcode, 16) == LEGACY_CODE_READ]
    if legacy:
        raise ValueError(f"executed legacy MOVC at {', '.join('0x' + address for address in legacy)}")
    if bytes.fromhex(dump[1]) != bytes((0x32, 0x6D, 0x32, 0x6D)):
        raise ValueError("FE/FF byte verdict differs")
    return {int(address, 16): int(opcode, 16) for address, opcode in records}


def check_logical_reads(simulator, image, folder):
    upper = symbol_address(image, "_upper_read")
    done = symbol_address(image, "_high_code_link_done")
    if upper != LOGICAL_UPPER or not LOGICAL_START <= done < LOGICAL_UPPER:
        raise ValueError(f"wrong logical placement: upper=0x{upper:06x}, done=0x{done:06x}")
    script = (
        "set error unknown_code on\nset opt selfjump_stop 0\n"
        f"run 0x{LOGICAL_START:06x} 0x{done:06x}\n"
        "dump xram 0xf800 0xf801\nquit\n"
    )
    (folder / "ucsim.cmd").write_text(script)
    simulated = run(
        [simulator, "-t251", "-c", "-", "-S", f"in={os.devnull},out=-", image.name],
        folder, "ucsim.log", script,
    )
    require_success(simulated, "ucsim.log")
    if not re.search(rf"^Stop at 0x{done:06x}: \(104\) Breakpoint", simulated.stdout, re.M):
        raise ValueError("uCsim did not reach the logical CODE/XDATA verdict")
    dump = re.search(r"^0xf800[ \t]{2,}([0-9a-f]{2}) +([0-9a-f]{2})\b", simulated.stdout, re.I | re.M)
    if dump is None:
        raise ValueError("logical CODE/XDATA verdict dump is missing")
    value = bytes.fromhex(" ".join(dump.groups()))
    if value != bytes((0x3C, 0xA5)):
        raise ValueError(f"logical CODE/XDATA alias returned {value.hex()}, expected 3ca5")
    return "typed CODE stays separate from XDATA at 0x011020"


def run_case(args, folder, model, flags, physical, compile_high):
    folder.mkdir()
    common = [args.sdcc, "-mstc32", *flags, "--opt-code-size", "--data-loc", "0x38",
              "-I", args.device_include, "--nostdlib"]
    compile_location = ["--code-loc", f"0x{PHYSICAL_START:06x}"] if compile_high else []
    driver = "high-code-link.c" if physical else "high-code-link-logical.c"
    objects = []
    for source, segment in (
        (driver, ()), ("high-code-read-upper.c", ("--codeseg", "HI_READ")),
    ):
        obj = folder / (Path(source).stem + ".rel")
        result = run(
            [*common, *compile_location, *segment, "-c", HERE / source, "-o", obj],
            folder, obj.with_suffix(".log").name,
        )
        require_success(result, obj.with_suffix(".log").name)
        objects.append(obj)
    image = folder / "firmware.ihx"
    library_dir = args.library_root / f"mcs251-{model}"
    libraries = [library_dir / name for name in ("mcs251.lib", "libsdcc.lib")]
    start, upper = (PHYSICAL_START, PHYSICAL_UPPER) if physical else (LOGICAL_START, LOGICAL_UPPER)
    link = run(
        [*common, "--code-loc", f"0x{start:06x}", f"-Wl-bHI_READ=0x{upper:06x}",
         *objects, *libraries, "-o", image],
        folder, "link.log",
    )
    require_success(link, "link.log")
    if not physical:
        return check_logical_reads(args.s51, image, folder)

    executed = check_physical_reads(args.s51, image, folder)
    target = re.escape(LOCAL_CODE_READ)
    for obj, call_count in zip(objects, (2, 1)):
        listing = [line for line in obj.with_suffix(".rst").read_text().splitlines()
                   if len(line) > 40 and line[32:39].strip().isdigit()]
        entries = [int(line[6:12], 16) for line in listing
                   if line[40:].strip() == LOCAL_CODE_READ + ":"]
        calls = [bytes.fromhex(line[13:32]) for line in listing
                 if re.fullmatch(rf"ecall\s+{target}", line[40:].strip())]
        if len(entries) != 1 or len(calls) != call_count:
            raise ValueError(f"{obj.name}: expected one private CODE helper and {call_count} calls")
        entry = entries[0]
        if any(call != bytes((0x9A,)) + entry.to_bytes(3, "big") for call in calls):
            raise ValueError(f"{obj.name}: listing helper entry does not match linked ECALL targets")
        first = next((bytes.fromhex(line[13:32])[0] for line in listing
                      if line[6:12].strip() and int(line[6:12], 16) == entry
                      and line[13:32].strip()), None)
        if first is None or executed.get(entry) != first:
            raise ValueError(f"{obj.name}: relocated helper listing disagrees with executed image")
        if re.search(rf"^S\s+{target}\s", obj.read_text(), re.M):
            raise ValueError(f"{obj.name}: CODE helper must not be exported")
    return "physical reads verified in uCsim; private calls and listing match the executed image"


def check(args, out):
    failed = False
    cases = (
        ("physical-both-phases", True, True),
        ("physical-split-link", True, False),
        ("logical-control", False, False),
        ("logical-reverse-link", False, True),
    )
    for name, flags in MODES.items():
        for stage, physical, compile_high in cases:
            label = f"{name}-{stage}"
            try:
                outcome = run_case(args, out / label, name, flags, physical, compile_high)
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                print(f"{label}: FAIL: {error}", file=sys.stderr)
                failed = True
            else:
                print(f"{label}: PASS: {outcome}", flush=True)
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, help="Installed toolchain prefix")
    parser.add_argument("--sdcc", type=Path)
    parser.add_argument("--s51", type=Path)
    parser.add_argument("--device-include", type=Path)
    parser.add_argument("--library-root", type=Path, help="Directory containing the four mcs251 model directories")
    parser.add_argument("--output", type=Path, help="New directory for retaining logs and fixtures")
    args = parser.parse_args()
    build_paths = ("sdcc", "s51", "device_include", "library_root")
    supplied = [getattr(args, name) for name in build_paths]
    if args.toolchain and not any(supplied):
        prefix = args.toolchain
        args.sdcc = prefix / "bin/sdcc"
        args.s51 = prefix / "bin/ucsim_51"
        args.device_include = prefix / "share/sdcc/include"
        args.library_root = prefix / "share/sdcc/lib"
    elif args.toolchain or not all(supplied):
        parser.error("provide --toolchain or all four build paths")
    for name in build_paths:
        setattr(args, name, getattr(args, name).resolve())

    if args.output is not None:
        out = args.output.resolve()
        out.mkdir(parents=True, exist_ok=False)
        return check(args, out)
    with tempfile.TemporaryDirectory(prefix="mcs251-high-code-link-") as workspace:
        return check(args, Path(workspace))


if __name__ == "__main__":
    raise SystemExit(main())
