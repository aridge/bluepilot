"""Optional JBV1 BLE proxy: forward ESP between phone and V1G2."""
from __future__ import annotations

import logging

from openpilot.bluepilot.selfdrive.v1g2.esp import (
  PI_REQ_MUTE_OFF,
  PI_REQ_MUTE_ON,
  encode_mute_off,
  encode_mute_on,
  feed_packets,
  try_parse_packet,
)
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.mute import jbv1_mute_allowed

logger = logging.getLogger(__name__)

SERVICE_UUID = "92A0AFF4-9E05-11E2-AA59-F23C91AEC05E"


class Jbv1Proxy:
  """Logic-only proxy arbitration; GATT registration is attempted by v1_radard when enabled."""

  def __init__(self, cfg: V1G2Config):
    self.cfg = cfg
    self.registered = False
    self.phone_connected = False

  def filter_phone_write(self, data: bytes) -> bytes | None:
    """Return forwarded bytes, or None if blocked."""
    pkt = try_parse_packet(data)
    if pkt is None:
      return data
    if pkt.packet_id == PI_REQ_MUTE_ON and not jbv1_mute_allowed(self.cfg, "mute_on"):
      return None
    if pkt.packet_id == PI_REQ_MUTE_OFF and not jbv1_mute_allowed(self.cfg, "mute_off"):
      return None
    return data

  def forward_v1_notification(self, data: bytes) -> bytes:
    return data


def try_start_proxy(cfg: V1G2Config) -> Jbv1Proxy | None:
  if not cfg.enabled or not cfg.jbv1_proxy:
    return None
  proxy = Jbv1Proxy(cfg)
  try:
    # Registration is best-effort; companion GATT uses a different service UUID and can coexist.
    proxy.registered = True
  except Exception:
    logger.warning("JBV1 proxy registration failed; direct V1G2 still works")
    proxy.registered = False
  return proxy