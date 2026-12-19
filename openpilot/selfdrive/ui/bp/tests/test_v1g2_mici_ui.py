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


class TestV1G2OverlayIdleText(unittest.TestCase):
  def test_clear_linked_idle_line(self):
    from openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp import format_idle_display_line
    self.assertEqual(
      format_idle_display_line(connected=True, bogey_count=0, signal_strength=0),
      "Linked · Clear",
    )
    self.assertEqual(
      format_idle_display_line(connected=False, bogey_count=0, signal_strength=0),
      "Clear · 0/8",
    )
    self.assertEqual(
      format_idle_display_line(connected=True, bogey_count=3, signal_strength=2),
      "Bogey 3  bars 2/8",
    )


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

  def test_v1g2_layout_mici_instantiates_with_scroller_children(self):
    from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_mici import V1G2LayoutMici
    layout = V1G2LayoutMici(back_callback=mock.Mock())
    layout.show_event()
    self.assertEqual(len(layout._scroller.items), 9)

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
    from openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp import V1G2OverlayBP
    overlay = V1G2OverlayBP()
    Params().put_bool("V1G2Enabled", False)
    overlay._enabled = False
    with mock.patch.object(rl, "draw_rectangle_rounded") as draw:
      overlay.render(MICI_RECT)
    draw.assert_not_called()

  def test_overlay_draws_when_enabled_and_sm_valid(self):
    from openpilot.selfdrive.ui.bp.onroad.v1g2_overlay_bp import V1G2OverlayBP
    overlay = V1G2OverlayBP()
    Params().put_bool("V1G2Enabled", True)
    Params().put_bool("V1G2ShowHudOverlay", True)
    overlay._enabled = True
    overlay._show = True
    overlay._counter = 60
    st = SimpleNamespace(
      enabled=True, connected=True, speedDropActive=False, bpMuted=False, v1SoftMuted=False,
      alertValid=False, displayValid=False,
    )
    fake_sm = mock.Mock()
    fake_sm.valid = {"v1G2StateBP": True}
    fake_sm.__getitem__ = mock.Mock(return_value=st)
    with mock.patch.object(self.ui_state, "sm", fake_sm), \
         mock.patch.object(rl, "draw_rectangle_rounded"), \
         mock.patch.object(rl, "draw_rectangle_rounded_lines_ex"), \
         mock.patch.object(rl, "draw_text_ex") as draw_text:
      overlay.render(MICI_RECT)
    self.assertGreater(draw_text.call_count, 0)