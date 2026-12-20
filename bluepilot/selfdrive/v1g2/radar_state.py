"""Aggregate V1G2 ESP packets into one cereal-friendly state."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from openpilot.bluepilot.selfdrive.v1g2.alert_data import RespAlertData, parse_resp_alert_data
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.display_data import InfDisplayData, parse_inf_display_data
from openpilot.bluepilot.selfdrive.v1g2.esp import (
  EspPacket,
  PI_INF_DISPLAY_DATA,
  PI_RESP_ALERT_DATA,
  PI_RESP_CURRENT_VOLUME,
  parse_resp_current_volume,
)
from openpilot.bluepilot.selfdrive.v1g2.mute import AutoMuteController
from openpilot.bluepilot.selfdrive.v1g2.speed_drop import RadarSnapshot, SpeedDropController
from openpilot.bluepilot.selfdrive.v1g2.volume import ZeroVolumeController


@dataclass
class V1G2Runtime:
  connected: bool = False
  last_rx_mono: float = 0.0
  display: InfDisplayData | None = None
  alerts: list[RespAlertData] = field(default_factory=list)
  last_alert_table_mono: float = 0.0
  pending_alert_count: int = 0
  v1_soft_muted: bool = False


class V1G2Aggregator:
  def __init__(self, params=None):
    self.rt = V1G2Runtime()
    self.mute = AutoMuteController()
    self.speed_drop = SpeedDropController()
    self.zero_vol = ZeroVolumeController(params)
    self.speed_drop_active = False

  def ingest(self, packet: EspPacket) -> None:
    self.rt.connected = True
    self.rt.last_rx_mono = time.monotonic()
    if packet.packet_id == PI_INF_DISPLAY_DATA:
      self.rt.display = parse_inf_display_data(packet.payload)
      if self.rt.display is not None:
        self.rt.v1_soft_muted = self.rt.display.soft_mute
    elif packet.packet_id == PI_RESP_ALERT_DATA:
      alert = parse_resp_alert_data(packet.payload)
      if alert is None:
        return
      if alert.alert_count == 0:
        self.rt.alerts = []
        self.rt.last_alert_table_mono = time.monotonic()
        return
      if alert.alert_index == 1:
        self.rt.alerts = [alert]
      elif alert.alert_index > 1:
        self.rt.alerts.append(alert)
      if alert.alert_index == alert.alert_count:
        self.rt.last_alert_table_mono = time.monotonic()
    elif packet.packet_id == PI_RESP_CURRENT_VOLUME:
      vol = parse_resp_current_volume(packet.payload)
      if vol is not None:
        self.zero_vol.ingest_volume_response(vol[0], vol[1])

  def snapshot(self, cfg: V1G2Config) -> RadarSnapshot:
    mono = time.monotonic()
    stale = (mono - self.rt.last_rx_mono) > cfg.stale_timeout_s if self.rt.last_rx_mono else True
    disp = self.rt.display
    return RadarSnapshot(
      connected=self.rt.connected and not stale,
      stale=stale,
      display_signal=disp.signal_strength if disp else 0,
      laser=bool(disp and disp.laser),
      ka=bool(disp and disp.ka),
      k=bool(disp and disp.k),
      x=bool(disp and disp.x),
      alerts=list(self.rt.alerts),
    )

  def tick(self, cfg: V1G2Config, v_ego: float, speed_limit_kph: float | None) -> str | None:
    snap = self.snapshot(cfg)
    self.speed_drop_active = self.speed_drop.update(cfg, snap)
    has_active_alert = bool(snap.alerts or snap.k or snap.ka or snap.x or snap.laser)
    return self.mute.update(
      cfg,
      v_ego,
      speed_limit_kph,
      has_active_alert=has_active_alert,
      v1_soft_muted=self.rt.v1_soft_muted,
    )

  def tick_volume(self, cfg: V1G2Config, v_ego: float, *, connected: bool) -> bytes | None:
    return self.zero_vol.update(cfg, v_ego, connected=connected)

  def clear(self) -> None:
    self.rt = V1G2Runtime()
    self.mute.reset()
    self.speed_drop.reset()
    self.zero_vol.reset()
    self.speed_drop_active = False