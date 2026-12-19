import unittest

from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config, kph_to_ms
from openpilot.bluepilot.selfdrive.v1g2.esp import (
  PI_REQ_CURRENT_VOLUME,
  PI_REQ_WRITE_VOLUME,
  encode_req_current_volume,
  parse_resp_current_volume,
)
from openpilot.bluepilot.selfdrive.v1g2.volume import ZeroVolumeController


def _cfg(**kwargs) -> V1G2Config:
  base = dict(
    enabled=True,
    jbv1_proxy=False,
    block_jbv1_mute=True,
    ble_address="",
    stale_timeout_s=2.0,
    auto_mute=False,
    mute_offset_kph=6.4,
    mute_hysteresis_kph=3.0,
    mute_fallback_kph=0.0,
    speed_drop=False,
    speed_drop_offset_kph=4.8,
    speed_drop_hold_s=15.0,
    speed_drop_cooldown_s=8.0,
    speed_drop_max_decel=-1.2,
    band_ka=True,
    band_laser=True,
    band_k=False,
    band_x=False,
    min_bars_ka=2,
    min_bars_laser=2,
    min_bars_k=2,
    min_bars_x=2,
    zero_volume_speed_kph=19.3,
  )
  base.update(kwargs)
  return V1G2Config(**base)


class TestZeroVolumeController(unittest.TestCase):
  def test_requests_current_volume_on_connect(self):
    ctrl = ZeroVolumeController()
    ctrl.on_connected()
    pkt = ctrl.update(_cfg(), 0.0, connected=True, now=100.0)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt[3], PI_REQ_CURRENT_VOLUME)

  def test_no_zero_write_without_saved_nonzero_main(self):
    ctrl = ZeroVolumeController()
    slow = kph_to_ms(10.0)
    t = 100.0
    pkt = ctrl.update(_cfg(), slow, connected=True, now=t)
    self.assertIsNone(pkt)
    self.assertFalse(ctrl.zero_vol_active)

  def test_immediate_zero_write_after_volume_response(self):
    ctrl = ZeroVolumeController()
    cfg = _cfg()
    ctrl.on_connected()
    slow = kph_to_ms(10.0)
    t = 50.0
    ctrl.update(cfg, slow, connected=True, now=t)
    ctrl.ingest_volume_response(5, 1)
    pkt = ctrl.update(cfg, slow, connected=True, now=t)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt[3], PI_REQ_WRITE_VOLUME)

  def test_save_restore_cycle(self):
    ctrl = ZeroVolumeController()
    cfg = _cfg()
    ctrl.ingest_volume_response(5, 3)
    slow = kph_to_ms(10.0)
    fast = kph_to_ms(30.0)
    t = 3.0
    pkt = ctrl.update(cfg, slow, connected=True, now=t)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt[3], PI_REQ_WRITE_VOLUME)
    self.assertTrue(ctrl.zero_vol_active)

    t += 3.0
    restore = ctrl.update(cfg, fast, connected=True, now=t)
    self.assertIsNotNone(restore)
    self.assertEqual(restore[3], PI_REQ_WRITE_VOLUME)
    self.assertFalse(ctrl.zero_vol_active)

  def test_does_not_save_zero_main_from_device(self):
    ctrl = ZeroVolumeController()
    ctrl.ingest_volume_response(0, 0)
    self.assertIsNone(ctrl.saved_main)
    ctrl.ingest_volume_response(4, 2)
    self.assertEqual(ctrl.saved_main, 4)

  def test_disable_restores_when_active(self):
    ctrl = ZeroVolumeController()
    ctrl.ingest_volume_response(6, 1)
    ctrl.zero_vol_active = True
    pkt = ctrl.disable_restore()
    self.assertIsNotNone(pkt)
    self.assertFalse(ctrl.zero_vol_active)

  def test_parse_volume_response(self):
    self.assertEqual(parse_resp_current_volume(bytes([7, 2])), (7, 2))
    self.assertIsNone(parse_resp_current_volume(bytes([9])))


class TestVolumeEspHelpers(unittest.TestCase):
  def test_encode_req_current_volume_roundtrip_id(self):
    pkt = encode_req_current_volume()
    self.assertEqual(pkt[3], PI_REQ_CURRENT_VOLUME)