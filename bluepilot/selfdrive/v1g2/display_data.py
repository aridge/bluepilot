"""Parse infDisplayData (PI $31)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class InfDisplayData:
  bogey_tens: int
  bogey_ones: int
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
  b3 = payload[3]
  aux0 = payload[5]
  return InfDisplayData(
    bogey_tens=(payload[0] >> 4) & 0x0F,
    bogey_ones=payload[0] & 0x0F,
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