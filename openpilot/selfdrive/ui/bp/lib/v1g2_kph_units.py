"""Display helpers for V1G2 params stored in km/h."""
from __future__ import annotations

from dataclasses import dataclass

from openpilot.common.constants import CV
from openpilot.common.params import Params


def v1g2_is_metric(params: Params | None = None) -> bool:
  p = params or Params()
  return p.get_bool("IsMetric")


def v1g2_kph_to_display(kph: float, *, metric: bool) -> int:
  if metric:
    return int(round(kph))
  return int(round(kph * CV.KPH_TO_MPH))


def v1g2_display_to_kph(display: float, *, metric: bool) -> float:
  if metric:
    return float(int(round(display)))
  return round(float(display) * CV.MPH_TO_KPH, 1)


@dataclass(frozen=True)
class V1G2KphRanges:
  min_mph: float
  max_mph: float
  step_mph: float
  min_kph: float
  max_kph: float
  step_kph: float
  allow_off: bool = False


V1G2_RANGES_MUTE_OFFSET = V1G2KphRanges(0, 20, 1, 0, 30, 1)
V1G2_RANGES_MUTE_HYSTERESIS = V1G2KphRanges(0, 15, 1, 0, 20, 1)
V1G2_RANGES_MUTE_FALLBACK = V1G2KphRanges(0, 80, 5, 0, 130, 5)
V1G2_RANGES_SPEED_DROP_OFFSET = V1G2KphRanges(-20, 20, 1, -30, 30, 1)
V1G2_RANGES_ZERO_VOLUME = V1G2KphRanges(0, 50, 1, 0, 80, 1, allow_off=True)