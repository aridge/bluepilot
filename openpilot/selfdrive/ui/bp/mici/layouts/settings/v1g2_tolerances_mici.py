"""V1G2 tolerance tuning for comma four (MICI)."""
from __future__ import annotations

from collections.abc import Callable

from openpilot.selfdrive.ui.bp.lib.v1g2_kph_units import (
  V1G2KphRanges,
  V1G2_RANGES_MUTE_HYSTERESIS,
  V1G2_RANGES_MUTE_OFFSET,
  V1G2_RANGES_SPEED_DROP_OFFSET,
  V1G2_RANGES_ZERO_VOLUME,
  v1g2_display_to_kph,
  v1g2_is_metric,
  v1g2_kph_to_display,
)
from openpilot.selfdrive.ui.bp.mici.widgets.button_bp import BigParamControlBP
from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import (
  SPEED_DROP_DECEL_PARAM,
  SPEED_DROP_DECEL_PRESETS,
  preset_index_for_decel,
  read_speed_drop_max_decel,
  write_speed_drop_max_decel,
)
from openpilot.selfdrive.ui.bp.mici.widgets.floatbutton import BigParamFloatControl, BigParamIntControl, BigParamStepControl
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.widgets.scroller import NavScroller


class V1G2KphSpeedParamControl(BigParamFloatControl):
  """Read/write a param stored as km/h; show whole mph or km/h per IsMetric."""

  def __init__(
    self,
    text: str,
    param: str,
    *,
    ranges: V1G2KphRanges,
  ):
    self._ranges = ranges
    super().__init__(text, param, min=0.0, max=1.0, step=1.0)
    self._apply_display_limits()

  def _metric(self) -> bool:
    return v1g2_is_metric(self.params)

  def _apply_display_limits(self) -> None:
    if self._metric():
      self.min = self._ranges.min_kph
      self.max = self._ranges.max_kph
      self.step = self._ranges.step_kph
    else:
      self.min = self._ranges.min_mph
      self.max = self._ranges.max_mph
      self.step = self._ranges.step_mph

  def _kph_from_param(self) -> float:
    try:
      return float(self.params.get(self.param, return_default=True))
    except (TypeError, ValueError):
      return 0.0

  def get_param(self) -> float:
    kph = self._kph_from_param()
    if self._ranges.allow_off and kph <= 0.0:
      return 0.0
    return float(v1g2_kph_to_display(kph, metric=self._metric()))

  def set_param(self, value: float) -> None:
    if self._ranges.allow_off and value <= 0.0:
      self.params.put(self.param, 0.0, block=True)
      self.update_label(0.0)
      return
    kph = v1g2_display_to_kph(value, metric=self._metric())
    kph = max(self._ranges.min_kph, min(self._ranges.max_kph, kph))
    self.params.put(self.param, kph, block=True)
    self.update_label(self.get_param())

  def _format_value(self, value: float) -> str:
    if self._ranges.allow_off and value <= 0.0:
      return "off"
    return str(int(round(value)))

  def _update_state(self):
    self._apply_display_limits()
    super()._update_state()


class V1G2SpeedDropDecelControl(BigParamStepControl):
  """Cycle V1G2 speed-drop deceleration presets (stored as m/s² in Params)."""

  def __init__(self, text: str):
    super().__init__(text, SPEED_DROP_DECEL_PARAM, min=0, max=len(SPEED_DROP_DECEL_PRESETS) - 1, step=1)

  def get_param(self) -> float:
    idx = preset_index_for_decel(read_speed_drop_max_decel(self.params))
    return float(idx)

  def set_param(self, value: float) -> None:
    idx = int(round(max(0, min(len(SPEED_DROP_DECEL_PRESETS) - 1, value))))
    write_speed_drop_max_decel(self.params, SPEED_DROP_DECEL_PRESETS[idx].mps2, block=True)
    self.update_label(idx)

  def _format_value(self, value) -> str:
    idx = int(round(value))
    return SPEED_DROP_DECEL_PRESETS[idx].label


class V1G2TolerancesLayoutMici(NavScroller):
  def __init__(self, back_callback: Callable[[], None] | None = None):
    super().__init__()
    if back_callback is not None:
      self.set_back_callback(back_callback)

    widgets = [
      V1G2KphSpeedParamControl(
        "speed drop offset",
        "V1G2SpeedDropOffsetKph",
        ranges=V1G2_RANGES_SPEED_DROP_OFFSET,
      ),
      BigParamFloatControl(
        "speed drop hold",
        "V1G2SpeedDropHoldSec",
        min=0.0,
        max=120.0,
        step=5.0,
      ),
      V1G2SpeedDropDecelControl("speed drop decel"),
      V1G2KphSpeedParamControl(
        "auto-mute offset",
        "V1G2MuteOffsetKph",
        ranges=V1G2_RANGES_MUTE_OFFSET,
      ),
      V1G2KphSpeedParamControl(
        "mute hysteresis",
        "V1G2MuteHysteresisKph",
        ranges=V1G2_RANGES_MUTE_HYSTERESIS,
      ),
      V1G2KphSpeedParamControl(
        "zero volume below",
        "V1G2ZeroVolumeSpeedKph",
        ranges=V1G2_RANGES_ZERO_VOLUME,
      ),
      BigParamIntControl("Ka min bars", "V1G2SpeedDropMinBarsKa", min=1, max=8),
      BigParamIntControl("laser min bars", "V1G2SpeedDropMinBarsLaser", min=1, max=8),
      BigParamIntControl("K min bars", "V1G2SpeedDropMinBarsK", min=1, max=8),
      BigParamIntControl("X min bars", "V1G2SpeedDropMinBarsX", min=1, max=8),
      BigParamControlBP("K slowdown", "V1G2SpeedDropKEnabled"),
      BigParamControlBP("X slowdown", "V1G2SpeedDropXEnabled"),
    ]
    self._scroller.add_widgets(widgets)
    self._refresh_toggles = (
      ("V1G2SpeedDropKEnabled", widgets[-2]),
      ("V1G2SpeedDropXEnabled", widgets[-1]),
    )
    ui_state.add_offroad_transition_callback(self._update_widgets)

  def show_event(self):
    super().show_event()
    self._update_widgets()

  def _update_widgets(self) -> None:
    ui_state.update_params()
    for key, item in self._refresh_toggles:
      item.set_checked(ui_state.params.get_bool(key))