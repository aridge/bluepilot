import unittest
from unittest import mock

import raylib_nb as rl

from openpilot.common.constants import CV
from openpilot.common.params import Params
from openpilot.selfdrive.ui.bp.lib.v1g2_kph_units import (
  V1G2_RANGES_MUTE_OFFSET,
  v1g2_display_to_kph,
  v1g2_kph_to_display,
)
from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_tolerances_mici import V1G2KphSpeedParamControl
from openpilot.selfdrive.ui.bp.widgets import kph_param_control as kph_mod
from openpilot.selfdrive.ui.bp.widgets.kph_param_control import KphFloatControlAction
from openpilot.selfdrive.ui.bp.mici.layouts.settings import v1g2_tolerances_mici as mici_tol_mod
from openpilot.system.ui.lib.application import gui_app


class TestV1G2KphUnitHelpers(unittest.TestCase):
  def test_25_mph_limit_converts_round_trip(self):
    kph = 11.176 * CV.MS_TO_KPH
    self.assertEqual(v1g2_kph_to_display(kph, metric=False), 25)
    self.assertAlmostEqual(v1g2_display_to_kph(4, metric=False), 4 * CV.MPH_TO_KPH, places=1)


class TestV1G2TiciKphControl(unittest.TestCase):
  def setUp(self):
    mock.patch.object(gui_app, "font", return_value=rl.Font()).start()
    self.addCleanup(mock.patch.stopall)

  def test_tici_mph_display_persists_kph(self):
    p = Params()
    action = KphFloatControlAction("V1G2MuteOffsetKph", V1G2_RANGES_MUTE_OFFSET)
    with mock.patch.object(kph_mod, "v1g2_is_metric", return_value=False), mock.patch.object(action, "params", p):
      p.put("V1G2MuteOffsetKph", 6.4, block=True)
      self.assertEqual(action._get_value(), 4)
      action._set_value(5)
      self.assertAlmostEqual(float(p.get("V1G2MuteOffsetKph")), 5 * CV.MPH_TO_KPH, places=1)

  def test_tici_metric_km_h(self):
    p = Params()
    action = KphFloatControlAction("V1G2MuteOffsetKph", V1G2_RANGES_MUTE_OFFSET)
    with mock.patch.object(kph_mod, "v1g2_is_metric", return_value=True), mock.patch.object(action, "params", p):
      p.put("V1G2MuteOffsetKph", 6.4, block=True)
      self.assertEqual(action._get_value(), 6)
      action._set_value(8)
      self.assertEqual(float(p.get("V1G2MuteOffsetKph")), 8.0)


class TestV1G2MiciKphControl(unittest.TestCase):
  def setUp(self):
    self._patches = [
      mock.patch.object(gui_app, "font", return_value=rl.Font()),
      mock.patch.object(gui_app, "texture", return_value=rl.Texture()),
      mock.patch("raylib_nb.get_time", return_value=0.0),
    ]
    for p in self._patches:
      p.start()
    self.addCleanup(lambda: [p.stop() for p in self._patches])

  def test_mici_metric_km_h_steps(self):
    p = Params()
    ctl = V1G2KphSpeedParamControl("mute", "V1G2MuteOffsetKph", ranges=V1G2_RANGES_MUTE_OFFSET)
    with mock.patch.object(mici_tol_mod, "v1g2_is_metric", return_value=True), mock.patch.object(ctl, "params", p):
      p.put("V1G2MuteOffsetKph", 6.4, block=True)
      self.assertEqual(ctl.get_param(), 6)
      ctl.set_param(7)
      self.assertEqual(float(p.get("V1G2MuteOffsetKph")), 7.0)