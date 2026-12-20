import unittest

from opendbc.car.structs import car
from openpilot.cereal import custom
from openpilot.common.constants import CV
from openpilot.sunnypilot.selfdrive.car.intelligent_cruise_button_management.controller import (
  ICBM_VTARGET_PLAN_SOURCES,
  IntelligentCruiseButtonManagement,
)


class TestIcbmV1g2PlanSource(unittest.TestCase):
  def test_v1g2_radar_in_allowed_sources(self):
    self.assertIn(custom.LongitudinalPlanSP.LongitudinalPlanSource.v1g2Radar, ICBM_VTARGET_PLAN_SOURCES)

  def test_icbm_tracks_v1g2_lower_v_target(self):
    icbm = IntelligentCruiseButtonManagement(car.CarParams(), custom.CarParamsSP(pcmCruiseSpeed=False))
    CS = car.CarState(
      cruiseState={"available": True, "enabled": True, "speedCluster": 43 * CV.MPH_TO_MS},
    )
    LP = custom.LongitudinalPlanSP(
      vTarget=26 * CV.MPH_TO_MS,
      longitudinalPlanSource=custom.LongitudinalPlanSP.LongitudinalPlanSource.v1g2Radar,
    )
    icbm.run(CS, car.CarControl(enabled=True), LP, is_metric=False)
    self.assertEqual(icbm.v_target, 26)