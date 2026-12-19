"""Onroad HUD: compact pill when BluePilot V1G2 interventions are active."""
from __future__ import annotations

import raylib_nb as rl

from openpilot.common.params import Params
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.onroad.hud_renderer import FONT_SIZES, COLORS
from openpilot.system.ui.lib.application import FontWeight, gui_app
from openpilot.system.ui.lib.text_measure import measure_text_cached

_PILL_PAD = 12
_PILL_H_EXTRA = 16
_PILL_TEXT_PAD_X = 12
_BORDER_AMBER = rl.Color(255, 175, 0, 255)
_BORDER_CYAN = rl.Color(70, 180, 255, 255)
_BG = rl.Color(12, 12, 12, 200)


def intervention_label(*, speed_drop_active: bool, bp_muted: bool) -> str | None:
  """Short label when BluePilot is intervening; None when the overlay should stay hidden."""
  if not speed_drop_active and not bp_muted:
    return None
  parts: list[str] = []
  if speed_drop_active:
    parts.append("SLOW")
  if bp_muted:
    parts.append("MUTE")
  return " · ".join(parts)


class V1G2OverlayBP:
  def __init__(self):
    self._params = Params()
    self._counter = 0
    self._enabled = False
    self._show = True
    self._font = gui_app.font(FontWeight.NORMAL)

  def _refresh_params(self):
    self._counter += 1
    if self._counter >= 60:
      self._counter = 0
      self._enabled = self._params.get_bool("V1G2Enabled")
      self._show = self._params.get_bool("V1G2ShowHudOverlay")

  def render(self, rect: rl.Rectangle) -> None:
    self._refresh_params()
    if not self._enabled or not self._show:
      return
    sm = ui_state.sm
    if not sm.valid.get("v1G2StateBP", False):
      return
    st = sm["v1G2StateBP"]
    if not st.enabled:
      return

    label = intervention_label(
      speed_drop_active=bool(st.speedDropActive),
      bp_muted=bool(st.bpMuted),
    )
    if label is None:
      return

    font_size = FONT_SIZES.max_speed
    text_w = measure_text_cached(self._font, label, font_size).x
    pill_w = text_w + _PILL_TEXT_PAD_X * 2
    pill_h = font_size + _PILL_H_EXTRA
    box = rl.Rectangle(rect.x + _PILL_PAD, rect.y + rect.height - pill_h - _PILL_PAD, pill_w, pill_h)

    border = _BORDER_AMBER if st.speedDropActive else _BORDER_CYAN
    rl.draw_rectangle_rounded(box, 1.0, 8, _BG)
    rl.draw_rectangle_rounded_lines_ex(box, 1.0, 8, 2.0, border)

    text_x = box.x + (box.width - text_w) / 2
    text_y = box.y + (box.height - font_size) / 2
    rl.draw_text_ex(self._font, label, rl.Vector2(text_x, text_y), font_size, 0, COLORS.WHITE)