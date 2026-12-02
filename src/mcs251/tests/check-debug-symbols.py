#!/usr/bin/env python3

import argparse
from contextlib import nullcontext
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile


CDB_LINE = re.compile(
    r"^L:(?P<label>C\$(?P<source>[^$]+)\$(?P<line>[0-9]+)\$[^:]+):"
    r"(?P<address>[0-9A-Fa-f]{1,8})$"
)
CDB_SYMBOL_ADDRESS = re.compile(
    r"^L:(?P<label>[FG][^:]+):(?P<address>[0-9A-Fa-f]{1,8})$"
)
CDB_FRAME_ROW = re.compile(
    r"^L:(?P<label>U\$[^:]+):(?P<address>[0-9A-Fa-f]{1,8})$"
)
MAP_CODE = re.compile(
    r"^C:\s+(?P<address>[0-9A-Fa-f]{8})\s+(?P<label>\S+)(?:\s|$)"
)
MAP_DATA = re.compile(
    r"^\s+(?P<address>[0-9A-Fa-f]{8})\s+(?P<label>\S+)(?:\s|$)"
)
MAP_LIBRARY = re.compile(r"^(?P<path>.+\.lib)\s*$")

RUNTIME_LIBRARIES = (
    "mcs251.lib",
    "libsdcc.lib",
    "liblong.lib",
    "libint.lib",
    "libfloat.lib",
    "liblonglong.lib",
)
REQUIRED_CDB_ADDRESSES = {
    "Fdebug_smoke$mcs251_debug_step$0$0":
        "Fdebug_smoke$mcs251_debug_step$0",
    "G$main$0$0": "G$main$0$0",
    "G$mcs251_debug_marker$0_0$0": "G$mcs251_debug_marker$0_0$0",
}


def fail(message):
    raise RuntimeError(message)


def run(command, *, env):
    result = subprocess.run(
        command, env=env, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False,
    )
    if result.returncode:
        fail(
            "SDCC debug-symbol build failed with exit code "
            f"{result.returncode}:\n{result.stdout}"
        )
    if "?ASlink-Warning-" in result.stdout:
        fail("SDCC debug-symbol build emitted a linker warning:\n" + result.stdout)
    return result.stdout


def normalized_name(name):
    return re.sub(r"[\s-]", "_", name)


def function_source_lines(source_file_lines, name):
    function_re = re.compile(rf"\b{re.escape(name)}\s*\(")
    matches = [index for index, line in enumerate(source_file_lines)
               if function_re.search(line)]
    if len(matches) != 1:
        fail(f"expected exactly one source definition for {name}")
    start = matches[0]
    depth = 0
    opened = False
    result = set()
    for index in range(start, len(source_file_lines)):
        line = source_file_lines[index]
        result.add(index + 1)
        depth += line.count("{") - line.count("}")
        opened = opened or "{" in line
        if opened and depth == 0:
            return result
    fail(f"source definition has no complete body: {name}")


