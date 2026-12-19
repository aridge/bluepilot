"""Onroad HUD overlay for Valentine One Gen2."""
from __future__ import annotations

import raylib_nb as rl

from openpilot.common.params import Params
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.selfdrive.ui.onroad.hud_renderer import FONT_SIZES, COLORS
from openpilot.system.ui.lib.application import FontWeight, gui_app


def format_idle_display_line(*, connected: bool, bogey_count: int, signal_strength: int) -> str:
  """HUD line when display is valid but there is no active alert."""
  if bogey_count == 0 and signal_strength == 0:
    return "Linked · Clear" if connected else "Clear · 0/8"
  return f"Bogey {bogey_count}  bars {signal_strength}/8"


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

  def _draw_line(self, text: str, x: float, y: float) -> float:
    rl.draw_text_ex(self._font, text, rl.Vector2(x, y), FONT_SIZES.max_speed, 0, COLORS.WHITE)
    return y + FONT_SIZES.max_speed + 4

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
    y = self._draw_line(status, box.x + 10, y)

    if st.alertValid:
      band_names = ["?", "L", "X", "K", "Ka", "Ku"]
      band = band_names[min(int(st.band), len(band_names) - 1)]
      dir_arrow = {0: "?", 1: "↑", 2: "↔", 3: "↓"}.get(int(st.direction), "?")
      line = f"{band} {st.frequencyGhz:.3f} GHz  {dir_arrow}  {st.frontSignal}/{st.rearSignal}"
      y = self._draw_line(line, box.x + 10, y)
      bars = "█" * int(st.displaySignalStrength) + "░" * max(0, 8 - int(st.displaySignalStrength))
      self._draw_line(bars, box.x + 10, y)
    elif st.displayValid:
      self._draw_line(
        format_idle_display_line(
          connected=bool(st.connected),
          bogey_count=int(st.bogeyCount),
          signal_strength=int(st.displaySignalStrength),
        ),
        box.x + 10,
        y,
      )
    else:
      conn = "link" if st.connected else "no link"
      self._draw_line(conn, box.x + 10, y)