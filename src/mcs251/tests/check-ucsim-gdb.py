#!/usr/bin/env python3
"""Check the bounded LT-3C uCsim RSP debug contract.

This is intentionally a bounded remote protocol surface: the MCS-251 core
register file, target XML, read-only CODE and SPX-stack reads, software fetch breakpoints,
continue/step, and raw Ctrl-C interruption.  The STC32G12K128 physical CODE window at
0xFE0000..0xFFFFFF is backed by the same 128 KiB cells as the historical low
compatibility view.  It does not claim threads, multicore execution,
reset-vector policy, or IDE integration.
"""

import argparse
from contextlib import nullcontext
import importlib.util
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET


ROM_HIGHEST = 0x01FFFF
PHYSICAL_ROM_LOWEST = 0xFE0000
PHYSICAL_ROM_HIGHEST = 0xFFFFFF
PHYSICAL_RESET = 0xFF0000
RSP_PACKET_SIZE = 0x4000
STOP_PACKET = re.compile(r"^T(?P<signal>[0-9a-fA-F]{2})pc:(?P<pc>[0-9a-fA-F]{6});$")
GDB_REGISTER_NAMES = (
    *(f"r{number}" for number in range(32)),
    *(f"r{number}" for number in range(56, 64)),
    "psw", "psw1", "pc",
)
PC_REGISTER = 42
PC_READ_REQUEST = f"p{PC_REGISTER:x}"
GDB_REGISTER_WIDTHS = (1,) * PC_REGISTER + (3,)


def fail(message):
    raise RuntimeError(message)


def make_register_packet(values=None):
    values = {} if values is None else values
    fields = []
    for number, width in enumerate(GDB_REGISTER_WIDTHS):
        value = values.get(number, 0)
        if value < 0 or value >= 1 << (width * 8):
            fail(f"register {number} value does not fit {width} bytes: {value:#x}")
        fields.append(f"{value:0{width * 2}x}")
    return "".join(fields)


ZERO_REGISTER_PACKET = make_register_packet()


def register_from_packet(packet, number):
    expected_length = sum(GDB_REGISTER_WIDTHS) * 2
    if len(packet) != expected_length or not re.fullmatch(r"[0-9a-fA-F]+", packet):
        fail(
            f"malformed full register packet: length={len(packet)}, "
            f"expected={expected_length}"
        )
    if number < 0 or number >= len(GDB_REGISTER_WIDTHS):
        fail(f"register number outside packet: {number}")
    offset = sum(GDB_REGISTER_WIDTHS[:number]) * 2
    width = GDB_REGISTER_WIDTHS[number] * 2
    return int(packet[offset:offset + width], 16)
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


class RspConnection:
    def __init__(self, connection):
        self.connection = connection
        self.no_ack = False

    def _recv_exact(self, size):
        result = bytearray()
        while len(result) < size:
            chunk = self.connection.recv(size - len(result))
            if not chunk:
                fail("uCsim closed an incomplete RSP packet")
            result.extend(chunk)
        return bytes(result)

    def send(self, payload, *, split_at=None, checksum_delta=0):
        encoded = payload.encode("ascii")
        checksum = (sum(encoded) + checksum_delta) & 0xff
        frame = b"$" + encoded + f"#{checksum:02x}".encode("ascii")
        if split_at is None:
            self.connection.sendall(frame)
        else:
            self.connection.sendall(frame[:split_at])
            time.sleep(0.1)
            self.connection.sendall(frame[split_at:])

    def receive(self, *, acknowledge=True):
        while True:
            marker = self._recv_exact(1)
            if marker in (b"+", b"-"):
                continue
            if marker != b"$":
                continue

            encoded = bytearray()
            while True:
                value = self._recv_exact(1)
                if value == b"#":
                    break
                encoded.extend(value)
            received = self._recv_exact(2).lower()
            expected = f"{sum(encoded) & 0xff:02x}".encode("ascii")
            if received != expected:
                self.connection.sendall(b"-")
                continue
            if acknowledge and not self.no_ack:
                self.connection.sendall(b"+")
            return bytes(encoded).decode("ascii")

    def request(self, payload, *, split_at=None):
        self.send(payload, split_at=split_at)
        return self.receive()

    def read_target_xml(self):
        chunks = []
        offset = 0
        while True:
            response = self.request(
                f"qXfer:features:read:target.xml:{offset:x},400"
            )
            if not response or response[0] not in ("l", "m"):
                fail(f"target XML returned an invalid RSP chunk: {response!r}")
            chunk = response[1:]
            chunks.append(chunk)
            offset += len(chunk.encode("utf-8"))
            if response[0] == "l":
                break
            if not chunk:
                fail("target XML returned an empty continuation chunk")
        xml = "".join(chunks)
        try:
            root = ET.fromstring(xml)
        except ET.ParseError as error:
            fail(f"target XML is not well formed: {error}")
        architectures = [
            (element.text or "").strip()
            for element in root.iter()
            if element.tag == "architecture"
        ]
        if architectures != ["mcs251"]:
            fail(f"target XML architecture is not mcs251: {architectures!r}")
        features = [element for element in root.iter() if element.tag == "feature"]
        if len(features) != 1 or features[0].attrib.get("name") != \
                "org.gnu.gdb.mcs251.core":
            fail(f"target XML has the wrong MCS-251 feature: {xml!r}")
        registers = [element for element in root.iter() if element.tag == "reg"]
        names = tuple(register.attrib.get("name") for register in registers)
        if names != GDB_REGISTER_NAMES:
            fail(f"target XML register order differs: {names!r}")
        for number, register in enumerate(registers):
            expected_bits = "24" if number == PC_REGISTER else "8"
            expected_type = "code_ptr" if number == PC_REGISTER else "uint8"
            expected = {
                "name": GDB_REGISTER_NAMES[number],
                "bitsize": expected_bits,
                "type": expected_type,
                "regnum": str(number),
            }
            if register.attrib != expected:
                fail(
                    f"target XML register {number} differs: "
                    f"{register.attrib!r} != {expected!r}"
                )
        return xml


