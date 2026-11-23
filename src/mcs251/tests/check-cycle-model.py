#!/usr/bin/env python3
"""Validate the normative LT-2 cycle contract and generated simulator table."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

EXPECTED_PROFILE = "stc32g12k128-source-wait0-v1"
EXPECTED_COUNTS = {
    "fixed": 232,
    "parameterized": 12,
    "conditional": 24,
    "structural_prefix": 1,
}
AUDIT_KINDS = {
    "fixed": "fixed_source_clock",
    "parameterized": "parameterized_source_clock",
    "conditional": "conditional_source_clock",
    "structural_prefix": "structural_prefix",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def die(message: str) -> None:
    raise SystemExit(f"cycle-model check: FAIL: {message}")


def yaml_scalar(raw: str):
    raw = raw.strip()
    if not raw:
        return None
    if raw[:1] in ("'", '"'):
        return ast.literal_eval(raw)
    if raw in ("true", "false"):
        return raw == "true"
    if raw in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw


def load_contract(path: Path, list_key: str) -> dict:
    """Parse the committed, deliberately simple contract YAML subset.

    Keeping this checker on the Python standard library lets `make check`
    run on clean hosts without adding PyYAML to SDCC's build dependencies.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception as exc:  # pragma: no cover - diagnostic path
        die(f"cannot read YAML {path}: {exc}")
    result: dict = {}
    section = None
    current = None
    current_list = None
    entries = []
    in_entries = False
    for number, line in enumerate(lines, 1):
        if not line or line.lstrip().startswith("#"):
            continue
        if line == f"{list_key}:":
            in_entries = True
            result[list_key] = entries
            section = None
            continue
        if in_entries:
            match = re.fullmatch(r"- id:\s*(.+)", line)
            if match:
                current = {"id": yaml_scalar(match.group(1))}
                entries.append(current)
                current_list = None
                continue
            match = re.fullmatch(r"  ([A-Za-z0-9_]+):(?:\s*(.*))?", line)
            if match and current is not None:
                key, raw = match.groups()
                if raw:
                    current[key] = yaml_scalar(raw)
                    current_list = None
                else:
                    current[key] = []
                    current_list = key
                continue
            match = re.fullmatch(r"  -\s*(.+)", line)
            if match and current is not None and current_list:
                current[current_list].append(yaml_scalar(match.group(1)))
                continue
            die(f"{path}:{number}: unsupported contract YAML syntax: {line!r}")

        match = re.fullmatch(r"([A-Za-z0-9_]+):(?:\s*(.*))?", line)
        if match:
            key, raw = match.groups()
            if raw:
                result[key] = yaml_scalar(raw)
                section = None
            else:
                result[key] = {}
                section = key
            continue
        match = re.fullmatch(r"  ([A-Za-z0-9_]+):(?:\s*(.*))?", line)
        if match and section:
            key, raw = match.groups()
            # Lists/nested mappings outside the fields used by this checker
            # are intentionally skipped until their next top-level key.
            if raw:
                result[section][key] = yaml_scalar(raw)
            continue
    if list_key not in result:
        die(f"{path}: missing {list_key} list")
    return result


def parse_clock_pair(raw: str) -> tuple[int, int]:
    values = [int(v) for v in re.findall(r"\d+", raw)]
    if len(values) < 2:
        die(f"expected two clock values in {raw!r}")
    return values[0], values[1]


def validate_entry(entry: dict, audit: dict) -> None:
    kind = entry.get("kind")
    if audit.get("status") != AUDIT_KINDS.get(kind):
        die(f"{entry.get('id')}: audit kind does not match {kind}")
    if entry.get("manual_detail_line") != audit.get("line"):
        die(f"{entry.get('id')}: manual detail line drift")
    if entry.get("manual_source_clock") != audit.get("source_clock"):
        die(f"{entry.get('id')}: manual source clock text drift")

    raw = audit.get("source_clock")
    if kind == "fixed":
        if entry.get("base_system_clocks") != int(raw):
            die(f"{entry['id']}: fixed clock value mismatch")
    elif kind == "conditional":
        not_taken, taken = parse_clock_pair(raw)
        if (entry.get("not_taken_system_clocks"),
                entry.get("taken_system_clocks")) != (not_taken, taken):
            die(f"{entry['id']}: conditional clock values mismatch")
    elif kind == "parameterized":
        if entry.get("wait_adjustment") == "CKCON_XDM":
            if entry.get("base_system_clocks") != int(re.match(r"\d+", raw).group()):
                die(f"{entry['id']}: MOVX base clock mismatch")
        else:
            iram, sfr = parse_clock_pair(raw)
            if (entry.get("iram_system_clocks"),
                    entry.get("sfr_system_clocks")) != (iram, sfr):
                die(f"{entry['id']}: IRAM/SFR clock values mismatch")
    elif kind == "structural_prefix":
        if entry.get("id") != "esc" or entry.get("executable") is not False:
            die("the structural entry must be the non-executable ESC prefix")


