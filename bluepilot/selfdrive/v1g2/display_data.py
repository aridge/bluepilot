"""Parse infDisplayData (PI $31)."""
from __future__ import annotations

from dataclasses import dataclass

# bogeyCounterImage1: 7-segment LED bitmask (bits 0..6 = segments a..g; bit 7 = decimal point)
_SEGMENT_DIGITS: dict[int, int] = {
  0x3F: 0,
  0x06: 1,
  0x5B: 2,
  0x4F: 3,
  0x66: 4,
  0x6D: 5,
  0x7D: 6,
  0x07: 7,
  0x7F: 8,
  0x6F: 9,
}

_SEGMENT_MODE_CHARS: dict[int, str] = {
  0x77: "A",
  0x38: "L",
  0x18: "l",
  0x58: "c",
  0x39: "C",
  0x3E: "U",
  0x1C: "u",
  0x1E: "J",
  0x79: "E",
  0x00: "",
}


def decode_bogey_counter_image(byte_val: int) -> tuple[int, str]:
  """Return (bogey_count 0-9, mode_char). Mode/status letters use bogey_count 0."""
  pattern = byte_val & 0x7F
  if pattern in _SEGMENT_DIGITS:
    return _SEGMENT_DIGITS[pattern], ""
  return 0, _SEGMENT_MODE_CHARS.get(pattern, "")


@dataclass
class InfDisplayData:
  bogey_count: int
  mode_char: str
  signal_strength: int  # 0-8 lit bars
  laser: bool
  ka: bool
  k: bool
  x: bool
  muted_indicator: bool
  front: bool
  side: bool
  rear: bool
  soft_mute: bool
  system_active: bool
  display_on: bool


def _count_bars(byte_val: int) -> int:
  return sum(1 for bit in range(8) if (byte_val >> bit) & 1)


def parse_inf_display_data(payload: bytes) -> InfDisplayData | None:
  """Payload is ESP payload without checksum (8 bytes for checksum mode)."""
  if len(payload) < 7:
    return None
  bogey_count, mode_char = decode_bogey_counter_image(payload[0])
  b3 = payload[3]
  aux0 = payload[5]
  return InfDisplayData(
    bogey_count=bogey_count,
    mode_char=mode_char,
    signal_strength=_count_bars(payload[2]),
    laser=bool(b3 & 0x01),
    ka=bool(b3 & 0x02),
    k=bool(b3 & 0x04),
    x=bool(b3 & 0x08),
    muted_indicator=bool(b3 & 0x10),
    front=bool(b3 & 0x20),
    side=bool(b3 & 0x40),
    rear=bool(b3 & 0x80),
    soft_mute=bool(aux0 & 0x01),
    system_active=bool(aux0 & 0x04),
    display_on=bool(aux0 & 0x08),
  )