def connect_to_sim(port, process):
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read().decode("utf-8", errors="replace")
            fail(
                f"uCsim exited before opening RSP endpoint "
                f"(rc={process.returncode}): {output}"
            )
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.settimeout(3.0)
        try:
            connection.connect(("127.0.0.1", port))
            return connection
        except OSError:
            connection.close()
            time.sleep(0.02)
    fail("uCsim did not open its RSP endpoint")


def parse_ihex(path):
    image = {}
    base = 0
    eof_seen = False
    for line_number, source_line in enumerate(path.read_text().splitlines(), 1):
        line = source_line.strip()
        if not line:
            continue
        if not line.startswith(":"):
            fail(f"{path}:{line_number}: invalid Intel HEX record")
        try:
            record = bytes.fromhex(line[1:])
        except ValueError as error:
            fail(f"{path}:{line_number}: invalid Intel HEX digits: {error}")
        if len(record) < 5 or len(record) != record[0] + 5:
            fail(f"{path}:{line_number}: invalid Intel HEX record length")
        if sum(record) & 0xff:
            fail(f"{path}:{line_number}: invalid Intel HEX checksum")
        count = record[0]
        address = int.from_bytes(record[1:3], "big")
        record_type = record[3]
        payload = record[4:4 + count]
        if record_type == 0x00:
            for offset, value in enumerate(payload):
                absolute = base + address + offset
                previous = image.get(absolute)
                if previous is not None and previous != value:
                    fail(f"{path}:{line_number}: conflicting byte at 0x{absolute:06x}")
                image[absolute] = value
        elif record_type == 0x01:
            if count != 0:
                fail(f"{path}:{line_number}: malformed Intel HEX EOF record")
            eof_seen = True
        elif record_type == 0x02:
            if count != 2:
                fail(f"{path}:{line_number}: malformed segment-address record")
            base = int.from_bytes(payload, "big") << 4
        elif record_type == 0x04:
            if count != 2:
                fail(f"{path}:{line_number}: malformed linear-address record")
            base = int.from_bytes(payload, "big") << 16
        elif record_type not in (0x03, 0x05):
            fail(f"{path}:{line_number}: unsupported Intel HEX record {record_type:#x}")
    if not eof_seen:
        fail(f"{path}: Intel HEX EOF record is missing")
    return image


