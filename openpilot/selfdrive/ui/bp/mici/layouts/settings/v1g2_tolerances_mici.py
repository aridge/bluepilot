"""V1G2 tolerance tuning for comma four (MICI)."""
from __future__ import annotations

from collections.abc import Callable

from openpilot.common.constants import CV
from openpilot.selfdrive.ui.bp.mici.widgets.button_bp import BigParamControlBP
from openpilot.selfdrive.ui.bp.mici.widgets.floatbutton import BigParamFloatControl, BigParamIntControl
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.widgets.scroller import NavScroller


class V1G2KphSpeedParamControl(BigParamFloatControl):
  """Read/write a param stored as km/h; show mph when the user prefers imperial."""

  def __init__(
    self,
    text: str,
    param: str,
    *,
    min_kph: float = 0.0,
    max_kph: float = 130.0,
    step_mph: float = 1.0,
    step_kph: float = 1.0,
    allow_off: bool = False,
  ):
    self._min_kph = float(min_kph)
    self._max_kph = float(max_kph)
    self._step_mph = float(step_mph)
    self._step_kph = float(step_kph)
    self._allow_off = allow_off
    super().__init__(text, param, min=0.0, max=1.0, step=1.0)
    self._apply_display_limits()

  def _metric(self) -> bool:
    return ui_state.is_metric

  def _apply_display_limits(self) -> None:
    if self._metric():
      self.min = self._min_kph
      self.max = self._max_kph
      self.step = self._step_kph
    else:
      self.min = self._min_kph * CV.KPH_TO_MPH
      self.max = self._max_kph * CV.KPH_TO_MPH
      self.step = self._step_mph

  def _kph_from_param(self) -> float:
    try:
      return float(self.params.get(self.param, return_default=True))
    except (TypeError, ValueError):
      return 0.0

  def get_param(self) -> float:
    kph = self._kph_from_param()
    if self._allow_off and kph <= 0.0:
      return 0.0
    if self._metric():
      return kph
    return kph * CV.KPH_TO_MPH

  def set_param(self, value: float) -> None:
    if self._allow_off and value <= 0.0:
      self.params.put(self.param, 0.0, block=False)
      self.update_label(0.0)
      return
    if self._metric():
      kph = float(value)
    else:
      kph = float(value) * CV.MPH_TO_KPH
    kph = max(self._min_kph, min(self._max_kph, kph))
    self.params.put(self.param, kph, block=False)
    self.update_label(self.get_param())

  def _format_value(self, value: float) -> str:
    if self._allow_off and value <= 0.0:
      return "off"
    return super()._format_value(value)

  def _update_state(self):
    self._apply_display_limits()
    super()._update_state()


class V1G2TolerancesLayoutMici(NavScroller):
  def __init__(self, back_callback: Callable[[], None] | None = None):
    super().__init__()
    if back_callback is not None:
      self.set_back_callback(back_callback)

    widgets = [
      V1G2KphSpeedParamControl(
        "speed drop offset",
        "V1G2SpeedDropOffsetKph",
        min_kph=-30.0,
        max_kph=30.0,
        step_mph=1.0,
        step_kph=1.0,
      ),
      BigParamFloatControl(
        "speed drop hold",
        "V1G2SpeedDropHoldSec",
        min=0.0,
        max=120.0,
        step=5.0,
      ),
      V1G2KphSpeedParamControl(
        "auto-mute offset",
        "V1G2MuteOffsetKph",
        min_kph=0.0,
        max_kph=50.0,
      ),
      V1G2KphSpeedParamControl(
        "zero volume below",
        "V1G2ZeroVolumeSpeedKph",
        min_kph=0.0,
        max_kph=80.0,
        allow_off=True,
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