def expected_runtime_row(entry: dict) -> tuple[str, int, int, int]:
    if entry["kind"] == "fixed":
        value = entry["base_system_clocks"]
        return "UC251_FIXED", value, value, 0
    if entry["kind"] == "conditional":
        return (
            "UC251_CONDITIONAL",
            entry["not_taken_system_clocks"],
            entry["taken_system_clocks"],
            0,
        )
    if entry.get("data_condition") == "dir8_address":
        return (
            "UC251_DIR8",
            entry["iram_system_clocks"],
            entry["sfr_system_clocks"],
            2,
        )
    value = entry["base_system_clocks"]
    return "UC251_FIXED", value, value, 0


def hex_record(address: int, data: bytes) -> str:
    raw = bytes((len(data), address >> 8, address & 0xff, 0)) + data
    return ":" + raw.hex().upper() + f"{(-sum(raw)) & 0xff:02X}"


def branch_setup(identifier: str, taken: bool) -> list[str]:
    value = 1 if taken else 0
    if identifier == "jc_rel":
        return [f"set memory sfr 0xd0 {0x80 if taken else 0}"]
    if identifier == "jnc_rel":
        return [f"set memory sfr 0xd0 {0 if taken else 0x80}"]
    if identifier == "jz_rel":
        return [f"set memory sfr 0xe0 {0 if taken else 1}"]
    if identifier == "jnz_rel":
        return [f"set memory sfr 0xe0 {1 if taken else 0}"]
    if identifier == "je_rel":
        return [f"set memory sfr 0xd1 {0x02 if taken else 0}"]
    if identifier == "jne_rel":
        return [f"set memory sfr 0xd1 {0 if taken else 0x02}"]
    if identifier == "jg_rel":
        return [f"set memory sfr 0xd1 {0 if taken else 0x02}"]
    if identifier == "jle_rel":
        return [f"set memory sfr 0xd1 {0x02 if taken else 0}"]
    if identifier in ("jsl_rel", "jsle_rel"):
        return [f"set memory sfr 0xd1 {0x20 if taken else 0}"]
    if identifier in ("jsg_rel", "jsge_rel"):
        return [f"set memory sfr 0xd1 {0 if taken else 0x20}"]
    if identifier in ("jbc_bit51_rel", "jb_bit51_rel"):
        return [f"set memory bits 0x0f {value}"]
    if identifier == "jnb_bit51_rel":
        return [f"set memory bits 0x0f {1 - value}"]
    if identifier in ("jbc_bit_rel", "jb_bit_rel", "jnb_bit_rel"):
        bit_value = (1 - value) if identifier == "jnb_bit_rel" else value
        return [f"set memory iram 0x30 {0x20 if bit_value else 0}"]
    if identifier == "cjne_a_imm8_rel":
        return [f"set memory sfr 0xe0 {0 if taken else 0x5a}"]
    if identifier == "cjne_a_dir8_rel":
        return ["set memory iram 0x30 0x5a",
                f"set memory sfr 0xe0 {0 if taken else 0x5a}"]
    if identifier == "cjne_rn_imm8_rel":
        return [f"set memory regs 6 {0 if taken else 0x5a}"]
    if identifier == "cjne_at_ri_imm8_rel":
        return ["set memory regs 1 0x30",
                f"set memory iram 0x30 {0 if taken else 0x5a}"]
    if identifier == "djnz_rn_rel":
        return [f"set memory regs 5 {2 if taken else 1}"]
    if identifier == "djnz_dir8_rel":
        return [f"set memory iram 0x30 {2 if taken else 1}"]
    die(f"missing branch setup for {identifier}")


