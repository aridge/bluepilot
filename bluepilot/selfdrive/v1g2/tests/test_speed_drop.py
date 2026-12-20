import unittest
from types import SimpleNamespace

from openpilot.common.constants import CV

from openpilot.bluepilot.selfdrive.v1g2.alert_data import RespAlertData, V1Band, V1Direction
from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config
from openpilot.bluepilot.selfdrive.v1g2.speed_drop import (
  RadarSnapshot,
  SpeedDropController,
  alert_triggers_drop,
  speed_drop_intervening,
  v1g2_plan_target,
)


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

  def _driving_sm(self, *, speed_drop_active=True, cruise_enabled=True, v_cruise_ms=100 / 3.6, limit_kph=100.0):
    state = SimpleNamespace(
      connected=True, stale=False, speedDropActive=speed_drop_active,
      displaySignalStrength=5, laserActive=False, kaActive=True, kActive=False, xActive=False,
    )
    limit_ms = limit_kph * CV.KPH_TO_MS
    plan = SimpleNamespace(speedLimit=SimpleNamespace(
      resolver=SimpleNamespace(speedLimitValid=True, speedLimit=limit_ms, speedLimitLastValid=False, speedLimitLast=0.0),
    ))
    car = SimpleNamespace(
      cruiseState=SimpleNamespace(enabled=cruise_enabled, speed=v_cruise_ms),
    )

    class SM:
      valid = {"v1G2StateBP": True, "longitudinalPlanSP": True, "carState": True}

      def __getitem__(self, key):
        if key == "v1G2StateBP":
          return state
        if key == "carState":
          return car
        return plan

    return SM()

  def test_speed_drop_intervening_stopped(self):
    cfg = _cfg(speed_drop_offset_kph=4.8)
    sm = self._driving_sm()
    self.assertFalse(speed_drop_intervening(cfg, sm, 0.0, 30.0, alert_active=True))

  def test_speed_drop_intervening_unengaged(self):
    cfg = _cfg(speed_drop_offset_kph=4.8)
    sm = self._driving_sm(cruise_enabled=False)
    self.assertFalse(speed_drop_intervening(cfg, sm, 10.0, 30.0, alert_active=True))

  def test_speed_drop_intervening_below_target(self):
    cfg = _cfg(speed_drop_offset_kph=4.8)
    limit_ms = (100.0 + 4.8) / 3.6
    sm = self._driving_sm(v_cruise_ms=limit_ms)
    self.assertFalse(speed_drop_intervening(cfg, sm, 10.0, limit_ms, alert_active=True))

  def test_speed_drop_intervening_actively_reducing(self):
    cfg = _cfg(speed_drop_offset_kph=4.8)
    v_cruise = 110 / 3.6
    sm = self._driving_sm(v_cruise_ms=v_cruise)
    self.assertTrue(speed_drop_intervening(cfg, sm, 20.0, v_cruise, alert_active=True))

  def test_plan_clamps_downward(self):
    cfg = _cfg(speed_drop_offset_kph=-10.0)
    v_cruise = 100 / 3.6
    target, a = v1g2_plan_target(self._driving_sm(), v_cruise, v_cruise, 0.0, cfg=cfg)
    self.assertLess(target, v_cruise)
    from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import nearest_speed_drop_max_decel
    self.assertEqual(a, nearest_speed_drop_max_decel(cfg.speed_drop_max_decel))

  def test_plan_fail_open_when_stopped(self):
    cfg = _cfg(speed_drop_offset_kph=-10.0)
    v_cruise = 100 / 3.6
    out = v1g2_plan_target(self._driving_sm(), 0.0, v_cruise, 0.0, cfg=cfg)
    self.assertEqual(out, (v_cruise, 0.0))

  def _sm_plan_only(self, *, v_cruise_ms: float, limit_ms: float, speed_drop_active: bool = True):
    state = SimpleNamespace(connected=True, stale=False, speedDropActive=speed_drop_active)
    car = SimpleNamespace(
      cruiseState=SimpleNamespace(enabled=True, speed=v_cruise_ms),
    )

    class SM:
      valid = {"v1G2StateBP": True, "carState": True}

      def __getitem__(self, key):
        if key == "v1G2StateBP":
          return state
        if key == "carState":
          return car
        raise KeyError(key)

    return SM()

  def test_plan_target_uses_resolver_ms_without_longitudinal_plan_sp(self):
    offset_mph = 1.0
    offset_kph = offset_mph * CV.MPH_TO_KPH
    cfg = _cfg(speed_drop_offset_kph=offset_kph)
    v_cruise = 43.0 * CV.MPH_TO_MS

    limit_35_ms = 35.0 * CV.MPH_TO_MS
    sm = self._sm_plan_only(v_cruise_ms=v_cruise, limit_ms=limit_35_ms)
    target, _ = v1g2_plan_target(
      sm, 15.0, v_cruise, 0.0, cfg=cfg, speed_limit_ms=limit_35_ms,
    )
    expected_ms = (35.0 + offset_mph) * CV.MPH_TO_MS
    self.assertAlmostEqual(target, expected_ms, places=2)
    self.assertLess(target, v_cruise)

    limit_25_ms = 25.0 * CV.MPH_TO_MS
    sm2 = self._sm_plan_only(v_cruise_ms=v_cruise, limit_ms=limit_25_ms)
    target2, _ = v1g2_plan_target(
      sm2, 15.0, v_cruise, 0.0, cfg=cfg, speed_limit_ms=limit_25_ms,
    )
    self.assertAlmostEqual(target2, (25.0 + offset_mph) * CV.MPH_TO_MS, places=2)