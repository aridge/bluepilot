"""Onroad HUD overlay for Valentine One Gen2."""
from __future__ import annotations

import pyray as rl

from openpilot.common.params import Params
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.onroad.hud_renderer import FONT_SIZES, COLORS


class V1G2OverlayBP:
  def __init__(self):
    self._params = Params()
    self._counter = 0
    self._enabled = False
    self._show = True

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

    pad = 12
    box_h = 96
    box = rl.Rectangle(rect.x + pad, rect.y + rect.height - box_h - pad, 280, box_h)
    alpha = 200 if st.connected else 120
    rl.draw_rectangle_rounded(box, 0.2, 8, rl.Color(12, 12, 12, alpha))
    border = rl.Color(0, 200, 120, 255) if st.connected else rl.Color(120, 120, 120, 200)
    rl.draw_rectangle_rounded_lines_ex(box, 0.2, 8, 2.0, border)

    y = box.y + 8
    status = "V1G2"
    if st.speedDropActive:
      status += " · SLOW"
    if st.bpMuted or st.v1SoftMuted:
      status += " · MUTE"
    rl.draw_text(status, int(box.x + 10), int(y), FONT_SIZES.small, COLORS.text_white)
    y += 20

    if st.alertValid:
      band_names = ["?", "L", "X", "K", "Ka", "Ku"]
      band = band_names[min(int(st.band), len(band_names) - 1)]
      dir_arrow = {0: "?", 1: "↑", 2: "↔", 3: "↓"}.get(int(st.direction), "?")
      line = f"{band} {st.frequencyGhz:.3f} GHz  {dir_arrow}  {st.frontSignal}/{st.rearSignal}"
      rl.draw_text(line, int(box.x + 10), int(y), FONT_SIZES.small, COLORS.text_white)
      y += 18
      bars = "█" * int(st.displaySignalStrength) + "░" * max(0, 8 - int(st.displaySignalStrength))
      rl.draw_text(bars, int(box.x + 10), int(y), FONT_SIZES.small, COLORS.text_white)
    elif st.displayValid:
      rl.draw_text(f"Bogey {st.bogeyCount}  bars {st.displaySignalStrength}/8", int(box.x + 10), int(y),
                   FONT_SIZES.small, COLORS.text_white)
    else:
      conn = "link" if st.connected else "no link"
      rl.draw_text(conn, int(box.x + 10), int(y), FONT_SIZES.small, COLORS.text_white)