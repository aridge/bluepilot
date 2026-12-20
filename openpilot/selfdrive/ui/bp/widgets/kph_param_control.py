"""TICI list steppers for Params stored in km/h with mph/km/h display."""
from __future__ import annotations

from collections.abc import Callable

import raylib_nb as rl

from openpilot.selfdrive.ui.bp.lib.v1g2_kph_units import (
  V1G2KphRanges,
  v1g2_display_to_kph,
  v1g2_is_metric,
  v1g2_kph_to_display,
)
from openpilot.selfdrive.ui.bp.widgets.float_control_item import FloatControlAction
from openpilot.system.ui.widgets.list_view import ListItem


class KphFloatControlAction(FloatControlAction):
  """+/- stepper: reads/writes km/h param, shows whole mph or km/h per IsMetric."""

  def __init__(
    self,
    param: str,
    ranges: V1G2KphRanges,
    callback: Callable[[float], None] | None = None,
    enabled: bool | Callable[[], bool] = True,
  ):
    self._ranges = ranges
    super().__init__(param, 0.0, 1.0, 1.0, callback, enabled, suffix="", integer=True)
    self._apply_unit_limits()

  def _apply_unit_limits(self) -> None:
    if v1g2_is_metric(self.params):
      self.min_value = self._ranges.min_kph
      self.max_value = self._ranges.max_kph
      self.step = self._ranges.step_kph
      self.suffix = " km/h"
    else:
      self.min_value = self._ranges.min_mph
      self.max_value = self._ranges.max_mph
      self.step = self._ranges.step_mph
      self.suffix = " mph"

  def _stored_kph(self) -> float:
    try:
      return float(self.params.get(self.param, return_default=True))
    except (TypeError, ValueError):
      return 0.0

  def _get_value(self) -> float:
    kph = self._stored_kph()
    metric = v1g2_is_metric(self.params)
    if self._ranges.allow_off and kph <= 0:
      return 0.0
    return float(v1g2_kph_to_display(kph, metric=metric))

  def _set_value(self, display_value: float) -> None:
    metric = v1g2_is_metric(self.params)
    if self._ranges.allow_off and display_value <= 0:
      self.params.put(self.param, 0.0, block=True)
      if self.callback:
        self.callback(0.0)
      return
    kph = v1g2_display_to_kph(display_value, metric=metric)
    kph = max(self._ranges.min_kph, min(self._ranges.max_kph, kph))
    self.params.put(self.param, kph, block=True)
    if self.callback:
      self.callback(kph)

  def _render(self, rect: rl.Rectangle) -> bool:
    self._apply_unit_limits()
    return super()._render(rect)


def kph_float_control_item(
  title: str | Callable[[], str],
  description: str | Callable[[], str] | None,
  param: str,
  ranges: V1G2KphRanges,
  callback: Callable[[float], None] | None = None,
  enabled: bool | Callable[[], bool] = True,
  icon: str = "",
) -> ListItem:
  action = KphFloatControlAction(param, ranges, callback, enabled)
  return ListItem(title=title, description=description, action_item=action, icon=icon)