"""V1G2 settings for comma four (MICI)."""
from openpilot.common.params import Params
from openpilot.selfdrive.ui.bp.mici.widgets.button_bp import BigParamControlBP, BigButtonBP
from openpilot.bluepilot.selfdrive.v1g2.pairing_store import BLE_ADDRESS_PARAM
from openpilot.selfdrive.ui.bp.layouts.settings.v1g2_settings_bp import v1g2_pairing_label
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.widgets import DialogResult
from openpilot.system.ui.widgets.confirm_dialog import ConfirmDialog
from openpilot.system.ui.widgets.scroller import Scroller


class V1G2LayoutMici(Scroller):
  def __init__(self):
    super().__init__()
    self._params = Params()
    keys = (
      ("V1G2Enabled", "V1G2 enabled"),
      ("V1G2Jbv1ProxyEnabled", "JBV1 proxy"),
      ("V1G2AutoMuteEnabled", "auto mute"),
      ("V1G2SpeedDropEnabled", "speed drop"),
      ("V1G2SpeedDropKaEnabled", "Ka slowdown"),
      ("V1G2SpeedDropLaserEnabled", "laser slowdown"),
      ("V1G2ShowHudOverlay", "HUD overlay"),
    )
    for key, label in keys:
      self.add_widget(BigParamControlBP(label, key))

    self._pairing_status = BigButtonBP(
      tr("V1G2 pairing"), v1g2_pairing_label(self._params), "icons_mici/settings/device_icon.png", icon_size=80,
    )
    self._pairing_status.set_enabled(False)
    self.add_widget(self._pairing_status)

    forget = BigButtonBP(
      tr("forget V1G2"), tr("clear saved MAC"), "icons_mici/settings/device_icon.png", icon_size=80,
    )
    forget.set_click_callback(self._forget)
    self.add_widget(forget)

  def _forget(self):
    def _on_confirm(result: DialogResult):
      if result == DialogResult.CONFIRM:
        self._params.put(BLE_ADDRESS_PARAM, "")

    dialog = ConfirmDialog(
      tr("Forget this V1G2? Clears the saved Bluetooth address for auto-discover on the next connection."),
      tr("Forget"),
      callback=_on_confirm,
    )
    gui_app.push_widget(dialog)