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
  def test_bp_wants_mute_without_command_when_no_alert(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_offset_kph=5.0, mute_hysteresis_kph=2.0)
    v_thresh = 105 / 3.6
    self.assertIsNone(ctrl.update(cfg, v_thresh - 1.0, 100.0, now=0.0))
    self.assertTrue(ctrl.bp_wants_mute)
    for _t in range(1, 5):
      self.assertIsNone(ctrl.update(cfg, v_thresh - 1.0, 100.0, now=float(_t)))

  def test_mute_on_only_with_active_alert(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_offset_kph=5.0, mute_hysteresis_kph=2.0)
    v_thresh = 105 / 3.6
    ctrl.update(cfg, v_thresh - 1.0, 100.0, now=0.0)
    self.assertEqual(
      ctrl.update(cfg, v_thresh - 1.0, 100.0, has_active_alert=True, v1_soft_muted=False, now=1.0),
      "mute_on",
    )
    self.assertIsNone(
      ctrl.update(cfg, v_thresh - 1.0, 100.0, has_active_alert=True, v1_soft_muted=False, now=2.0),
    )
    self.assertIsNone(
      ctrl.update(cfg, v_thresh - 1.0, 100.0, has_active_alert=True, v1_soft_muted=True, now=3.0),
    )

  def test_mute_off_only_when_unmute_policy_and_v1_muted(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_offset_kph=5.0, mute_hysteresis_kph=2.0)
    v_thresh = 105 / 3.6
    ctrl.update(cfg, v_thresh - 1.0, 100.0, has_active_alert=True, now=0.0)
    ctrl.update(cfg, v_thresh - 1.0, 100.0, has_active_alert=True, v1_soft_muted=True, now=2.0)
    self.assertEqual(
      ctrl.update(cfg, v_thresh + 10.0, 100.0, has_active_alert=False, v1_soft_muted=True, now=4.0),
      "mute_off",
    )
    self.assertFalse(ctrl.bp_wants_mute)
    self.assertIsNone(
      ctrl.update(cfg, v_thresh + 10.0, 100.0, has_active_alert=False, v1_soft_muted=False, now=6.0),
    )

  def test_fallback_threshold_sets_bp_wants_mute(self):
    ctrl = AutoMuteController()
    cfg = _cfg(mute_fallback_kph=40.0)
    self.assertIsNone(ctrl.update(cfg, 10.0, None, now=0.0))
    self.assertTrue(ctrl.bp_wants_mute)
    self.assertEqual(ctrl.update(cfg, 10.0, None, has_active_alert=True, now=1.0), "mute_on")

  def test_jbv1_mute_blocked_when_bp_owns(self):
    cfg = _cfg(block_jbv1_mute=True, auto_mute=True)
    self.assertFalse(jbv1_mute_allowed(cfg, "mute_on"))
    cfg2 = _cfg(block_jbv1_mute=False)
    self.assertTrue(jbv1_mute_allowed(cfg2, "mute_on"))