"""Comma four V1G2 settings and onroad overlay wiring (no window; stubbed gui_app)."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import raylib_nb as rl

from openpilot.common.params import Params
from openpilot.common.test import OpenpilotTestCase
from openpilot.system.ui.lib.application import gui_app

MICI_RECT = rl.Rectangle(0, 0, 536, 240)

_BP_UI = Path(__file__).resolve().parent.parent
_MICI_V1G2 = _BP_UI / "mici/layouts/settings/v1g2_mici.py"
_MICI_BLUEPILOT = _BP_UI / "mici/layouts/settings/bluepilot.py"


class TestV1G2InterventionLabel(unittest.TestCase):
  def test_label_only_when_intervening(self):
    from openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp import intervention_label
    self.assertIsNone(intervention_label(speed_drop_active=False, bp_muted=False))
    self.assertEqual(intervention_label(speed_drop_active=True, bp_muted=False), "SLOW")
    self.assertIsNone(intervention_label(speed_drop_active=False, bp_muted=True))
    self.assertEqual(intervention_label(speed_drop_active=True, bp_muted=True), "SLOW")


class TestV1G2MiciSettingsSource(unittest.TestCase):
  def test_mici_panel_uses_nav_scroller_api(self):
    text = _MICI_V1G2.read_text(encoding="utf-8")
    tree = ast.parse(text)
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "V1G2LayoutMici"]
    self.assertEqual(len(classes), 1)
    bases = {b.id for b in classes[0].bases if isinstance(b, ast.Name)}
    self.assertIn("NavScroller", bases)
    self.assertNotIn("self.add_widget(", text)
    self.assertIn("_scroller.add_widgets", text)


class TestV1G2MiciSettingsUi(OpenpilotTestCase):
  def setUp(self):
    from openpilot.selfdrive.ui.ui_state import ui_state
    self.ui_state = ui_state
    for patch in (mock.patch.object(gui_app, "font", return_value=rl.Font()),
                  mock.patch.object(gui_app, "texture", return_value=rl.Texture()),
                  mock.patch.object(gui_app, "push_widget", mock.Mock()),
                  mock.patch.object(ui_state, "params", Params()),
                  mock.patch.object(ui_state, "started", False),
                  mock.patch("raylib_nb.get_time", return_value=0.0)):
      patch.start()
      self.addCleanup(patch.stop)

  def _overlay_ready(self):
    from openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp import V1G2OverlayBP
    overlay = V1G2OverlayBP()
    Params().put_bool("V1G2Enabled", True)
    Params().put_bool("V1G2ShowHudOverlay", True)
    overlay._enabled = True
    overlay._show = True
    overlay._counter = 60
    return overlay

  def _render_with_state(self, overlay, st):
    fake_sm = mock.Mock()
    fake_sm.valid = {"v1G2StateBP": True}
    fake_sm.__getitem__ = mock.Mock(return_value=st)
    with mock.patch.object(self.ui_state, "sm", fake_sm), \
         mock.patch.object(rl, "draw_rectangle_rounded") as draw_round, \
         mock.patch.object(rl, "draw_rectangle_rounded_lines_ex") as draw_line, \
         mock.patch.object(rl, "draw_text_ex") as draw_text, \
         mock.patch(
           "openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp.measure_text_cached",
           return_value=rl.Vector2(80, 20),
         ):
      overlay.render(MICI_RECT)
    return draw_round, draw_line, draw_text

  def test_v1g2_layout_mici_instantiates_with_scroller_children(self):
    from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_mici import V1G2LayoutMici
    layout = V1G2LayoutMici(back_callback=mock.Mock())
    layout.show_event()
    self.assertEqual(len(layout._scroller.items), 10)

  def test_v1g2_tolerances_mici_instantiates(self):
    from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_tolerances_mici import (
      V1G2KphSpeedParamControl,
      V1G2TolerancesLayoutMici,
    )
    layout = V1G2TolerancesLayoutMici(back_callback=mock.Mock())
    layout.show_event()
    self.assertEqual(len(layout._scroller.items), 11)

  def test_kph_speed_param_control_imperial_roundtrip(self):
    from openpilot.selfdrive.ui.bp.lib.v1g2_kph_units import V1G2_RANGES_MUTE_OFFSET
    from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_tolerances_mici import V1G2KphSpeedParamControl
    from openpilot.common.constants import CV

    from openpilot.selfdrive.ui.bp.mici.layouts.settings import v1g2_tolerances_mici as mici_tol_mod

    ctl = V1G2KphSpeedParamControl("test", "V1G2MuteOffsetKph", ranges=V1G2_RANGES_MUTE_OFFSET)
    with mock.patch.object(mici_tol_mod, "v1g2_is_metric", return_value=False):
      ctl.params.put("V1G2MuteOffsetKph", 6.4, block=True)
      self.assertEqual(ctl.get_param(), 4)
      ctl.set_param(5)
      self.assertAlmostEqual(float(ctl.params.get("V1G2MuteOffsetKph")), 5 * CV.MPH_TO_KPH, places=1)

  def test_bluepilot_mici_wires_v1g2_button(self):
    text = _MICI_BLUEPILOT.read_text(encoding="utf-8")
    self.assertIn("V1G2LayoutMici(back_callback=gui_app.pop_widget)", text)

  def test_mici_road_view_has_v1g2_overlay(self):
    from openpilot.selfdrive.ui.bp.mici.onroad.augmented_road_view_bp import MiciAugmentedRoadViewBP
    view = MiciAugmentedRoadViewBP()
    view._content_rect = MICI_RECT
    self.assertIsNotNone(view._v1g2_overlay)
    self.ui_state.params.put_bool("V1G2Enabled", False)
    with mock.patch.object(rl, "draw_rectangle_rounded"), \
         mock.patch.object(rl, "draw_rectangle_rounded_lines_ex"), \
         mock.patch.object(rl, "draw_text_ex"):
      view._v1g2_overlay.render(MICI_RECT)

  def test_overlay_skips_draw_when_disabled(self):
    Params().put_bool("V1G2Enabled", False)
    Params().put_bool("V1G2ShowHudOverlay", False)
    overlay = self._overlay_ready()
    overlay._enabled = False
    overlay._show = False
    overlay._counter = 0
    draw_round, _, _ = self._render_with_state(
      overlay,
      SimpleNamespace(enabled=True, speedDropActive=True, bpMuted=False),
    )
    draw_round.assert_not_called()

  def test_overlay_draws_nothing_without_intervention(self):
    overlay = self._overlay_ready()
    draw_round, _, draw_text = self._render_with_state(
      overlay,
      SimpleNamespace(
        enabled=True,
        connected=True,
        speedDropActive=False,
        bpMuted=False,
        alertValid=True,
        displayValid=True,
      ),
    )
    draw_round.assert_not_called()
    draw_text.assert_not_called()

  def test_overlay_pill_slow_only_when_mute_also_active(self):
    overlay = self._overlay_ready()
    _, _, draw_text = self._render_with_state(
      overlay,
      SimpleNamespace(enabled=True, speedDropActive=True, bpMuted=True),
    )
    self.assertEqual(draw_text.call_count, 1)
    self.assertEqual(draw_text.call_args[0][1], "SLOW")

  def test_overlay_pill_slow_only(self):
    overlay = self._overlay_ready()
    _, _, draw_text = self._render_with_state(
      overlay,
      SimpleNamespace(enabled=True, speedDropActive=True, bpMuted=False),
    )
    self.assertEqual(draw_text.call_args[0][1], "SLOW")

  def test_overlay_skips_draw_on_mute_only(self):
    overlay = self._overlay_ready()
    draw_round, _, draw_text = self._render_with_state(
      overlay,
      SimpleNamespace(enabled=True, speedDropActive=False, bpMuted=True),
    )
    draw_round.assert_not_called()
    draw_text.assert_not_called()