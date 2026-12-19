import unittest
from types import SimpleNamespace
from openpilot.bluepilot.selfdrive.v1g2.alert_data import RespAlertData, V1Band, V1Direction
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.speed_drop import RadarSnapshot, SpeedDropController, alert_triggers_drop, v1g2_plan_target


def _cfg(**kw) -> V1G2Config:
  base = dict(
    enabled=True, jbv1_proxy=True, block_jbv1_mute=True, ble_address="", stale_timeout_s=2.0,
    auto_mute=True, mute_offset_kph=5.0, mute_hysteresis_kph=3.0, mute_fallback_kph=0.0,
    speed_drop=True, speed_drop_offset_kph=-8.0, speed_drop_hold_s=10.0, speed_drop_cooldown_s=5.0,
    speed_drop_max_decel=-1.2, band_ka=True, band_laser=True, band_k=False, band_x=False,
    min_bars_ka=3, min_bars_laser=2, min_bars_k=4, min_bars_x=4,
    zero_volume_speed_kph=19.3,
  )
  base.update(kw)
  return V1G2Config(**base)


class TestSpeedDrop(unittest.TestCase):
  def test_trigger_ka_strength(self):
    cfg = _cfg()
    snap = RadarSnapshot(True, False, 0, False, True, False, False, alerts=[
      RespAlertData(1, 1, 34000, 5, 0, V1Band.ka, V1Direction.front, True),
    ])
    self.assertTrue(alert_triggers_drop(cfg, snap))

  def test_hold_and_cooldown(self):
    cfg = _cfg(speed_drop_hold_s=10.0, speed_drop_cooldown_s=5.0)
    ctrl = SpeedDropController()
    snap = RadarSnapshot(True, False, 8, False, True, False, False, alerts=[])
    self.assertTrue(ctrl.update(cfg, snap, now=0.0))
    self.assertTrue(ctrl.update(cfg, RadarSnapshot(True, False, 0, False, False, False, False), now=5.0))
    empty = RadarSnapshot(True, False, 0, False, False, False, False)
    ctrl.update(cfg, empty, now=11.0)
    self.assertFalse(ctrl.active)

  def test_plan_fail_open(self):
    sm = SimpleNamespace(valid={"v1G2StateBP": False}, __getitem__=lambda s, k: None)
    v_cruise = 30.0
    self.assertEqual(v1g2_plan_target(sm, 20.0, v_cruise, 0.0, cfg=_cfg(enabled=False)), (v_cruise, 0.0))

  def test_plan_clamps_downward(self):
    cfg = _cfg(speed_drop_offset_kph=-10.0)
    state = SimpleNamespace(
      connected=True, stale=False, speedDropActive=True,
      displaySignalStrength=5, laserActive=False, kaActive=True, kActive=False, xActive=False,
    )
    plan = SimpleNamespace(speedLimit=SimpleNamespace(
      resolver=SimpleNamespace(speedLimitValid=True, speedLimit=100.0, speedLimitLastValid=False, speedLimitLast=0.0),
    ))

    class SM:
      valid = {"v1G2StateBP": True, "longitudinalPlanSP": True}

      def __getitem__(self, key):
        if key == "v1G2StateBP":
          return state
        return plan

    v_cruise = 100 / 3.6
    target, a = v1g2_plan_target(SM(), v_cruise, v_cruise, 0.0, cfg=cfg)
    self.assertLess(target, v_cruise)
    self.assertEqual(a, cfg.speed_drop_max_decel)