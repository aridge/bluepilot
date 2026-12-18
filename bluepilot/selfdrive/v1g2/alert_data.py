"""Parse respAlertData (PI $43)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class V1Band(IntEnum):
  unknown = 0
  laser = 1
  x = 2
  k = 3
  ka = 4
  ku = 5


class V1Direction(IntEnum):
  unknown = 0
  front = 1
  side = 2
  rear = 3


@dataclass
class RespAlertData:
  alert_index: int
  alert_count: int
  frequency_mhz: int
  front_signal: int
  rear_signal: int
  band: V1Band
  direction: V1Direction
  priority: bool


def _band_from_byte(b: int) -> V1Band:
  if b & 0x01:
    return V1Band.laser
  if b & 0x02:
    return V1Band.ka
  if b & 0x04:
    return V1Band.k
  if b & 0x08:
    return V1Band.x
  if b & 0x10:
    return V1Band.ku
  return V1Band.unknown


def _direction_from_byte(b: int) -> V1Direction:
  if b & 0x20:
    return V1Direction.front
  if b & 0x40:
    return V1Direction.side
  if b & 0x80:
    return V1Direction.rear
  return V1Direction.unknown


def parse_resp_alert_data(payload: bytes) -> RespAlertData | None:
  if len(payload) < 6:
    return None
  alert_index = (payload[0] >> 4) & 0x0F
  alert_count = payload[0] & 0x0F
  frequency_mhz = (payload[1] << 8) | payload[2]
  front_signal = payload[3]
  rear_signal = payload[4]
  band_dir = payload[5]
  priority = bool(payload[6] & 0x01) if len(payload) > 6 else False
  return RespAlertData(
    alert_index=alert_index,
    alert_count=alert_count,
    frequency_mhz=frequency_mhz,
    front_signal=front_signal,
    rear_signal=rear_signal,
    band=_band_from_byte(band_dir),
    direction=_direction_from_byte(band_dir),
    priority=priority,
  )