def build_fixture(
        args, output_dir, symbols, source=None, *, name="ucsim-rsp-smoke",
        code_location=0, gsinit_location=0, stack_segment_location=None,
        address_range=(1, ROM_HIGHEST)):
    if source is None:
        source = args.source
    image = output_dir / f"{name}.hex"
    env = os.environ.copy()
    env["PATH"] = f"{args.sdcc.parent}{os.pathsep}{env.get('PATH', '')}"
    stack_area = (
        [f"-Wl-b SSEG=0x{stack_segment_location:04x}"]
        if stack_segment_location is not None else []
    )
    symbols.run([
        str(args.sdcc), "-mmcs251", "--debug", "--no-xinit-opt",
        "--nostdlib", "--code-loc", f"0x{code_location:06x}",
        *stack_area,
        f"-Wl-b GSINIT0=0x{gsinit_location:06x}",
        f"-I{args.device_include}",
        f"-I{args.device_include / 'mcs51'}",
        f"-L{args.library_dir}", *symbols.RUNTIME_LIBRARIES,
        "-o", str(image), str(source),
    ], env=env)
    cdb = image.with_suffix(".cdb")
    map_file = image.with_suffix(".map")
    if not cdb.exists() or not map_file.exists():
        fail("uCsim RSP fixture did not produce CDB and linker map files")
    cdb_data = symbols.parse_cdb(cdb, source)
    map_data = symbols.parse_map(map_file, cdb_data, args.library_dir)
    main_address = map_data["main_address"]
    if not address_range[0] <= main_address <= address_range[1]:
        fail(
            "uCsim RSP fixture main address escaped its bounded ROM window: "
            f"0x{main_address:06x}"
        )
    return image, main_address, parse_ihex(image)


def build_running_fixture(args, output_dir, symbols):
    source_text = args.source.read_text(encoding="utf-8")
    idle_loop = "    for (;;)\n        ;"
    running_loop = "    for (;;)\n        mcs251_debug_marker++;"
    if source_text.count(idle_loop) != 1:
        fail("debug fixture no longer has the expected idle loop")
    source_dir = output_dir / "running-source"
    source_dir.mkdir(exist_ok=True)
    source = source_dir / args.source.name
    source.write_text(source_text.replace(idle_loop, running_loop), encoding="utf-8")
    fixture_dir = output_dir / "running-fixture"
    fixture_dir.mkdir(exist_ok=True)
    return build_fixture(args, fixture_dir, symbols, source)


def parse_stop(response, expected_signal=5):
    match = STOP_PACKET.fullmatch(response)
    if not match:
        fail(f"RSP response is not a PC stop packet: {response!r}")
    signal = int(match.group("signal"), 16)
    if signal != expected_signal:
        fail(f"RSP stop signal is {signal:#x}, expected {expected_signal:#x}")
    return int(match.group("pc"), 16)


def require_equal(actual, expected, description):
    if actual != expected:
        fail(f"{description}: got {actual!r}, expected {expected!r}")


