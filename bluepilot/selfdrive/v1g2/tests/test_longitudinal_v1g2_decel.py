import unittest

from opendbc.car.interfaces import ACCEL_MIN

from openpilot.selfdrive.controls.lib.longitudinal_planner import A_CRUISE_MIN, get_cruise_accel


class TestGetCruiseAccelV1G2(unittest.TestCase):
  def test_cruise_source_capped_at_default_min(self):
    dt = 0.05
    a = get_cruise_accel(20.0, 25.0, 0.0, 0.0, dt, a_min=A_CRUISE_MIN)
    for _ in range(200):
      a = get_cruise_accel(20.0, 25.0, a, -2.5, dt, a_min=A_CRUISE_MIN)
    self.assertGreaterEqual(a, A_CRUISE_MIN)

  def test_v1g2_decel_limits_reach_target(self):
    dt = 0.05
    for a_min in (-1.0, -2.5):
      a = 0.0
      target = -10.0
      j_min = abs(a_min)
      for _ in range(30):
        a = get_cruise_accel(20.0, 25.0, a, target, dt, a_min=a_min, j_min=j_min)
      self.assertAlmostEqual(a, a_min, places=1)

  def test_j_min_increases_decel_ramp_on_first_step(self):
    dt = 0.05
    a_min = -2.5
    v_ego = 40.0
    slow = get_cruise_accel(10.0, v_ego, 0.0, 0.0, dt, a_min=a_min)
    fast = get_cruise_accel(10.0, v_ego, 0.0, 0.0, dt, a_min=a_min, j_min=abs(a_min))
    self.assertLess(fast, slow)
    self.assertAlmostEqual(fast, a_min * dt, places=2)

  def test_a_min_respects_accel_min_floor(self):
    a = get_cruise_accel(0.0, 30.0, 0.0, 0.0, 0.05, a_min=max(ACCEL_MIN, -2.5))
    self.assertGreaterEqual(a, ACCEL_MIN)