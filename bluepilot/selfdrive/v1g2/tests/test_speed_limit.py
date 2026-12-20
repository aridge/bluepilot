import unittest
from types import SimpleNamespace

from openpilot.bluepilot.selfdrive.v1g2.config import DEFAULT_MUTE_OFFSET_KPH, DEFAULT_SPEED_DROP_OFFSET_KPH, kph_to_ms
from openpilot.bluepilot.selfdrive.v1g2.mute import AutoMuteController
from openpilot.bluepilot.selfdrive.v1g2.speed_limit import speed_limit_kph_from_sm
from openpilot.bluepilot.selfdrive.v1g2.tests.test_mute import _cfg
from openpilot.common.constants import CV


LIMIT_MS_25_MPH = 11.176


def _sm_with_limit_ms(limit_ms: float):
  resolver = SimpleNamespace(
    speedLimitValid=True,
    speedLimit=limit_ms,
    speedLimitLastValid=False,
    speedLimitLast=0.0,
  )
  plan = SimpleNamespace(speedLimit=SimpleNamespace(resolver=resolver))

  class SM:
    valid = {"longitudinalPlanSP": True}

    def __getitem__(self, key):
      return plan

  return SM()


class TestSpeedLimitKph(unittest.TestCase):
  def test_resolver_ms_to_kph_25_mph(self):
    limit_kph = speed_limit_kph_from_sm(_sm_with_limit_ms(LIMIT_MS_25_MPH))
    self.assertIsNotNone(limit_kph)
    self.assertAlmostEqual(limit_kph, LIMIT_MS_25_MPH * CV.MS_TO_KPH, places=2)
    self.assertAlmostEqual(limit_kph, 40.23, places=2)

  def test_auto_mute_threshold_about_29_mph_with_default_offset(self):
    cfg = _cfg(mute_offset_kph=DEFAULT_MUTE_OFFSET_KPH, mute_hysteresis_kph=3.0)
    limit_kph = speed_limit_kph_from_sm(_sm_with_limit_ms(LIMIT_MS_25_MPH))
    ctrl = AutoMuteController()
    thresh_ms = kph_to_ms(limit_kph + cfg.mute_offset_kph)
    thresh_mph = (limit_kph + cfg.mute_offset_kph) * CV.KPH_TO_MPH
    self.assertAlmostEqual(thresh_mph, 29.0, delta=0.5)
    self.assertIsNone(ctrl.update(cfg, thresh_ms - 0.5, limit_kph, now=0.0))
    self.assertTrue(ctrl.bp_wants_mute)
    self.assertEqual(
      ctrl.update(cfg, thresh_ms - 0.5, limit_kph, has_active_alert=True, now=1.0),
      "mute_on",
    )

  def test_speed_drop_target_about_28_mph_with_default_offset(self):
    limit_kph = speed_limit_kph_from_sm(_sm_with_limit_ms(LIMIT_MS_25_MPH))
    target_kph = limit_kph + DEFAULT_SPEED_DROP_OFFSET_KPH
    target_mph = target_kph * CV.KPH_TO_MPH
    self.assertAlmostEqual(target_mph, 28.0, delta=0.5)