def exercise(args, image, main_address, image_bytes):
    port = reserve_tcp_port()
    image_arg = image.name if os.name == "nt" else str(image)
    run_cwd = str(image.parent) if os.name == "nt" else None
    process = subprocess.Popen(
        [str(args.s51), "-q", "-d", str(port), "-t", "251", image_arg],
        cwd=run_cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    connection = None
    try:
        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)

        supported = rsp.request("qSupported:multiprocess+")
        for feature in ("PacketSize=", "QStartNoAckMode+", "qXfer:features:read+"):
            if feature not in supported:
                fail(f"uCsim RSP omitted {feature}: {supported!r}")
        if "qFramePc+" not in supported.split(";"):
            fail(f"uCsim RSP omitted the SPX frame query: {supported!r}")
        if "qFramePcEnd+" not in supported.split(";"):
            fail(f"uCsim RSP omitted explicit frame-end semantics: {supported!r}")
        if "qStackByte+" not in supported.split(";"):
            fail(f"uCsim RSP omitted the read-only SPX byte query: {supported!r}")
        packet_size = re.search(r"(?:^|;)PacketSize=([0-9a-fA-F]+)(?:;|$)", supported)
        if packet_size is None:
            fail(f"uCsim RSP returned malformed PacketSize: {supported!r}")
        require_equal(
            int(packet_size.group(1), 16), RSP_PACKET_SIZE,
            "advertised RSP packet size",
        )
        require_equal(
            rsp.request("qXfer:features:read:target.xml:0,0"), "E01",
            "zero-sized target XML chunk rejection",
        )
        rsp.read_target_xml()
        require_equal(rsp.request("?"), "S05", "initial stop reply")
        initial_registers = rsp.request("g", split_at=1)
        require_equal(
            register_from_packet(initial_registers, PC_REGISTER), 0,
            "fragmented initial register request PC",
        )
        for number in (32, 36, 37):
            require_equal(
                register_from_packet(initial_registers, number), 0,
                f"initial reserved {GDB_REGISTER_NAMES[number]}",
            )
        require_equal(rsp.request(PC_READ_REQUEST), "000000", "initial PC read")

        require_equal(rsp.request(f"P{PC_REGISTER:x}=123456"), "OK", "24-bit PC write")
        require_equal(rsp.request(PC_READ_REQUEST), "123456", "24-bit PC readback")
        rsp.send(f"P{PC_REGISTER:x}=654321", checksum_delta=1)
        require_equal(rsp._recv_exact(1), b"-", "bad-checksum rejection")
        require_equal(
            rsp.request(PC_READ_REQUEST), "123456", "bad-checksum state preservation"
        )

        boundary = "q" + "C" * (RSP_PACKET_SIZE - 1)
        require_equal(rsp.request(boundary), "", "maximum-sized packet acceptance")
        require_equal(
            rsp.request(PC_READ_REQUEST), "123456", "recovery after maximum-sized packet"
        )
        oversized = "q" + "A" * RSP_PACKET_SIZE
        rsp.send(oversized, split_at=1024)
        require_equal(rsp._recv_exact(1), b"-", "fragmented oversized-packet rejection")
        require_equal(
            rsp.request(PC_READ_REQUEST), "123456",
            "recovery after fragmented oversized packet",
        )
        rsp.send("q" + "B" * RSP_PACKET_SIZE)
        require_equal(rsp._recv_exact(1), b"-", "single-write oversized-packet rejection")
        require_equal(
            rsp.request(PC_READ_REQUEST), "123456",
            "recovery after single-write oversized packet",
        )

        register_values = {
            0: 0x12,
            10: 0x34,
            11: 0x56,
            33: 0x78,
            34: 0x9a,
            35: 0xbc,
            38: 0xde,
            39: 0xf0,
            40: 0x20,
            41: 0x22,
            PC_REGISTER: 0x123456,
        }
        for number, value in register_values.items():
            width = GDB_REGISTER_WIDTHS[number]
            encoded = f"{value:0{width * 2}x}"
            require_equal(
                rsp.request(f"P{number:x}={encoded}"), "OK",
                f"register {GDB_REGISTER_NAMES[number]} write",
            )
            require_equal(
                rsp.request(f"p{number:x}"), encoded,
                f"register {GDB_REGISTER_NAMES[number]} readback",
            )
        for number in (32, 36, 37):
            require_equal(
                rsp.request(f"p{number:x}"), "00",
                f"reserved {GDB_REGISTER_NAMES[number]} reads zero",
            )
            require_equal(
                rsp.request(f"P{number:x}=01"), "E01",
                f"reserved {GDB_REGISTER_NAMES[number]} rejects nonzero",
            )
        require_equal(
            rsp.request("P29=01"), "E01",
            "PSW1 reserved bit rejects nonzero",
        )

        register_packet = make_register_packet(register_values)
        current_packet = rsp.request("g")
        for number, value in register_values.items():
            require_equal(
                register_from_packet(current_packet, number), value,
                f"full read includes {GDB_REGISTER_NAMES[number]}",
            )
        require_equal(rsp.request("G000000"), "E01", "short register write rejection")
        invalid_values = dict(register_values)
        invalid_values[0] = 0xaa
        invalid_values[32] = 1
        require_equal(
            rsp.request("G" + make_register_packet(invalid_values)), "E01",
            "reserved-byte full register rejection",
        )
        require_equal(
            rsp.request("p0"), "12",
            "rejected full register write preserves earlier registers",
        )
        require_equal(
            rsp.request(PC_READ_REQUEST), "123456",
            "rejected full register write preserves PC",
        )
        conflicting_psw = dict(register_values)
        conflicting_psw[40] = 0x08
        conflicting_psw[41] = 0x22
        require_equal(
            rsp.request("G" + make_register_packet(conflicting_psw)), "E01",
            "conflicting PSW aliases rejected",
        )
        inconsistent_parity = dict(register_values)
        inconsistent_parity[11] = 0x01
        inconsistent_parity[40] = 0x20
        require_equal(
            rsp.request("G" + make_register_packet(inconsistent_parity)), "E01",
            "inconsistent ACC parity rejected",
        )
        require_equal(
            rsp.request("G" + register_packet), "OK",
            "full register write",
        )
        require_equal(rsp.request("g"), register_packet, "full register write readback")
        banked_values = dict(register_values)
        banked_values[0] = 0xa5
        banked_values[40] = 0x28
        banked_values[41] = 0x2a
        banked_packet = make_register_packet(banked_values)
        require_equal(
            rsp.request("G" + banked_packet), "OK",
            "bank-selecting full register write",
        )
        require_equal(
            rsp.request("g"), banked_packet,
            "bank-selected full register write readback",
        )
        require_equal(
            rsp.request("G" + ZERO_REGISTER_PACKET), "OK",
            "full register zero write",
        )
        require_equal(rsp.request("g"), ZERO_REGISTER_PACKET, "zero register readback")

        main_hex = f"{main_address:x}"
        require_equal(
            rsp.request(f"Z0,{main_hex},1"), "OK", "main fetch breakpoint"
        )
        stop_pc = parse_stop(rsp.request("c"))
        require_equal(stop_pc, main_address, "continue breakpoint PC")
        require_equal(rsp.request(PC_READ_REQUEST), f"{main_address:06x}", "stop PC read")

        frame_pc = rsp.request("qFramePc:0")
        if not re.fullmatch(r"[0-9a-fA-F]{6}", frame_pc):
            fail(f"SPX frame query returned an invalid PC: {frame_pc!r}")
        require_equal(
            rsp.request("qStackByte:0"),
            f"{(int(frame_pc, 16) >> 16) & 0xff:02x}",
            "SPX stack byte read",
        )
        spx = (int(rsp.request("p26"), 16) << 8) | int(rsp.request("p27"), 16)
        if spx < 2:
            fail(f"main ECALL frame has an invalid SPX: 0x{spx:04x}")
        code_stack_address = spx - 2
        if any(address not in image_bytes for address in range(code_stack_address, spx + 1)):
            fail(
                "frame-isolation fixture must load CODE bytes at the same numeric "
                f"SPX addresses: 0x{code_stack_address:04x}..0x{spx:04x}"
            )
        aliased_code = rsp.request(f"m{code_stack_address:x},3")
        frame_memory_order = int(frame_pc, 16).to_bytes(3, "big")[::-1].hex()
        if aliased_code == frame_memory_order:
            fail("CODE alias unexpectedly matches the SPX return-frame bytes")
        require_equal(rsp.request("qFramePc:10000"), "E01", "frame offset bound")
        require_equal(rsp.request("qFramePc:xyz"), "E01", "malformed frame query")
        require_equal(rsp.request("qFramePc:+0"), "E01", "signed frame offset")
        require_equal(rsp.request("qFramePc: 0"), "E01", "spaced frame offset")
        require_equal(rsp.request("qFramePc:"), "E01", "empty frame offset")
        require_equal(rsp.request("qStackByte:10000"), "E01", "stack byte offset bound")
        require_equal(rsp.request("qStackByte:xyz"), "E01", "malformed stack byte query")
        require_equal(rsp.request("qStackByte:+0"), "E01", "signed stack byte offset")
        require_equal(rsp.request("qStackByte:"), "E01", "empty stack byte offset")
        require_equal(
            rsp.request(f"qStackByte:{spx + 1:x}"), "E01", "stack byte before SPX"
        )
        require_equal(
            rsp.request(f"qFramePc:{spx - 1:x}"), "E02", "SPX stack end"
        )

        step_pc = parse_stop(rsp.request("s"))
        if step_pc == main_address:
            fail("single-step did not advance past the breakpoint")
        require_equal(rsp.request(f"z0,{main_hex},1"), "OK", "clear main breakpoint")

        require_equal(rsp.request(f"P{PC_REGISTER:x}=000000"), "OK", "reset PC before second run")
        step_hex = f"{step_pc:x}"
        require_equal(
            rsp.request(f"Z0,{step_hex},1"), "OK", "continuation breakpoint"
        )
        second_stop = parse_stop(rsp.request("c"))
        require_equal(second_stop, step_pc, "second continue breakpoint PC")
        require_equal(rsp.request(f"z0,{step_hex},1"), "OK", "clear continuation")

        expected_start = []
        for address in range(4):
            if address not in image_bytes:
                fail(f"fixture has no CODE byte at 0x{address:06x}")
            expected_start.append(image_bytes[address])
        require_equal(
            rsp.request("m0,4"), bytes(expected_start).hex(),
            "CODE memory bytes at reset",
        )
        if main_address not in image_bytes:
            fail(f"fixture has no CODE byte at main 0x{main_address:06x}")
        require_equal(
            rsp.request(f"m{main_hex},1"), f"{image_bytes[main_address]:02x}",
            "CODE memory byte at main",
        )
        large_read = rsp.request("m0,200")
        if len(large_read) != 0x400 or not re.fullmatch(r"[0-9a-fA-F]+", large_read):
            fail(
                "large CODE memory reply is truncated or malformed: "
                f"length={len(large_read)}"
            )
        require_equal(rsp.request("m20000,1"), "E01", "CODE range rejection")
        require_equal(rsp.request("p2b"), "E01", "unsupported register")
        require_equal(rsp.request(f"Z1,{main_hex},1"), "E01", "unsupported breakpoint")
        require_equal(rsp.request("M0,1:00"), "E01", "write memory rejection")

        require_equal(
            rsp.request(f"Z0,{main_hex},1"), "OK", "owner breakpoint setup"
        )
        peer_connection = connect_to_sim(port, process)
        try:
            peer = RspConnection(peer_connection)
            require_equal(
                peer.request(f"Z0,{main_hex},1"), "OK",
                "peer observes existing breakpoint",
            )
            require_equal(
                peer.request(f"z0,{main_hex},1"), "OK",
                "peer release of foreign breakpoint",
            )
        finally:
            peer_connection.close()
        require_equal(rsp.request(f"P{PC_REGISTER:x}=000000"), "OK", "reset before owner check")
        require_equal(
            parse_stop(rsp.request("c")), main_address,
            "foreign session preserved owner breakpoint",
        )
        require_equal(
            rsp.request(f"z0,{main_hex},1"), "OK", "owner breakpoint clear"
        )
        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={step_pc:06x}"), "OK",
            "restore PC before ACK-mode checks",
        )

        rsp.send("g")
        first_reply = rsp.receive(acknowledge=False)
        connection.sendall(b"-")
        require_equal(
            rsp.receive(acknowledge=False), first_reply,
            "negative-ACK response retransmission",
        )
        connection.sendall(b"+")

        require_equal(rsp.request("QStartNoAckMode"), "OK", "no-ack negotiation")
        rsp.no_ack = True
        require_equal(
            register_from_packet(rsp.request("g"), PC_REGISTER), step_pc,
            "no-ack PC read",
        )
        require_equal(
            rsp.request(f"Z0,{main_hex},1"), "OK", "disconnect-owned breakpoint"
        )
        connection.close()
        connection = None
        time.sleep(0.05)

        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)
        require_equal(rsp.request(f"P{PC_REGISTER:x}=000000"), "OK", "post-disconnect reset")
        require_equal(
            rsp.request(f"Z0,{step_hex},1"), "OK", "post-disconnect sentinel"
        )
        require_equal(
            parse_stop(rsp.request("c")), step_pc,
            "disconnect removed the prior session breakpoint",
        )
        require_equal(
            rsp.request(f"z0,{step_hex},1"), "OK", "post-disconnect sentinel clear"
        )
        require_equal(
            rsp.request(f"Z0,{main_hex},1"), "OK", "detach-owned breakpoint"
        )
        require_equal(rsp.request("D"), "OK", "detach with owned breakpoint")
        connection.close()
        connection = None
        return main_address, step_pc
    finally:
        if connection is not None:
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


