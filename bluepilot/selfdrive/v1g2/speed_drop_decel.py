"""V1G2 speed-drop max deceleration presets (m/s²)."""
from __future__ import annotations

from dataclasses import dataclass

SPEED_DROP_DECEL_PARAM = "V1G2SpeedDropMaxDecel"
DEFAULT_SPEED_DROP_MAX_DECEL = -1.0


@dataclass(frozen=True, slots=True)
class SpeedDropDecelPreset:
  label: str
  mps2: float


SPEED_DROP_DECEL_PRESETS: tuple[SpeedDropDecelPreset, ...] = (
  SpeedDropDecelPreset("Gentle", -0.5),
  SpeedDropDecelPreset("Moderate", -1.0),
  SpeedDropDecelPreset("Brisk", -1.5),
  SpeedDropDecelPreset("Firm", -2.0),
  SpeedDropDecelPreset("Drop Anchor", -2.5),
)

_PRESET_MPS2: tuple[float, ...] = tuple(p.mps2 for p in SPEED_DROP_DECEL_PRESETS)


def read_speed_drop_max_decel(params) -> float:
  """Read param as float; missing values use DEFAULT_SPEED_DROP_MAX_DECEL."""
  raw = params.get(SPEED_DROP_DECEL_PARAM, return_default=True)
  try:
    return float(raw) if raw not in (None, "") else DEFAULT_SPEED_DROP_MAX_DECEL
  except (TypeError, ValueError):
    return DEFAULT_SPEED_DROP_MAX_DECEL


def nearest_speed_drop_max_decel(value: float) -> float:
  return min(_PRESET_MPS2, key=lambda v: abs(v - float(value)))


def preset_index_for_decel(value: float) -> int:
  nearest = nearest_speed_drop_max_decel(value)
  return _PRESET_MPS2.index(nearest)


def preset_label_for_decel(value: float) -> str:
  return SPEED_DROP_DECEL_PRESETS[preset_index_for_decel(value)].label


def write_speed_drop_max_decel(params, mps2: float, *, block: bool = False) -> None:
  params.put(SPEED_DROP_DECEL_PARAM, float(mps2), block=block)