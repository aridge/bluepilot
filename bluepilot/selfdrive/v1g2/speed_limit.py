"""Map speed limit resolver values (m/s) to km/h for V1G2 logic."""
from __future__ import annotations

from openpilot.common.constants import CV


def speed_limit_kph_from_sm(sm) -> float | None:
  if not getattr(sm, "valid", {}).get("longitudinalPlanSP", False):
    return None
  sl = sm["longitudinalPlanSP"].speedLimit.resolver
  if sl.speedLimitValid and sl.speedLimit > 0:
    return float(sl.speedLimit) * CV.MS_TO_KPH
  if sl.speedLimitLastValid and sl.speedLimitLast > 0:
    return float(sl.speedLimitLast) * CV.MS_TO_KPH
  return None


def speed_limit_kph_for_plan(sm, speed_limit_ms: float | None = None) -> float | None:
  """Prefer resolver m/s from plannerd; fall back to published longitudinalPlanSP when omitted."""
  if speed_limit_ms is not None and speed_limit_ms > 0:
    return float(speed_limit_ms) * CV.MS_TO_KPH
  return speed_limit_kph_from_sm(sm)