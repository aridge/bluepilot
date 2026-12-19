import unittest

from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.mute import AutoMuteController, jbv1_mute_allowed


def _cfg(**kw) -> V1G2Config:
  base = dict(
    enabled=True, jbv1_proxy=True, block_jbv1_mute=True, ble_address="", stale_timeout_s=2.0,
    auto_mute=True, mute_offset_kph=5.0, mute_hysteresis_kph=3.0, mute_fallback_kph=0.0,
    speed_drop=True, speed_drop_offset_kph=-8.0, speed_drop_hold_s=25.0, speed_drop_cooldown_s=8.0,
    speed_drop_max_decel=-1.2, band_ka=True, band_laser=True, band_k=False, band_x=False,
    min_bars_ka=3, min_bars_laser=2, min_bars_k=4, min_bars_x=4,
    zero_volume_speed_kph=19.3,
  )
  base.update(kw)
  return V1G2Config(**base)


class TestAutoMute(unittest.TestCase):
  def test_mute_below_limit_plus_offset(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_offset_kph=5.0, mute_hysteresis_kph=2.0)
    # limit 100 kph -> threshold 105 kph ~= 29.17 m/s
    v_thresh = 105 / 3.6
    self.assertEqual(ctrl.update(cfg, v_thresh - 1.0, 100.0, now=0.0), "mute_on")
    self.assertTrue(ctrl.bp_wants_mute)
    self.assertIsNone(ctrl.update(cfg, v_thresh - 1.0, 100.0, now=1.0))
    self.assertEqual(ctrl.update(cfg, v_thresh + 10.0, 100.0, now=3.0), "mute_off")

  def test_fallback_threshold(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_fallback_kph=40.0)
    self.assertEqual(ctrl.update(cfg, 10.0, None, now=0.0), "mute_on")

  def test_jbv1_mute_blocked_when_bp_owns(self):
    cfg = _cfg(block_jbv1_mute=True, auto_mute=True)
    self.assertFalse(jbv1_mute_allowed(cfg, "mute_on"))
    cfg2 = _cfg(block_jbv1_mute=False)
    self.assertTrue(jbv1_mute_allowed(cfg2, "mute_on"))