def run_ucsim(s51: Path, image: Path, commands: list[str], profile: str | None) -> str:
    env = os.environ.copy()
    if profile is None:
        env.pop("UC251_CYCLE_PROFILE", None)
    else:
        env["UC251_CYCLE_PROFILE"] = profile
    # uCsim treats ':' in a positional image as the start of its
    # ``file:offset`` input-specifier syntax.  A native Windows drive path
    # therefore gets truncated to ``C`` before the file loader sees it.  Keep
    # the invocation relative to the image directory on Windows; POSIX
    # callers retain the absolute path they historically used.
    image_arg = str(image)
    run_cwd = None
    if os.name == "nt":
        image_arg = image.name
        run_cwd = str(image.parent)
    completed = subprocess.run(
        [str(s51), "-t251", "-q", "-c", "-", image_arg],
        cwd=run_cwd,
        input="\n".join(commands + ["quit", ""]),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        env=env,
        timeout=120,
    )
    if completed.returncode:
        die(f"uCsim exited with {completed.returncode}:\n{completed.stdout}")
    return completed.stdout


def runtime_check(s51: Path, entries: list[dict]) -> None:
    executable = [e for e in entries if e["id"] != "esc"]
    cases: list[tuple[str, bytes, int, list[str]]] = []
    for entry in executable:
        data = bytes(int(value, 16) for value in entry["source_bytes"])
        if entry["kind"] == "fixed":
            expected = entry["base_system_clocks"]
        elif entry["kind"] == "conditional":
            # The exhaustive path checks below determine both values.  This
            # pass proves that every canonical byte sample resolves uniquely.
            expected = -1
        elif entry.get("data_condition") == "dir8_address":
            expected = entry["sfr_system_clocks"] if data[2] >= 0x80 else entry["iram_system_clocks"]
        else:
            expected = entry["base_system_clocks"]
        cases.append((entry["id"], data, expected, []))

    for entry in executable:
        if entry.get("data_condition") == "dir8_address":
            data = bytearray(int(value, 16) for value in entry["source_bytes"])
            data[2] = 0x80
            cases.append((entry["id"] + "-sfr", bytes(data), entry["sfr_system_clocks"], []))

    conditional = [e for e in executable if e["kind"] == "conditional"]
    if len(conditional) != 24:
        die("runtime branch matrix requires exactly 24 conditional forms")
    for entry in conditional:
        data = bytes(int(value, 16) for value in entry["source_bytes"])
        if data[-1] != 0:
            die(f"{entry['id']}: rel=0 runtime sample is required")
        for taken in (False, True):
            expected = entry["taken_system_clocks"] if taken else entry["not_taken_system_clocks"]
            cases.append((
                entry["id"] + ("-taken-rel0" if taken else "-not-taken-rel0"),
                data,
                expected,
                branch_setup(entry["id"], taken),
            ))

    with tempfile.TemporaryDirectory(prefix="mcs251-cycle-model.") as directory:
        image = Path(directory) / "cycle-cases.ihx"
        records = []
        commands = ["set error unknown_code on", "set opt selfjump_stop 0"]
        for index, (_label, data, _expected, setup) in enumerate(cases):
            address = index * 16
            records.append(hex_record(address, data))
            commands.extend(setup)
            commands.extend((
                f"pc 0x{address:04x}",
                "timer set stc32_sysclk 0",
                "step 1",
                "timer get stc32_sysclk",
            ))
        records.append(":00000001FF")
        image.write_text("\n".join(records) + "\n", encoding="ascii")
        output = run_ucsim(s51, image, commands, EXPECTED_PROFILE)

        ticks = [int(value) for value in re.findall(
            r'timer #\d+\("stc32_sysclk"\).*?\((\d+) clks\)', output
        )]
        if len(ticks) != len(cases):
            die(f"expected {len(cases)} runtime counter results, got {len(ticks)}")
        failures = []
        for (label, _data, expected, _setup), actual in zip(cases, ticks):
            if expected < 0:
                entry = next(e for e in conditional if e["id"] == label)
                valid = {entry["not_taken_system_clocks"], entry["taken_system_clocks"]}
            else:
                valid = {expected}
            if actual not in valid:
                failures.append(f"{label}: expected {sorted(valid)}, got {actual}")
        if failures:
            die("runtime cycle mismatch:\n" + "\n".join(failures))
        if "STC32 cycle model:" in output or "Invalid instruction" in output:
            die("runtime matrix hit a fail-closed diagnostic:\n" + output[-4000:])

        nop = Path(directory) / "nop.ihx"
        nop.write_text(hex_record(0, b"\x00") + "\n:00000001FF\n", encoding="ascii")
        common = ["step 1", "timer get time", "timer get stc32_sysclk"]
        profiled = run_ucsim(s51, nop, common, EXPECTED_PROFILE)
        if not re.search(r'"time".*\(12 clks\)', profiled) or not re.search(
                r'"stc32_sysclk".*\(1 clks\)', profiled):
            die("profiled NOP did not preserve legacy 12-clock tick plus 1 system clock")
        reset_counter = run_ucsim(
            s51, nop, ["step 1", "reset", "timer get stc32_sysclk"], EXPECTED_PROFILE
        )
        if not re.search(r'"stc32_sysclk".*\(0 clks\)', reset_counter):
            die("CPU reset did not clear the normative cycle counter")
        forced_start = run_ucsim(
            s51,
            nop,
            ["timer start stc32_sysclk", "step 1", "timer get stc32_sysclk"],
            EXPECTED_PROFILE,
        )
        if not re.search(r'"stc32_sysclk".*\(1 clks\)', forced_start):
            die("timer start coupled the normative counter to the legacy tick domain")
        legacy = run_ucsim(s51, nop, ["step 1", "timer get time", "timer list"], None)
        if not re.search(r'"time".*\(12 clks\)', legacy) or "stc32_sysclk" in legacy:
            die("default simulator mode changed or exposed the optional counter")
        invalid = run_ucsim(s51, nop, ["step 1"], "invalid-lt2-profile")
        if "unsupported profile 'invalid-lt2-profile' at PC=0x000000" not in invalid:
            die("unknown profile did not fail closed before execution")

        for register, value in ((0xe9, 1), (0xea, 1)):
            unsupported_wait = run_ucsim(
                s51,
                nop,
                [f"set memory sfr 0x{register:02x} {value}", "step 1",
                 "timer get stc32_sysclk"],
                EXPECTED_PROFILE,
            )
            if "unsupported wait configuration" not in unsupported_wait or not re.search(
                    r'"stc32_sysclk".*\(0 clks\)', unsupported_wait):
                die(f"nonzero SFR {register:#x} did not fail closed before counting")

        unknown = Path(directory) / "unknown.ihx"
        unknown.write_text(hex_record(0, b"\xff") + "\n:00000001FF\n", encoding="ascii")
        invalid_form = run_ucsim(s51, unknown, ["step 1", "timer get stc32_sysclk"], EXPECTED_PROFILE)
        if "unknown form" not in invalid_form or not re.search(
                r'"stc32_sysclk".*\(0 clks\)', invalid_form):
            die("unknown form did not fail closed without accumulating clocks")

    print(
        "cycle-model runtime: PASS "
        f"canonical={len(executable)} dir8_sfr=8 branches={len(conditional)}x2 "
        "rel0=48 reset=true decoupled=true default_legacy=true "
        "wait0_enforced=true fail_closed=true"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cycle-contract", type=Path, required=True)
    parser.add_argument("--isa-contract", type=Path, required=True)
    parser.add_argument("--manual-audit", type=Path)
    parser.add_argument("--timing-table", type=Path)
    parser.add_argument("--s51", type=Path)
    args = parser.parse_args()

    cycle = load_contract(args.cycle_contract, "entries")
    isa = load_contract(args.isa_contract, "instructions")
    audit = None
    if args.manual_audit:
        try:
            audit = json.loads(args.manual_audit.read_text(encoding="utf-8"))
        except Exception as exc:
            die(f"cannot read manual audit {args.manual_audit}: {exc}")

    profile = cycle.get("profile", {})
    if cycle.get("status") != "approved" or cycle.get("roadmap_id") != "LT-2":
        die("contract must be approved specifically for LT-2")
    if profile.get("id") != EXPECTED_PROFILE:
        die("unexpected profile id")
    if profile.get("time_unit") != "SYSTEM_CLOCK":
        die("profile time unit must be SYSTEM_CLOCK")
    if (profile.get("wtst"), profile.get("ckcon_xdm")) != (0, 0):
        die("version 1 only permits WTST=0 and CKCON[2:0]=0")
    if profile.get("unknown_policy") != "FAIL_CLOSED":
        die("unknown profile/form policy must fail closed")
    if profile.get("timer_irq_coupling") is not False:
        die("the normative counter must remain independent of timer/IRQ")
    if profile.get("measurement_counter_access") != "NON_USER_TEST_RESET_ONLY":
        die("counter mutation must be restricted to isolated test setup")

    entries = cycle.get("entries", [])
    isa_entries = isa.get("instructions", [])
    if cycle.get("entry_count") != 269 or len(entries) != 269:
        die("cycle contract must contain exactly 269 entries")
    if isa.get("instruction_count") != 269 or len(isa_entries) != 269:
        die("ISA contract must contain exactly 269 entries")
    if Counter(e.get("kind") for e in entries) != Counter(EXPECTED_COUNTS):
        die("cycle kind counts differ from 232/12/24/1")

    ids = [e.get("id") for e in entries]
    isa_ids = [e.get("id") for e in isa_entries]
    if ids != isa_ids or len(set(ids)) != len(ids):
        die("cycle IDs/order must exactly match the canonical ISA contract")
    by_audit = None
    if audit is not None:
        by_audit = {r.get("id"): r for r in audit.get("records", [])}
        if set(by_audit) != set(ids):
            die("manual audit IDs do not exactly match the cycle contract")
        if cycle.get("source", {}).get("manual_pdf_sha256") != audit.get("manual_pdf_sha256"):
            die("manual PDF hash drift")
        if cycle.get("source", {}).get("manual_detail_text_sha256") != audit.get("detail_text_sha256"):
            die("manual detail text hash drift")
    for hash_key in ("manual_pdf_sha256", "manual_detail_text_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", cycle.get("source", {}).get(hash_key, "")):
            die(f"missing or invalid source hash: {hash_key}")
    if cycle.get("source", {}).get("encoding_contract_sha256") != sha256(args.isa_contract):
        die("cycle contract is not bound to the current ISA contract hash")

    for entry, isa_entry in zip(entries, isa_entries):
        for key in ("id", "mnemonic", "operands", "source_bytes", "length"):
            if entry.get(key) != isa_entry.get(key):
                die(f"{entry.get('id')}: {key} differs from ISA contract")
        if by_audit is not None:
            validate_entry(entry, by_audit[entry["id"]])

    if args.timing_table:
        table = args.timing_table.read_text(encoding="utf-8")
        generated_ids = re.findall(r'/\*\s*cycle-id:\s*([a-z0-9_]+)\s*\*/', table)
        if generated_ids != [e["id"] for e in entries if e["id"] != "esc"]:
            die("generated simulator timing table IDs/order drift")
        declared = re.search(r"UC251_CYCLE_TABLE_CONTRACT_SHA256\s+\"([0-9a-f]{64})\"", table)
        if not declared or declared.group(1) != sha256(args.cycle_contract):
            die("generated simulator timing table is not bound to this contract")
        rows = re.findall(
            r'/\*\s*cycle-id:\s*([a-z0-9_]+)\s*\*/\s*'
            r'UC251_CYCLE_ENTRY\("[^"]+",\s*"[^"]+",\s*"[^"]+",\s*'
            r'(\d+),\s*(UC251_[A-Z0-9_]+),\s*(\d+),\s*(\d+),\s*(\d+)\)',
            table,
        )
        if len(rows) != 268:
            die("cannot parse all generated simulator timing rows")
        expected_by_id = {e["id"]: e for e in entries if e["id"] != "esc"}
        for identifier, length, mode, value0, value1, offset in rows:
            entry = expected_by_id[identifier]
            actual = (mode, int(value0), int(value1), int(offset))
            if int(length) != entry["length"] or actual != expected_runtime_row(entry):
                die(f"{identifier}: generated runtime timing values drift")

    print(
        "cycle-model check: PASS "
        f"profile={EXPECTED_PROFILE} entries=269 "
        "kinds=232/12/24/1 unit=SYSTEM_CLOCK fail_closed=true"
    )
    if args.s51:
        if not args.s51.is_file():
            die(f"missing uCsim executable: {args.s51}")
        runtime_check(args.s51.resolve(), entries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
