"""V1G2 param keys and defaults."""
from __future__ import annotations

from dataclasses import dataclass

from openpilot.common.constants import CV

from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import read_speed_drop_max_decel

# Param defaults (stored in km/h unless noted)
DEFAULT_MUTE_OFFSET_KPH = 6.4
DEFAULT_SPEED_DROP_OFFSET_KPH = 4.8
DEFAULT_SPEED_DROP_HOLD_S = 15.0
DEFAULT_SPEED_DROP_MIN_BARS = 2
DEFAULT_ZERO_VOLUME_SPEED_KPH = 19.3


@dataclass
class V1G2Config:
  enabled: bool
  jbv1_proxy: bool
  block_jbv1_mute: bool
  ble_address: str
  stale_timeout_s: float
  auto_mute: bool
  mute_offset_kph: float
  mute_hysteresis_kph: float
  mute_fallback_kph: float
  speed_drop: bool
  speed_drop_offset_kph: float
  speed_drop_hold_s: float
  speed_drop_cooldown_s: float
  speed_drop_max_decel: float
  band_ka: bool
  band_laser: bool
  band_k: bool
  band_x: bool
  min_bars_ka: int
  min_bars_laser: int
  min_bars_k: int
  min_bars_x: int
  zero_volume_speed_kph: float


def load_config(params=None) -> V1G2Config:
  if params is None:
    from openpilot.common.params import Params
    params = Params()
  p = params
  return V1G2Config(
    enabled=p.get_bool("V1G2Enabled"),
    jbv1_proxy=p.get_bool("V1G2Jbv1ProxyEnabled"),
    block_jbv1_mute=p.get_bool("V1G2BlockJbv1Mute"),
    ble_address=p.get("V1G2BleAddress", return_default=True) or "",
    stale_timeout_s=float(p.get("V1G2StaleTimeoutSec") or 2.0),
    auto_mute=p.get_bool("V1G2AutoMuteEnabled"),
    mute_offset_kph=float(p.get("V1G2MuteOffsetKph") or DEFAULT_MUTE_OFFSET_KPH),
    mute_hysteresis_kph=float(p.get("V1G2MuteHysteresisKph") or 3.0),
    mute_fallback_kph=float(p.get("V1G2MuteFallbackKph") or 0.0),
    speed_drop=p.get_bool("V1G2SpeedDropEnabled"),
    speed_drop_offset_kph=float(p.get("V1G2SpeedDropOffsetKph") or DEFAULT_SPEED_DROP_OFFSET_KPH),
    speed_drop_hold_s=float(p.get("V1G2SpeedDropHoldSec") or DEFAULT_SPEED_DROP_HOLD_S),
    speed_drop_cooldown_s=float(p.get("V1G2SpeedDropCooldownSec") or 8.0),
    speed_drop_max_decel=read_speed_drop_max_decel(p),
    band_ka=p.get_bool("V1G2SpeedDropKaEnabled"),
    band_laser=p.get_bool("V1G2SpeedDropLaserEnabled"),
    band_k=p.get_bool("V1G2SpeedDropKEnabled"),
    band_x=p.get_bool("V1G2SpeedDropXEnabled"),
    min_bars_ka=int(p.get("V1G2SpeedDropMinBarsKa") or DEFAULT_SPEED_DROP_MIN_BARS),
    min_bars_laser=int(p.get("V1G2SpeedDropMinBarsLaser") or DEFAULT_SPEED_DROP_MIN_BARS),
    min_bars_k=int(p.get("V1G2SpeedDropMinBarsK") or DEFAULT_SPEED_DROP_MIN_BARS),
    min_bars_x=int(p.get("V1G2SpeedDropMinBarsX") or DEFAULT_SPEED_DROP_MIN_BARS),
    zero_volume_speed_kph=float(p.get("V1G2ZeroVolumeSpeedKph") or DEFAULT_ZERO_VOLUME_SPEED_KPH),
  )


def kph_to_ms(kph: float) -> float:
  return kph * CV.KPH_TO_MS