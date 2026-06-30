from __future__ import annotations

import struct
from datetime import UTC, datetime
from typing import Any, NamedTuple

TelemetrySample = dict[str, Any]

POLL_TELEMETRY_FRAME = bytes.fromhex("02 06 06")
OUTPUT_CONTROL_OPCODE = 0x0C


class AckFrame(NamedTuple):
    opcode: int
    status: int


def build_output_enabled_frame(enabled: bool) -> bytes:
    """Build output on/off command frame."""
    state = 0 if enabled else 1
    frame = bytearray((0x06, OUTPUT_CONTROL_OPCODE, state, 0x00, 0x00, 0x00, 0x00))
    frame[-1] = checksum(frame)
    return bytes(frame)


def checksum(data: bytes) -> int:
    return sum(data[1:-1]) & 0xFF


def valid_frame(data: bytes) -> bool:
    if len(data) < 3:
        return False
    if data[0] != len(data) - 1:
        return False
    return checksum(data) == data[-1]


def read_f32(data: bytes, offset: int) -> float:
    return struct.unpack_from("<f", data, offset)[0]


def parse_frame(data: bytes) -> TelemetrySample | None:
    """Parse one charger notification frame."""
    if not valid_frame(data):
        return None
    opcode = data[1]
    if opcode != 0x06 or len(data) != 49:
        return None
    return parse_telemetry(data)


def parse_ack_frame(data: bytes) -> AckFrame | None:
    if not valid_frame(data):
        return None
    if len(data) != 4 or data[0] != 0x03:
        return None
    return AckFrame(opcode=data[1], status=data[2])


def parse_telemetry(data: bytes) -> TelemetrySample:
    input_voltage = read_f32(data, 2)
    input_current = read_f32(data, 6)
    output_voltage = read_f32(data, 22)
    output_current = read_f32(data, 26)
    efficiency = read_f32(data, 34)

    sample: TelemetrySample = {
        "timestamp": datetime.now(UTC).isoformat(),
        "input_voltage": round(input_voltage, 3),
        "input_current": round(input_current, 3),
        "input_power": round(input_voltage * input_current, 3),
        "input_frequency": round(read_f32(data, 10), 3),
        "temperature_1": round(read_f32(data, 14), 3),
        "temperature_2": round(read_f32(data, 18), 3),
        "output_voltage": round(output_voltage, 3),
        "output_current": round(output_current, 3),
        "output_power": round(output_voltage * output_current, 3),
        "current_point": round(read_f32(data, 30), 3),
        "efficiency": round(efficiency, 3),
        "output_enabled": data[38] == 0,
        "accumulated_charge": round(read_f32(data, 39), 6),
        "accumulated_energy": round(read_f32(data, 43), 3),
        "module_number": data[47],
        "raw_output_state": data[38],
    }
    return sample