def exercise_running_lifecycle(args, image, main_address):
    port = reserve_tcp_port()
    image_arg = image.name if os.name == "nt" else str(image)
    run_cwd = str(image.parent) if os.name == "nt" else None
    process = subprocess.Popen(
        [str(args.s51), "-q", "-d", str(port), "-t", "251", image_arg],
        cwd=run_cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    connection = None
    try:
        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)
        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={main_address:06x}"), "OK",
            "running-disconnect initial PC",
        )
        step_pc = parse_stop(rsp.request("s"))
        if step_pc == main_address:
            fail("running-disconnect fixture did not advance from main")

        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={main_address:06x}"), "OK",
            "Ctrl-C initial PC",
        )
        rsp.send("c")
        require_equal(rsp._recv_exact(1), b"+", "Ctrl-C continue ACK")
        time.sleep(0.02)
        connection.sendall(b"\x03")
        interrupt_pc = parse_stop(rsp.receive(), expected_signal=2)
        if interrupt_pc == main_address:
            fail("Ctrl-C did not observe the running fixture advance")
        require_equal(
            rsp.request(PC_READ_REQUEST), f"{interrupt_pc:06x}",
            "Ctrl-C stopped PC readback",
        )
        connection.sendall(b"\x03")
        time.sleep(0.02)
        require_equal(
            rsp.request(PC_READ_REQUEST), f"{interrupt_pc:06x}",
            "idle Ctrl-C ignored without unsolicited stop",
        )
        resumed_pc = parse_stop(rsp.request("s"))
        if resumed_pc == interrupt_pc:
            fail("single-step did not resume after Ctrl-C")

        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={main_address:06x}"), "OK",
            "running-disconnect PC reset after Ctrl-C",
        )
        require_equal(
            rsp.request(f"Z0,{main_address:x},1"), "OK",
            "running-disconnect owned breakpoint",
        )
        rsp.send("c")
        require_equal(
            rsp._recv_exact(1), b"+", "running-disconnect continue ACK"
        )
        connection.close()
        connection = None

        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)
        deadline = time.monotonic() + 2.0
        while True:
            response = rsp.request("s")
            if response != "E01":
                parse_stop(response)
                break
            if time.monotonic() >= deadline:
                fail("running disconnect did not stop the target within two seconds")
            time.sleep(0.02)
        require_equal(
            rsp.request(f"P{PC_REGISTER:x}=000000"), "OK",
            "post-running-disconnect reset",
        )
        require_equal(
            rsp.request(f"Z0,{step_pc:x},1"), "OK",
            "post-running-disconnect sentinel",
        )
        require_equal(
            parse_stop(rsp.request("c")), step_pc,
            "running disconnect removed the prior session breakpoint",
        )
        require_equal(
            rsp.request(f"z0,{step_pc:x},1"), "OK",
            "post-running-disconnect sentinel clear",
        )

        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={main_address:06x}"), "OK",
            "pre-detach running PC",
        )
        require_equal(
            rsp.request(f"Z0,{step_pc:x},1"), "OK",
            "pre-detach owned breakpoint",
        )
        require_equal(rsp.request("D"), "OK", "detach resumes target")
        connection.close()
        connection = None
        time.sleep(0.1)

        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)
        detached_pc = int(rsp.request(PC_READ_REQUEST), 16)
        if detached_pc == main_address:
            fail("detach left the target halted at its original PC")
        if detached_pc == step_pc:
            fail("detach left its owned breakpoint active")
        require_equal(
            rsp.request("c"), "E01", "detached target remains running"
        )
        require_equal(rsp.request("D"), "OK", "running target detach")
        connection.close()
        connection = None
        return step_pc
    finally:
        if connection is not None:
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


