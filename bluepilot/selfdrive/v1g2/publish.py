"""Publish v1G2StateBP cereal."""
from __future__ import annotations

import time

from openpilot.cereal import messaging, custom

from openpilot.bluepilot.selfdrive.v1g2.alert_data import V1Band, V1Direction
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.radar_state import V1G2Aggregator
from openpilot.bluepilot.selfdrive.v1g2.speed_drop import speed_drop_intervening

BandMsg = custom.V1G2StateBP.Band
DirMsg = custom.V1G2StateBP.Direction


def _map_band(band: V1Band) -> int:
  return {
    V1Band.laser: BandMsg.laser,
    V1Band.x: BandMsg.xBand,
    V1Band.k: BandMsg.kBand,
    V1Band.ka: BandMsg.kaBand,
    V1Band.ku: BandMsg.kuBand,
  }.get(band, BandMsg.unknown)


def _map_dir(direction: V1Direction) -> int:
  return {
    V1Direction.front: DirMsg.front,
    V1Direction.side: DirMsg.side,
    V1Direction.rear: DirMsg.rear,
  }.get(direction, DirMsg.unknown)


def publish(
  pm: messaging.PubMaster,
  cfg: V1G2Config,
  agg: V1G2Aggregator,
  *,
  ble_connected: bool,
  sm=None,
  v_ego: float = 0.0,
  v_cruise: float = 0.0,
) -> None:
  msg = messaging.new_message("v1G2StateBP")
  mono = time.monotonic()
  stale = True
  if agg.rt.last_rx_mono:
    stale = (mono - agg.rt.last_rx_mono) > cfg.stale_timeout_s

  st = msg.v1G2StateBP
  st.enabled = cfg.enabled
  st.connected = cfg.enabled and ble_connected and agg.rt.connected and not stale
  st.stale = stale or not agg.rt.connected
  st.bpMuted = agg.mute.bp_wants_mute
  st.v1SoftMuted = agg.rt.v1_soft_muted
  if sm is not None:
    st.speedDropActive = speed_drop_intervening(
      cfg, sm, v_ego, v_cruise, alert_active=agg.speed_drop_active,
    )
  else:
    st.speedDropActive = False
  st.lastRxMono = float(agg.rt.last_rx_mono)

  disp = agg.rt.display
  if disp:
    st.displayValid = True
    st.bogeyCount = disp.bogey_count
    st.displaySignalStrength = disp.signal_strength
    st.laserActive = disp.laser
    st.kaActive = disp.ka
    st.kActive = disp.k
    st.xActive = disp.x
    st.muteIndicator = disp.muted_indicator
    st.alertFront = disp.front
    st.alertSide = disp.side
    st.alertRear = disp.rear
  else:
    st.displayValid = False

  primary = None
  for alert in agg.rt.alerts:
    if alert.priority:
      primary = alert
      break
  if primary is None and agg.rt.alerts:
    primary = max(agg.rt.alerts, key=lambda a: max(a.front_signal, a.rear_signal))

  if primary:
    st.alertValid = True
    st.alertCount = primary.alert_count
    st.alertIndex = primary.alert_index
    st.band = _map_band(primary.band)
    st.direction = _map_dir(primary.direction)
    st.frequencyGhz = primary.frequency_mhz / 1000.0
    st.frontSignal = primary.front_signal
    st.rearSignal = primary.rear_signal
    st.priorityAlert = primary.priority
  else:
    st.alertValid = False

  msg.valid = True
  pm.send("v1G2StateBP", msg)