"""Temporary cruise target from active V1G2 alerts."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from openpilot.common.constants import CV

from openpilot.bluepilot.selfdrive.v1g2.alert_data import RespAlertData, V1Band
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config, kph_to_ms
from opendbc.car.interfaces import ACCEL_MIN

from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import (
  DEFAULT_SPEED_DROP_MAX_DECEL,
  nearest_speed_drop_max_decel,
)
from openpilot.bluepilot.selfdrive.v1g2.speed_limit import speed_limit_kph_for_plan

A_CRUISE_MIN = -0.5


@dataclass
class RadarSnapshot:
  connected: bool
  stale: bool
  display_signal: int
  laser: bool
  ka: bool
  k: bool
  x: bool
  alerts: list[RespAlertData] = field(default_factory=list)


def _band_enabled(cfg: V1G2Config, band: V1Band) -> bool:
  if band == V1Band.ka:
    return cfg.band_ka
  if band == V1Band.laser:
    return cfg.band_laser
  if band == V1Band.k:
    return cfg.band_k
  if band == V1Band.x:
    return cfg.band_x
  return False


def _min_bars(cfg: V1G2Config, band: V1Band) -> int:
  if band == V1Band.ka:
    return cfg.min_bars_ka
  if band == V1Band.laser:
    return cfg.min_bars_laser
  if band == V1Band.k:
    return cfg.min_bars_k
  if band == V1Band.x:
    return cfg.min_bars_x
  return 8


def alert_triggers_drop(cfg: V1G2Config, snap: RadarSnapshot) -> bool:
  if not snap.connected or snap.stale:
    return False
  candidates: list[tuple[int, V1Band]] = []
  for alert in snap.alerts:
    if alert.alert_count == 0:
      continue
    if not _band_enabled(cfg, alert.band):
      continue
    strength = max(alert.front_signal, alert.rear_signal)
    if strength >= _min_bars(cfg, alert.band):
      candidates.append((strength, alert.band))
  if candidates:
    return True
  # Fall back to display flags + bargraph when alert stream is empty but panel shows activity
  for band, active in ((V1Band.ka, snap.ka), (V1Band.laser, snap.laser), (V1Band.k, snap.k), (V1Band.x, snap.x)):
    if active and _band_enabled(cfg, band) and snap.display_signal >= _min_bars(cfg, band):
      return True
  return False


class SpeedDropController:
  def __init__(self):
    self.active = False
    self._hold_until = 0.0
    self._cooldown_until = 0.0

  def reset(self) -> None:
    self.active = False
    self._hold_until = 0.0
    self._cooldown_until = 0.0

  def update(
    self,
    cfg: V1G2Config,
    snap: RadarSnapshot,
    *,
    now: float | None = None,
  ) -> bool:
    mono = now if now is not None else time.monotonic()
    triggered = alert_triggers_drop(cfg, snap) if cfg.speed_drop else False
    if triggered:
      self._hold_until = mono + cfg.speed_drop_hold_s
      self.active = True
    elif self.active and mono < self._hold_until:
      pass
    elif self.active:
      self.active = False
      self._cooldown_until = mono + cfg.speed_drop_cooldown_s

    if not cfg.enabled or not cfg.speed_drop:
      self.reset()
    return self.active and mono >= self._cooldown_until


_MIN_INTERVENE_V_EGO_MS = 0.5


def speed_drop_intervening(
  cfg: V1G2Config,
  sm,
  v_ego: float,
  v_cruise: float,
  *,
  alert_active: bool,
  speed_limit_ms: float | None = None,
) -> bool:
  """True when an alert-driven drop should affect cruise/HUD (not merely armed at a stop)."""
  if not cfg.enabled or not cfg.speed_drop or not alert_active:
    return False
  if v_ego <= _MIN_INTERVENE_V_EGO_MS:
    return False
  if not getattr(sm, "valid", {}).get("carState", False):
    return False
  cs = sm["carState"]
  if not cs.cruiseState.enabled:
    return False
  limit_kph = speed_limit_kph_for_plan(sm, speed_limit_ms)
  if limit_kph is None:
    return False
  target_ms = kph_to_ms(limit_kph + cfg.speed_drop_offset_kph)
  return v_cruise > target_ms


def v1g2_plan_target(
  sm,
  v_ego: float,
  v_cruise: float,
  a_ego: float,
  cfg: V1G2Config | None = None,
  *,
  speed_limit_ms: float | None = None,
) -> tuple[float, float]:
  """Planner hook; fail-open to cruise when radar is off/stale/disabled."""
  if cfg is None:
    from openpilot.common.params import Params
    from openpilot.bluepilot.selfdrive.v1g2.config import load_config
    cfg = load_config(Params())
  if not cfg.enabled or not cfg.speed_drop:
    return v_cruise, a_ego

  if not sm.valid.get("v1G2StateBP", False):
    return v_cruise, a_ego

  state = sm["v1G2StateBP"]
  if not state.connected or state.stale:
    return v_cruise, a_ego

  if not state.speedDropActive:
    return v_cruise, a_ego

  limit_kph = speed_limit_kph_for_plan(sm, speed_limit_ms)
  if limit_kph is None:
    return v_cruise, a_ego

  if not speed_drop_intervening(
    cfg, sm, v_ego, v_cruise, alert_active=True, speed_limit_ms=speed_limit_ms,
  ):
    return v_cruise, a_ego

  target_ms = kph_to_ms(limit_kph + cfg.speed_drop_offset_kph)

  target_ms = min(target_ms, v_cruise)
  if target_ms >= v_cruise:
    return v_cruise, a_ego

  decel = cfg.speed_drop_max_decel
  if decel == 0:
    decel = DEFAULT_SPEED_DROP_MAX_DECEL
  decel = nearest_speed_drop_max_decel(decel)
  a_cap = float(max(ACCEL_MIN, min(A_CRUISE_MIN, decel)))
  if a_ego < a_cap:
    a_target = a_cap
  elif a_ego < 0:
    a_target = a_ego
  else:
    a_target = a_cap
  return target_ms, a_target