#!/usr/bin/env python3
"""Non-critical Valentine One Gen2 daemon. Never faults engagement if absent or crashing."""
from __future__ import annotations

import logging

import openpilot.cereal.messaging as messaging
from openpilot.common.params import Params
from openpilot.common.realtime import Ratekeeper
from openpilot.common.swaglog import cloudlog

from openpilot.bluepilot.selfdrive.v1g2.ble_client import V1BleTransport
from openpilot.bluepilot.selfdrive.v1g2.config import load_config
from openpilot.bluepilot.selfdrive.v1g2.esp import (
  encode_mute_off,
  encode_mute_on,
  encode_start_alert_data,
  feed_packets,
)
from openpilot.bluepilot.selfdrive.v1g2.pairing_store import BLE_ADDRESS_PARAM, clear_saved_v1_address
from openpilot.bluepilot.selfdrive.v1g2.jbv1_proxy import try_start_proxy
from openpilot.bluepilot.selfdrive.v1g2.publish import publish
from openpilot.bluepilot.selfdrive.v1g2.radar_state import V1G2Aggregator
from openpilot.bluepilot.selfdrive.v1g2.volume import ZeroVolumeController

logger = logging.getLogger(__name__)

RK_HZ = 20


def handle_v1g2_ble_connection_edge(
  connected: bool,
  prev_connected: bool,
  zero_vol: ZeroVolumeController,
) -> tuple[bool, bool]:
  """BLE connect/disconnect: request saved volume on rise, reset alerts on drop.

  Returns (clear_started_alerts, new_prev_connected).
  """
  clear_alerts = False
  if connected and not prev_connected:
    zero_vol.on_connected()
  elif not connected:
    clear_alerts = True
    if prev_connected:
      zero_vol.on_ble_drop()
  return clear_alerts, connected


def _speed_limit_kph(sm: messaging.SubMaster) -> float | None:
  if not sm.valid["longitudinalPlanSP"]:
    return None
  sl = sm["longitudinalPlanSP"].speedLimit.resolver
  if sl.speedLimitValid and sl.speedLimit > 0:
    return float(sl.speedLimit)
  if sl.speedLimitLastValid and sl.speedLimitLast > 0:
    return float(sl.speedLimitLast)
  return None


def main() -> None:
  cloudlog.info("v1_radard starting")
  params = Params()
  pm = messaging.PubMaster(["v1G2StateBP"])
  sm = messaging.SubMaster(["carState", "longitudinalPlanSP"], poll="carState")

  agg = V1G2Aggregator()
  buffer = bytearray()
  ble = V1BleTransport()
  ble.configure(
    is_enabled=lambda: params.get_bool("V1G2Enabled"),
    get_address=lambda: params.get(BLE_ADDRESS_PARAM, return_default=True) or "",
    save_address=lambda mac: params.put(BLE_ADDRESS_PARAM, mac),
  )
  ble.start()

  proxy = None
  started_alerts = False
  last_enabled = False
  last_ble_address = params.get(BLE_ADDRESS_PARAM, return_default=True) or ""
  prev_connected = False

  rk = Ratekeeper(RK_HZ, print_delay_threshold=None)
  try:
    while True:
      cfg = load_config(params)
      enabled = cfg.enabled
      ble_address = cfg.ble_address or ""

      if ble_address != last_ble_address:
        last_ble_address = ble_address
        ble.bump_config()
        started_alerts = False
        agg.clear()

      if last_enabled and not enabled:
        if ble.connected:
          vol_restore = agg.zero_vol.disable_restore()
          if vol_restore is not None:
            ble.send(vol_restore)
        ble.bump_config()
        started_alerts = False
        agg.clear()
      last_enabled = enabled

      if not enabled:
        connected = ble.connected
        if not connected and prev_connected:
          agg.zero_vol.on_ble_drop()
        prev_connected = connected
        publish(pm, cfg, agg, ble_connected=False, sm=sm, v_ego=0.0, v_cruise=0.0)
        sm.update(0)
        rk.keep_time()
        continue

      if proxy is None:
        proxy = try_start_proxy(cfg)

      sm.update()

      while True:
        try:
          chunk = ble.rx_queue.get_nowait()
        except Exception:
          break
        buffer.extend(chunk)

      for pkt in feed_packets(buffer):
        agg.ingest(pkt)

      v_ego = sm["carState"].vEgo if sm.valid["carState"] else 0.0
      mute_cmd = agg.tick(cfg, v_ego, _speed_limit_kph(sm))

      connected = ble.connected
      clear_alerts, prev_connected = handle_v1g2_ble_connection_edge(
        connected, prev_connected, agg.zero_vol,
      )
      if clear_alerts:
        started_alerts = False

      if connected and not started_alerts:
        if ble.send(encode_start_alert_data()):
          started_alerts = True

      if connected:
        vol_pkt = agg.tick_volume(cfg, v_ego, connected=True)
        if vol_pkt is not None:
          ble.send(vol_pkt)

      if connected and mute_cmd == "mute_on":
        ble.send(encode_mute_on())
      elif connected and mute_cmd == "mute_off":
        ble.send(encode_mute_off())

      v_cruise = float(sm["carState"].cruiseState.speed) if sm.valid["carState"] else 0.0
      publish(pm, cfg, agg, ble_connected=ble.connected, sm=sm, v_ego=v_ego, v_cruise=v_cruise)
      rk.keep_time()
  except Exception:
    cloudlog.exception("v1_radard fatal")
  finally:
    if agg.zero_vol.zero_vol_active and ble.connected:
      vol_restore = agg.zero_vol.restore_packet()
      if vol_restore is not None:
        ble.send(vol_restore)
    ble.stop()


if __name__ == "__main__":
  main()