def parse_cdb(path, source):
    lines = path.read_text(encoding="ascii").splitlines()
    source_label = normalized_name(source.name)
    module_name = Path(source_label).stem
    source_file_lines = source.read_text(encoding="utf-8").splitlines()
    if lines.count(f"M:{module_name}") != 1:
        fail(f"CDB module record is not stable: expected M:{module_name}")
    required_records = (
        "F:Fdebug_smoke$mcs251_debug_step$0_0$0",
        "F:G$main$0_0$0",
        "S:G$mcs251_debug_marker$0_0$0",
        "S:G$main$0_0$0",
    )
    for required in required_records:
        count = sum(line.startswith(required) for line in lines)
        if count != 1:
            fail(
                "CDB must contain exactly one required symbol record: "
                f"{required} (found {count})"
            )

    source_lines = []
    symbol_addresses = {}
    frame_rows = []
    for record in lines:
        match = CDB_LINE.match(record)
        if match:
            if match.group("source") != source_label:
                fail(
                    "CDB source record escaped the input basename: "
                    f"{match.group('source')!r}"
                )
            line_number = int(match.group("line"), 10)
            address = int(match.group("address"), 16)
            if not 1 <= line_number <= len(source_file_lines):
                fail(f"CDB source line is outside the input: {line_number}")
            if address > 0xFFFFFF:
                fail(f"CDB source address is not 24-bit: 0x{address:x}")
            source_lines.append((match.group("label"), line_number, address))
            continue

        match = CDB_FRAME_ROW.match(record)
        if match:
            address = int(match.group("address"), 16)
            if address > 0xFFFFFF:
                fail(f"CDB frame-row address is not 24-bit: 0x{address:x}")
            frame_rows.append((match.group("label"), address))
            continue

        match = CDB_SYMBOL_ADDRESS.match(record)
        if match:
            address = int(match.group("address"), 16)
            if address > 0xFFFFFF:
                fail(f"CDB symbol address is not 24-bit: 0x{address:x}")
            symbol_addresses.setdefault(match.group("label"), []).append(address)

    if not source_lines:
        fail("CDB has no source line address records")
    if source_lines != sorted(source_lines, key=lambda item: item[2]):
        fail("CDB source line addresses are not monotonically ordered")
    for label in REQUIRED_CDB_ADDRESSES:
        addresses = symbol_addresses.get(label, [])
        if len(addresses) != 1:
            fail(
                "CDB must contain exactly one address record for "
                f"{label}: {addresses}"
            )
    if not any(line == 10 for _, line, _ in source_lines):
        fail("CDB has no source line record for main")
    if not any(line == 17 for _, line, _ in source_lines):
        fail("CDB has no source line record for the loop body")
    isr_lines = function_source_lines(source_file_lines, "mcs251_debug_isr")
    isr_source_rows = [
        (line, address) for _, line, address in source_lines
        if line in isr_lines
    ]
    if not isr_source_rows:
        fail("CDB has no source line records for the interrupt handler")
    frame_addresses = {address for _, address in frame_rows}
    if any(address in frame_addresses for _, address in isr_source_rows):
        fail("CDB contains an ECALL frame row for the interrupt handler")
    if not any(address in frame_addresses
               for _, line_number, address in source_lines
               if line_number not in isr_lines):
        fail("CDB has no normal-function frame rows for comparison")
    return {
        "bytes": path.read_bytes(),
        "source_lines": tuple(source_lines),
        "frame_rows": tuple(frame_rows),
        "isr_source_rows": tuple(isr_source_rows),
        "symbol_addresses": {
            label: addresses[0]
            for label, addresses in symbol_addresses.items()
            if len(addresses) == 1
        },
    }


def parse_map(path, cdb, library_dir):
    code_records = []
    labels = {}
    linked_libraries = []
    for record in path.read_text(encoding="utf-8").splitlines():
        match = MAP_CODE.match(record)
        is_code = match is not None
        if not match:
            match = MAP_DATA.match(record)
        if not match:
            library_match = MAP_LIBRARY.match(record)
            if library_match:
                linked_libraries.append(
                    Path(library_match.group("path")).resolve()
                )
            continue
        address = int(match.group("address"), 16)
        label = match.group("label")
        if is_code:
            code_records.append((label, address))
        labels.setdefault(label, []).append(address)

    source_records = []
    for label, address in code_records:
        if label.startswith("C$"):
            source_records.append((label, address))
    if not source_records:
        fail("linker map has no C source line records")

    expected_records = {
        (label, address)
        for label, _, address in cdb["source_lines"]
    }
    if not expected_records.issubset(set(source_records)):
        fail("linker map source line addresses do not match CDB")

    main_addresses = labels.get("_main", [])
    if len(main_addresses) != 1:
        fail(f"linker map must contain exactly one _main address: {main_addresses}")
    if main_addresses[0] != cdb["symbol_addresses"]["G$main$0$0"]:
        fail("linker map _main address differs from CDB main address")

    debug_symbols = []
    for cdb_label, map_label in REQUIRED_CDB_ADDRESSES.items():
        cdb_address = cdb["symbol_addresses"][cdb_label]
        map_addresses = labels.get(map_label, [])
        if map_addresses != [cdb_address]:
            fail(
                f"linker map address for {map_label} differs from CDB: "
                f"map={map_addresses}, cdb=0x{cdb_address:x}"
            )
        debug_symbols.append((map_label, cdb_address))

    expected_library_dir = library_dir.resolve()
    if not linked_libraries:
        fail("linker map has no linked runtime libraries")
    outside = [
        str(path) for path in linked_libraries
        if path.parent != expected_library_dir
    ]
    if outside:
        fail(
            "linker map used libraries outside --library-dir: "
            + ", ".join(outside)
        )
    linked_names = {path.name for path in linked_libraries}
    for required in ("mcs251.lib", "libsdcc.lib"):
        if required not in linked_names:
            fail(f"linker map did not load required runtime library: {required}")
    return {
        "bytes": path.read_bytes(),
        "source_records": tuple(source_records),
        "main_address": main_addresses[0],
        "debug_symbols": tuple(debug_symbols),
        "linked_libraries": tuple(linked_libraries),
    }