def exercise_physical_code(args, image, main_address, image_bytes):
    outside = [
        address for address in image_bytes
        if not PHYSICAL_ROM_LOWEST <= address <= PHYSICAL_ROM_HIGHEST
    ]
    if outside:
        fail(
            "high fixture emitted CODE outside the physical window: "
            f"0x{min(outside):06x}"
        )
    port = reserve_tcp_port()
    image_arg = image.name if os.name == "nt" else str(image)
    run_cwd = str(image.parent) if os.name == "nt" else None
    process = subprocess.Popen(
        [str(args.s51), "-q", "-d", str(port), "-t", "251", image_arg],
        cwd=run_cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    connection = None
    try:
        connection = connect_to_sim(port, process)
        rsp = RspConnection(connection)
        rsp.read_target_xml()
        require_equal(rsp.request("?"), "S05", "physical CODE initial stop")
        require_equal(
            rsp.request(f"P{PC_REGISTER:x}={PHYSICAL_RESET:06x}"), "OK",
            "physical reset-vector PC write",
        )
        require_equal(
            rsp.request(PC_READ_REQUEST), f"{PHYSICAL_RESET:06x}",
            "physical reset-vector PC readback",
        )

        for address in (PHYSICAL_RESET, main_address):
            if address not in image_bytes:
                fail(f"high fixture has no CODE byte at 0x{address:06x}")
            expected = f"{image_bytes[address]:02x}"
            require_equal(
                rsp.request(f"m{address:x},1"), expected,
                f"physical CODE byte at 0x{address:06x}",
            )
            alias = address - PHYSICAL_ROM_LOWEST
            require_equal(
                rsp.request(f"m{alias:x},1"), expected,
                f"low compatibility alias for 0x{address:06x}",
            )

        require_equal(
            rsp.request("m20000,1"), "E01", "low/high CODE gap rejection",
        )
        require_equal(
            rsp.request("mfdffff,1"), "E01", "physical CODE underflow rejection",
        )

        main_hex = f"{main_address:x}"
        main_alias_hex = f"{main_address - PHYSICAL_ROM_LOWEST:x}"
        require_equal(
            rsp.request(f"Z0,{main_hex},1"), "OK",
            "physical main fetch breakpoint",
        )
        require_equal(
            rsp.request(f"Z0,{main_alias_hex},1"), "OK",
            "low-alias fetch breakpoint",
        )
        require_equal(
            rsp.request(f"z0,{main_alias_hex},1"), "OK",
            "low-alias breakpoint cleanup",
        )
        stop_pc = parse_stop(rsp.request("c"))
        require_equal(stop_pc, main_address, "physical continue breakpoint PC")
        step_pc = parse_stop(rsp.request("s"))
        if not PHYSICAL_ROM_LOWEST <= step_pc <= PHYSICAL_ROM_HIGHEST:
            fail(f"physical CODE single-step escaped its window: 0x{step_pc:06x}")
        if step_pc == main_address:
            fail("physical CODE single-step did not advance")
        require_equal(
            rsp.request(f"z0,{main_hex},1"), "OK",
            "physical main breakpoint cleanup",
        )
        require_equal(rsp.request("D"), "OK", "physical CODE detach")
        connection.close()
        connection = None
        return main_address, step_pc
    finally:
        if connection is not None:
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
    for path in (args.sdcc, args.s51, args.source, args.device_include, args.library_dir):
        if not path.exists():
            parser.error(f"required path does not exist: {path}")

    symbols = load_debug_symbols_module()
    missing = [
        name for name in symbols.RUNTIME_LIBRARIES
        if not (args.library_dir / name).is_file()
    ]
    if missing:
        parser.error("--library-dir is missing required runtime libraries: " + ", ".join(missing))

    workspace = (
        nullcontext(args.work_dir.resolve())
        if args.work_dir else tempfile.TemporaryDirectory(prefix="sdcc-mcs251-rsp.")
    )
    with workspace as temporary:
        root = Path(temporary)
        root.mkdir(parents=True, exist_ok=True)
        image, main_address, image_bytes = build_fixture(
            args, root, symbols, code_location=0x0100,
            stack_segment_location=0x0100,
        )
        running_image, running_main, _ = build_running_fixture(args, root, symbols)
        physical_dir = root / "physical-code-fixture"
        physical_dir.mkdir(exist_ok=True)
        physical_image, physical_main, physical_bytes = build_fixture(
            args, physical_dir, symbols, name="ucsim-rsp-physical-code",
            code_location=PHYSICAL_RESET,
            gsinit_location=PHYSICAL_ROM_LOWEST,
            address_range=(PHYSICAL_ROM_LOWEST, PHYSICAL_ROM_HIGHEST),
        )
        first = exercise(args, image, main_address, image_bytes)
        second = exercise(args, image, main_address, image_bytes)
        if first != second:
            fail(f"repeated RSP sessions changed stop addresses: {first!r} vs {second!r}")
        running_first = exercise_running_lifecycle(args, running_image, running_main)
        running_second = exercise_running_lifecycle(args, running_image, running_main)
        if running_first != running_second:
            fail(
                "repeated running lifecycle checks changed step addresses: "
                f"{running_first:#x} vs {running_second:#x}"
            )
        physical_first = exercise_physical_code(
            args, physical_image, physical_main, physical_bytes
        )
        physical_second = exercise_physical_code(
            args, physical_image, physical_main, physical_bytes
        )
        if physical_first != physical_second:
            fail(
                "repeated physical CODE checks changed stop addresses: "
                f"{physical_first!r} vs {physical_second!r}"
            )
        print(
            "MCS251 uCsim RSP PASS: "
            f"pc=24 main=0x{main_address:06x} "
            f"step=0x{first[1]:06x} physical=0x{physical_main:06x} "
            "interrupt=stable lifecycle=stable repeated=stable"
        )


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(f"check-ucsim-gdb: FAIL: {error}")
