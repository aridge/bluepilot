"""V1G2 settings for comma four (MICI)."""
from collections.abc import Callable

from openpilot.bluepilot.selfdrive.v1g2.pairing_store import BLE_ADDRESS_PARAM
from openpilot.selfdrive.ui.bp.layouts.settings.v1g2_settings_bp import v1g2_pairing_label
from openpilot.selfdrive.ui.bp.mici.layouts.settings.v1g2_tolerances_mici import V1G2TolerancesLayoutMici
from openpilot.selfdrive.ui.bp.mici.widgets.button_bp import BigButtonBP, BigParamControlBP
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.widgets import DialogResult
from openpilot.system.ui.widgets.confirm_dialog import ConfirmDialog
from openpilot.system.ui.widgets.scroller import NavScroller

_DEVICE_ICON = "icons_mici/settings/device_icon.png"


class V1G2LayoutMici(NavScroller):
  def __init__(self, back_callback: Callable[[], None] | None = None):
    super().__init__()
    if back_callback is not None:
      self.set_back_callback(back_callback)

    self._v1_enabled = BigParamControlBP("V1G2 enabled", "V1G2Enabled")
    self._jbv1_proxy = BigParamControlBP("JBV1 proxy", "V1G2Jbv1ProxyEnabled")
    self._auto_mute = BigParamControlBP("auto mute", "V1G2AutoMuteEnabled")
    self._speed_drop = BigParamControlBP("speed drop", "V1G2SpeedDropEnabled")
    self._ka_slowdown = BigParamControlBP("Ka slowdown", "V1G2SpeedDropKaEnabled")
    self._laser_slowdown = BigParamControlBP("laser slowdown", "V1G2SpeedDropLaserEnabled")
    self._hud_overlay = BigParamControlBP("HUD overlay", "V1G2ShowHudOverlay")

    self._pairing_status = BigButtonBP(
      tr("V1G2 pairing"), "", _DEVICE_ICON, icon_size=80,
    )
    self._pairing_status.set_enabled(False)

    self._forget = BigButtonBP(
      tr("forget V1G2"), tr("clear saved MAC"), _DEVICE_ICON, icon_size=80,
    )
    self._forget.set_click_callback(self._forget_v1g2)
    self._forget.set_enabled(lambda: bool(ui_state.params.get(BLE_ADDRESS_PARAM, return_default=True)))

    self._tolerances = BigButtonBP(
      tr("tolerances"), tr("offsets, hold, min bars"), _DEVICE_ICON, icon_size=80,
    )
    self._tolerances.set_click_callback(
      lambda: gui_app.push_widget(V1G2TolerancesLayoutMici(back_callback=gui_app.pop_widget)),
    )

    self._scroller.add_widgets([
      self._v1_enabled,
      self._jbv1_proxy,
      self._auto_mute,
      self._speed_drop,
      self._ka_slowdown,
      self._laser_slowdown,
      self._hud_overlay,
      self._tolerances,
      self._pairing_status,
      self._forget,
    ])

    self._refresh_toggles = (
      ("V1G2Enabled", self._v1_enabled),
      ("V1G2Jbv1ProxyEnabled", self._jbv1_proxy),
      ("V1G2AutoMuteEnabled", self._auto_mute),
      ("V1G2SpeedDropEnabled", self._speed_drop),
      ("V1G2SpeedDropKaEnabled", self._ka_slowdown),
      ("V1G2SpeedDropLaserEnabled", self._laser_slowdown),
      ("V1G2ShowHudOverlay", self._hud_overlay),
    )
    ui_state.add_offroad_transition_callback(self._update_widgets)

  def show_event(self):
    super().show_event()
    self._update_widgets()

  def _update_widgets(self) -> None:
    ui_state.update_params()
    for key, item in self._refresh_toggles:
      item.set_checked(ui_state.params.get_bool(key))
    self._pairing_status.set_value(v1g2_pairing_label(ui_state.params))

  def _forget_v1g2(self) -> None:
    def _on_confirm(result: DialogResult):
      if result == DialogResult.CONFIRM:
        ui_state.params.put(BLE_ADDRESS_PARAM, "")
        self._update_widgets()

    dialog = ConfirmDialog(
      tr("Forget this V1G2? Clears the saved Bluetooth address for auto-discover on the next connection."),
      tr("Forget"),
      callback=_on_confirm,
    )
    gui_app.push_widget(dialog)