def check_missing_address_mutations(cdb_path, source, output_dir):
    records = cdb_path.read_text(encoding="ascii").splitlines()
    mutation_labels = (
        "Fdebug_smoke$mcs251_debug_step$0$0",
        "G$mcs251_debug_marker$0_0$0",
    )
    for index, label in enumerate(mutation_labels):
        prefix = f"L:{label}:"
        if sum(record.startswith(prefix) for record in records) != 1:
            fail(f"cannot create missing-address mutation for {label}")
        mutated = output_dir / f"missing-address-{index}.cdb"
        mutated.write_text(
            "\n".join(record for record in records if not record.startswith(prefix))
            + "\n",
            encoding="ascii",
        )
        try:
            parse_cdb(mutated, source)
        except RuntimeError:
            continue
        fail(f"CDB missing-address mutation was accepted: {label}")


def compile_image(args, output_dir, env):
    image = output_dir / "debug-smoke.hex"
    run([
        str(args.sdcc), "-mmcs251", "--debug", "--no-xinit-opt",
        "--nostdlib",
        "--code-loc", "0xff0000", "-Wl-b GSINIT0=0xfc2800",
        f"-I{args.device_include}",
        f"-I{args.device_include / 'mcs51'}",
        f"-L{args.library_dir}", *RUNTIME_LIBRARIES,
        "-o", str(image), str(args.source),
    ], env=env)
    cdb = image.with_suffix(".cdb")
    map_file = image.with_suffix(".map")
    if not cdb.exists() or not map_file.exists():
        fail("debug build did not produce both CDB and linker map files")
    return cdb, map_file


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdcc", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--device-include", required=True, type=Path)
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--work-dir", type=Path)
    args = parser.parse_args()
    args.sdcc = args.sdcc.resolve()
    args.source = args.source.resolve()
    args.device_include = args.device_include.resolve()
    args.library_dir = args.library_dir.resolve()
    for path in (args.sdcc, args.source, args.device_include, args.library_dir):
        if not path.exists():
            parser.error(f"required path does not exist: {path}")
    missing_libraries = [
        name for name in RUNTIME_LIBRARIES
        if not (args.library_dir / name).is_file()
    ]
    if missing_libraries:
        parser.error(
            "--library-dir is missing required runtime libraries: "
            + ", ".join(missing_libraries)
        )

    env = os.environ.copy()
    env["PATH"] = f"{args.sdcc.parent}:{env.get('PATH', '')}"
    workspace = (
        nullcontext(args.work_dir.resolve())
        if args.work_dir else tempfile.TemporaryDirectory(prefix="sdcc-mcs251-debug.")
    )
    with workspace as temporary:
        root = Path(temporary)
        root.mkdir(parents=True, exist_ok=True)
        first_dir = root / "first"
        second_dir = root / "second"
        first_dir.mkdir()
        second_dir.mkdir()
        first_cdb, first_map = compile_image(args, first_dir, env)
        second_cdb, second_map = compile_image(args, second_dir, env)
        first = parse_cdb(first_cdb, args.source)
        second = parse_cdb(second_cdb, args.source)
        first_map_data = parse_map(first_map, first, args.library_dir)
        second_map_data = parse_map(second_map, second, args.library_dir)
        mutation_dir = root / "mutations"
        mutation_dir.mkdir()
        check_missing_address_mutations(first_cdb, args.source, mutation_dir)

        if first["bytes"] != second["bytes"]:
            fail("repeated debug builds produced different CDB bytes")
        if first_map_data["source_records"] != second_map_data["source_records"]:
            fail("repeated debug builds produced different source line mappings")
        if first_map_data["main_address"] != second_map_data["main_address"]:
            fail("repeated debug builds produced different main addresses")
        if first_map_data["debug_symbols"] != second_map_data["debug_symbols"]:
            fail("repeated debug builds produced different debug symbol addresses")
        if first_map_data["linked_libraries"] != second_map_data["linked_libraries"]:
            fail("repeated debug builds used different runtime libraries")

        cdb_digest = hashlib.sha256(first["bytes"]).hexdigest()[:16]
        print(
            "MCS251 debug symbols PASS: "
            f"cdb_sha256={cdb_digest} source_lines={len(first['source_lines'])} "
            f"symbols={len(first_map_data['debug_symbols'])} "
            f"main=0x{first_map_data['main_address']:06x} "
            f"isr_source_rows={len(first['isr_source_rows'])} "
            "isr_frame_rows=0 mutations=2/2 repeated=stable"
        )


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(f"check-debug-symbols: FAIL: {error}")
