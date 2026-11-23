#!/usr/bin/env python3
"""Check the bounded LT-3B uCsim command-console contract.

This is deliberately the command console contract, not the incomplete RGDB
or GDB remote implementation.  A socket console started with ``-Z PORT -P``
uses a NUL prompt as the response delimiter.  The first connection may emit
telnet negotiation and the welcome text in separate frames; request() waits
for the echoed command so that those transport details cannot shift the
transcript by one command.

The fixture is linked at address zero because the current MCS-251 uCsim
memory model exposes the 128 KiB code window 0x000000..0x01ffff.  High CODE
mapping (the real STC32 reset region 0xffxxxx) remains a separate simulator
scope and is not silently claimed by this check.
"""

import argparse
import importlib.util
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time


ROM_HIGHEST = 0x01FFFF
FRAME_LIMIT = 16


def fail(message):
    raise RuntimeError(message)


def load_debug_symbols_module():
    path = Path(__file__).with_name("check-debug-symbols.py")
    spec = importlib.util.spec_from_file_location("check_debug_symbols", path)
    if spec is None or spec.loader is None:
        fail(f"cannot load debug-symbol checker: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reserve_tcp_port():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]
    finally:
        listener.close()


def connect_to_sim(port, process):
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read().decode("utf-8", errors="replace")
            fail(
                f"uCsim exited before opening debug console "
                f"(rc={process.returncode}): {output}"
            )
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(2.0)
        try:
            connection.connect(("127.0.0.1", port))
            return connection
        except OSError:
            connection.close()
            time.sleep(0.02)
    fail("uCsim did not open its command console")


class CommandConsole:
    def __init__(self, connection):
        self.connection = connection

    def frame(self):
        payload = bytearray()
        while True:
            value = self.connection.recv(1)
            if not value:
                fail("uCsim closed the command console before its NUL prompt")
            if value == b"\0":
                return bytes(payload)
            payload.extend(value)

    def request(self, command):
        self.connection.sendall((command + "\n").encode("ascii"))
        echoes = ((command + "\r\n").encode("ascii"),
                  (command + "\n").encode("ascii"),
                  # The native Windows console backend echoes CRLF as
                  # CRCRLF.  Accept that transport spelling while keeping
                  # the command-level framing contract unchanged.
                  (command + "\r\r\n").encode("ascii"))
        frames = []
        for _ in range(FRAME_LIMIT):
            payload = self.frame()
            frames.append(payload)
            if any(echo in payload for echo in echoes):
                return payload
        preview = " | ".join(
            frame.decode("utf-8", errors="replace")[:160]
            for frame in frames
        )
        fail(f"no echoed response for {command!r}: {preview!r}")


def text(payload):
    return payload.decode("utf-8", errors="replace")


def parse_line_pc(payload):
    for line in text(payload).splitlines():
        match = re.match(r"^0x([0-9a-fA-F]{5,8})\s", line)
        if match:
            return int(match.group(1), 16)
    fail(f"uCsim response has no disassembly PC: {text(payload)!r}")


def parse_state_pc(payload):
    match = re.search(r"PC=\s+0x([0-9a-fA-F]{6,8})", text(payload))
    if not match:
        fail(f"uCsim state response has no PC: {text(payload)!r}")
    return int(match.group(1), 16)


def parse_stop_pc(payload):
    match = re.search(r"Stop at 0x([0-9a-fA-F]{5,8}):", text(payload))
    if not match:
        fail(f"uCsim stop response has no stop PC: {text(payload)!r}")
    return int(match.group(1), 16)


def build_fixture(args, output_dir, symbols):
    image = output_dir / "ucsim-debug-smoke.hex"
    env = os.environ.copy()
    env["PATH"] = f"{args.sdcc.parent}{os.pathsep}{env.get('PATH', '')}"
    symbols.run([
        str(args.sdcc), "-mmcs251", "--debug", "--no-xinit-opt",
        "--nostdlib", "--code-loc", "0x0000",
        "-Wl-b GSINIT0=0x0000",
        f"-I{args.device_include}",
        f"-I{args.device_include / 'mcs51'}",
        f"-L{args.library_dir}", *symbols.RUNTIME_LIBRARIES,
        "-o", str(image), str(args.source),
    ], env=env)
    cdb = image.with_suffix(".cdb")
    map_file = image.with_suffix(".map")
    if not cdb.exists() or not map_file.exists():
        fail("uCsim debug fixture did not produce CDB and Map files")
    cdb_data = symbols.parse_cdb(cdb, args.source)
    map_data = symbols.parse_map(map_file, cdb_data, args.library_dir)
    main_address = map_data["main_address"]
    if main_address > ROM_HIGHEST:
        fail(
            "uCsim debug fixture escaped its bounded ROM window: "
            f"main=0x{main_address:06x} > 0x{ROM_HIGHEST:06x}"
        )
    return image, main_address


def exercise(args, image, main_address):
    port = reserve_tcp_port()
    image_arg = image.name if os.name == "nt" else str(image)
    run_cwd = str(image.parent) if os.name == "nt" else None
    process = subprocess.Popen(
        [str(args.s51), "-q", "-P", "-Z", str(port), "-t", "251", image_arg],
        cwd=run_cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    connection = None
    try:
        connection = connect_to_sim(port, process)
        console = CommandConsole(connection)
        # The first frame is the prompt emitted while the socket is attached;
        # it can contain telnet negotiation bytes and has no command echo.
        console.frame()

        state = console.request("state")
        if "CPU state= OK" not in text(state) or parse_state_pc(state) != 0:
            fail(f"initial uCsim state is not reset/ready: {text(state)!r}")

        main_hex = f"0x{main_address:06x}"
        set_main = console.request(f"pc {main_hex}")
        if parse_line_pc(set_main) != main_address:
            fail(f"pc command did not select main: {text(set_main)!r}")
        set_reset = console.request("pc 0x000000")
        if parse_line_pc(set_reset) != 0:
            fail(f"pc command did not restore the reset PC: {text(set_reset)!r}")

        breakpoint = console.request(f"break {main_hex}")
        if f"Breakpoint 1 at 0x{main_address:06x}" not in text(breakpoint):
            fail(f"break command did not create the expected breakpoint: "
                 f"{text(breakpoint)!r}")

        listed = console.request("info breakpoints")
        if not re.search(
                rf"^1\s+fetch\s+keep\s+1\s+1\s+0x0*{main_address:x}\s+true",
                text(listed), re.MULTILINE):
            fail(f"breakpoint listing is incomplete: {text(listed)!r}")

        run_result = console.request("run")
        if "Breakpoint" not in text(run_result):
            fail(f"run did not stop at the fetch breakpoint: {text(run_result)!r}")
        if parse_stop_pc(run_result) != main_address:
            fail(f"run stopped at the wrong PC: {text(run_result)!r}")
        if f"F 0x{main_address:06x}" not in text(run_result):
            fail(f"run did not emit the debugger stop marker: {text(run_result)!r}")

        stopped = console.request("state")
        if parse_state_pc(stopped) != main_address or "Simulation: stopped" not in text(stopped):
            fail(f"state did not preserve the breakpoint stop: {text(stopped)!r}")

        stepped = console.request("step")
        if "stepped" not in text(stepped) or "F 0x" not in text(stepped):
            fail(f"step did not emit a machine-readable stop marker: {text(stepped)!r}")
        step_pc = parse_stop_pc(stepped)
        if step_pc == main_address:
            fail(f"step did not advance past the stopped breakpoint: {text(stepped)!r}")

        next_hex = f"0x{step_pc:06x}"
        next_breakpoint = console.request(f"break {next_hex}")
        if f"Breakpoint 2 at 0x{step_pc:06x}" not in text(next_breakpoint):
            fail("break command did not create the continuation breakpoint: "
                 f"{text(next_breakpoint)!r}")

        console.request("pc 0x000000")
        repeated_hit = console.request("run")
        if parse_stop_pc(repeated_hit) != main_address:
            fail("persistent breakpoint did not re-arm after leaving its PC: "
                 f"{text(repeated_hit)!r}")
        continued = console.request("run")
        if "Breakpoint" not in text(continued) or parse_stop_pc(continued) != step_pc:
            fail("run did not continue past the stopped breakpoint: "
                 f"{text(continued)!r}")

        console.request(f"clear {next_hex}")
        console.request(f"pc {main_hex}")
        unit_stepped = console.request("step 1 fclk")
        if "F 0x" not in text(unit_stepped):
            fail("unit step did not emit a machine-readable stop marker: "
                 f"{text(unit_stepped)!r}")
        unit_step_pc = parse_stop_pc(unit_stepped)
        if unit_step_pc != step_pc:
            fail("unit step did not reach the same next instruction as step: "
                 f"plain=0x{step_pc:06x}, unit=0x{unit_step_pc:06x}")

        console.request(f"clear {main_hex}")
        cleared = console.request("info breakpoints")
        if re.search(r"^\s*\d+\s+fetch\s+", text(cleared), re.MULTILINE):
            fail(f"clear did not remove all fetch breakpoints: {text(cleared)!r}")

        invalid = console.request("not-a-command")
        if "Parser error: syntax error" not in text(invalid):
            fail(f"unknown command was not rejected: {text(invalid)!r}")
        recovered = console.request("state")
        if ("CPU state= OK" not in text(recovered) or
                parse_state_pc(recovered) != unit_step_pc):
            fail("command console did not recover after parser rejection: "
                 f"{text(recovered)!r}")
        return main_address, step_pc, unit_step_pc
    finally:
        if connection is not None:
            try:
                connection.sendall(b"quit\n")
            except OSError:
                pass
            connection.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if process.stdout is not None:
            process.stdout.read()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdcc", required=True, type=Path)
    parser.add_argument("--s51", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--device-include", required=True, type=Path)
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--work-dir", type=Path)
    args = parser.parse_args()
    args.sdcc = args.sdcc.resolve()
    args.s51 = args.s51.resolve()
    args.source = args.source.resolve()
    args.device_include = args.device_include.resolve()
    args.library_dir = args.library_dir.resolve()
    for path in (
            args.sdcc, args.s51, args.source,
            args.device_include, args.library_dir):
        if not path.exists():
            parser.error(f"required path does not exist: {path}")

    symbols = load_debug_symbols_module()
    missing = [
        name for name in symbols.RUNTIME_LIBRARIES
        if not (args.library_dir / name).is_file()
    ]
    if missing:
        parser.error("--library-dir is missing required runtime libraries: "
                     + ", ".join(missing))

    if args.work_dir:
        root = args.work_dir.resolve()
        root.mkdir(parents=True, exist_ok=True)
        workspace = None
    else:
        workspace = tempfile.TemporaryDirectory(prefix="sdcc-mcs251-ucsim-debug.")
        root = Path(workspace.name)
    try:
        image, main_address = build_fixture(args, root, symbols)
        first = exercise(args, image, main_address)
        second = exercise(args, image, main_address)
        if first != second:
            fail(f"repeated uCsim debug sessions differ: {first!r} != {second!r}")
        print(
            "MCS251 uCsim debug PASS: "
            f"transport=tcp-nul main=0x{main_address:06x} "
            f"step_stop=0x{first[1]:06x} breakpoint=run/clear "
            "continue=next unit-step=matched unknown=reject/recover "
            "repeated=stable"
        )
    finally:
        if workspace is not None:
            workspace.cleanup()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(f"check-ucsim-debug: FAIL: {error}")
