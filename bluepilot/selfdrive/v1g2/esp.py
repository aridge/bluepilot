"""Valentine One Extended Serial Protocol (ESP) v3.015 framing and commands."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

SOF = 0xAA
EOF = 0xAB
# Device IDs per ESP v3.015 (DI = 0xD0 + dest_id, OI = 0xE0 + src_id)
DEFAULT_V1_DEVICE_ID = 0x0A  # V1 with checksum
DEFAULT_CLIENT_DEVICE_ID = 0x06  # V1CONNECTION (AndroidESPLibrary2 DeviceId)

# Packet identifiers (decimal IDs from the ESP specification)
PI_INF_DISPLAY_DATA = 0x31
PI_REQ_TURN_OFF_MAIN_DISPLAY = 0x32
PI_REQ_TURN_ON_MAIN_DISPLAY = 0x33
PI_REQ_MUTE_ON = 0x34
PI_REQ_MUTE_OFF = 0x35
PI_REQ_START_ALERT_DATA = 0x41
PI_REQ_STOP_ALERT_DATA = 0x42
PI_RESP_ALERT_DATA = 0x43
PI_REQ_CURRENT_VOLUME = 0x37
PI_RESP_CURRENT_VOLUME = 0x38
PI_REQ_WRITE_VOLUME = 0x39
WRITE_VOLUME_AUX_NO_EEPROM = 0x00


class EspChecksumMode(IntEnum):
  unknown = 0
  checksum = 1
  no_checksum = 2


@dataclass(frozen=True)
class EspPacket:
  dest_id: int
  src_id: int
  packet_id: int
  payload: bytes
  checksum_mode: EspChecksumMode


def checksum_byte(parts: list[int]) -> int:
  return sum(parts) & 0xFF


def build_packet(
  packet_id: int,
  payload: bytes = b"",
  *,
  checksum: bool = True,
  dest_id: int = DEFAULT_V1_DEVICE_ID,
  src_id: int = DEFAULT_CLIENT_DEVICE_ID,
) -> bytes:
  di = 0xD0 + dest_id
  oi = 0xE0 + src_id
  if checksum:
    pl = len(payload) + 1
    header = [SOF, di, oi, packet_id, pl]
    body = header + list(payload)
    cs = checksum_byte(body)
    return bytes(body + [cs, EOF])
  pl = len(payload)
  return bytes([SOF, di, oi, packet_id, pl, *payload, EOF])


def encode_mute_on() -> bytes:
  return build_packet(PI_REQ_MUTE_ON)


def encode_mute_off() -> bytes:
  return build_packet(PI_REQ_MUTE_OFF)


def encode_start_alert_data() -> bytes:
  return build_packet(PI_REQ_START_ALERT_DATA)


def encode_stop_alert_data() -> bytes:
  return build_packet(PI_REQ_STOP_ALERT_DATA)


def encode_turn_off_main_display() -> bytes:
  return build_packet(PI_REQ_TURN_OFF_MAIN_DISPLAY)


def encode_turn_on_main_display() -> bytes:
  return build_packet(PI_REQ_TURN_ON_MAIN_DISPLAY)


def encode_req_current_volume() -> bytes:
  return build_packet(PI_REQ_CURRENT_VOLUME)


def encode_write_volume(main_vol: int, mute_vol: int, aux0: int = WRITE_VOLUME_AUX_NO_EEPROM) -> bytes:
  main_vol = max(0, min(9, int(main_vol)))
  mute_vol = max(0, min(9, int(mute_vol)))
  return build_packet(PI_REQ_WRITE_VOLUME, bytes([main_vol, mute_vol, aux0 & 0xFF]))


def parse_resp_current_volume(payload: bytes) -> tuple[int, int] | None:
  if len(payload) < 2:
    return None
  return int(payload[0]), int(payload[1])


def detect_checksum_mode(src_id: int) -> EspChecksumMode:
  if src_id == 0xA:
    return EspChecksumMode.checksum
  if src_id == 0x9:
    return EspChecksumMode.no_checksum
  return EspChecksumMode.checksum


def try_parse_packet(raw: bytes) -> EspPacket | None:
  if len(raw) < 6 or raw[0] != SOF or raw[-1] != EOF:
    return None
  di, oi, packet_id, pl = raw[1:5]
  if di < 0xD0 or oi < 0xE0:
    return None
  dest_id = di - 0xD0
  src_id = oi - 0xE0
  mode = detect_checksum_mode(src_id)
  if mode == EspChecksumMode.checksum:
    if pl < 1:
      return None
    expected_len = 5 + pl + 1
    if len(raw) != expected_len:
      return None
    payload_with_cs = raw[5:5 + pl]
    if len(payload_with_cs) != pl:
      return None
    payload = payload_with_cs[:-1]
    expected_cs = checksum_byte(list(raw[:5]) + list(payload))
    if expected_cs != payload_with_cs[-1]:
      return None
  else:
    expected_len = 5 + pl + 1
    if len(raw) != expected_len:
      return None
    payload = raw[5:5 + pl]
  return EspPacket(dest_id, src_id, packet_id, payload, mode)


def feed_packets(buffer: bytearray) -> list[EspPacket]:
  """Parse complete ESP packets from a stream buffer (mutates buffer)."""
  out: list[EspPacket] = []
  while True:
    start = buffer.find(bytes([SOF]))
    if start < 0:
      buffer.clear()
      break
    if start > 0:
      del buffer[:start]
    end = buffer.find(bytes([EOF]), 1)
    if end < 0:
      break
    raw = bytes(buffer[: end + 1])
    pkt = try_parse_packet(raw)
    del buffer[: end + 1]
    if pkt is not None:
      out.append(pkt)
  return out