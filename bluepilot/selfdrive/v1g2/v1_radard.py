#!/usr/bin/env python3
"""Non-critical Valentine One Gen2 daemon. Never faults engagement if absent or crashing."""
from __future__ import annotations

import asyncio
import logging
import threading
import time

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
from openpilot.bluepilot.selfdrive.v1g2.jbv1_proxy import try_start_proxy
from openpilot.bluepilot.selfdrive.v1g2.publish import publish
from openpilot.bluepilot.selfdrive.v1g2.radar_state import V1G2Aggregator

logger = logging.getLogger(__name__)

RK_HZ = 20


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
  ble = V1BleTransport(lambda chunk: buffer.extend(chunk))
  ble_thread: threading.Thread | None = None
  proxy = None
  started_alerts = False

  def _run_ble(address: str) -> None:
    try:
      asyncio.run(ble.run(address))
    except Exception:
      cloudlog.exception("V1 BLE loop ended")

  rk = Ratekeeper(RK_HZ, print_delay_threshold=None)
  try:
    while True:
      cfg = load_config(params)
      if not cfg.enabled:
        agg.clear()
        publish(pm, cfg, agg, ble_connected=False)
        sm.update(0)
        rk.keep_time()
        continue

      if proxy is None:
        proxy = try_start_proxy(cfg)

      if ble_thread is None and cfg.ble_address:
        ble_thread = threading.Thread(target=_run_ble, args=(cfg.ble_address,), daemon=True)
        ble_thread.start()

      sm.update()

      for pkt in feed_packets(buffer):
        agg.ingest(pkt)

      v_ego = sm["carState"].vEgo if sm.valid["carState"] else 0.0
      mute_cmd = agg.tick(cfg, v_ego, _speed_limit_kph(sm))

      if ble.connected:
        if not started_alerts:
          try:
            asyncio.run(ble.write(encode_start_alert_data()))
            started_alerts = True
          except Exception:
            started_alerts = False
        if mute_cmd == "mute_on":
          try:
            asyncio.run(ble.write(encode_mute_on()))
          except Exception:
            pass
        elif mute_cmd == "mute_off":
          try:
            asyncio.run(ble.write(encode_mute_off()))
          except Exception:
            pass

      publish(pm, cfg, agg, ble_connected=ble.connected)
      rk.keep_time()
  except Exception:
    cloudlog.exception("v1_radard fatal")
  finally:
    ble.stop()


if __name__ == "__main__":
  main()