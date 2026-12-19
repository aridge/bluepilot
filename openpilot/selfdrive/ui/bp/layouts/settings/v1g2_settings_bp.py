"""V1G2 settings items for TICI BluePilot layout."""
from openpilot.common.params import Params
from openpilot.selfdrive.ui.bp.widgets.float_control_item import float_control_item, int_control_item
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.widgets import DialogResult
from openpilot.system.ui.widgets.confirm_dialog import ConfirmDialog
from openpilot.system.ui.widgets.list_view import toggle_item, button_item, ListItem, ButtonAction


from openpilot.bluepilot.selfdrive.v1g2.pairing_store import BLE_ADDRESS_PARAM


def v1g2_pairing_label(params: Params) -> str:
  addr = params.get(BLE_ADDRESS_PARAM, return_default=True) or ""
  return addr if addr else tr("Not paired / Auto-discover")


def _toggle(params: Params, key: str, title: str, description: str):
  return toggle_item(
    lambda t=title: tr(t),
    lambda d=description: tr(d),
    initial_state=params.get_bool(key),
    callback=lambda state, k=key: params.put_bool(k, state),
    icon="warning.png",
  )


def build_v1g2_settings(params: Params) -> list:
  def enable_bt(_state):
    if ui_state.is_offroad():
      try:
        from bluepilot.system.bluetooth import setup as bt_setup
        if bt_setup.available():
          bt_setup.request(True, parked=True)
      except Exception:
        pass

  def _v1_master(state: bool):
    params.put_bool("V1G2Enabled", state)
    enable_bt(state)

  def _forget_v1g2():
    def _on_confirm(result: DialogResult):
      if result == DialogResult.CONFIRM:
        params.put(BLE_ADDRESS_PARAM, "")

    dialog = ConfirmDialog(
      tr("Forget this V1G2? Clears the saved Bluetooth address for auto-discover on the next connection."),
      tr("Forget"),
      callback=_on_confirm,
    )
    gui_app.push_widget(dialog)

  pairing_row = ListItem(
    lambda: tr("V1G2 pairing"),
    description=lambda: v1g2_pairing_label(params),
    action_item=ButtonAction(lambda: tr("FORGET"), enabled=lambda: bool(params.get(BLE_ADDRESS_PARAM, return_default=True))),
    callback=_forget_v1g2,
  )

  forget_btn = button_item(
    lambda: tr("Forget / Clear V1G2 Device"),
    lambda: tr("FORGET"),
    lambda: tr("Clears the saved MAC and returns to auto-discover on the next connection."),
    callback=_forget_v1g2,
  )

  master = toggle_item(
    lambda: tr("Valentine One Gen2"),
    lambda: tr("Connect a V1G2 over Bluetooth for onroad alerts, auto-mute, and temporary slowdowns."),
    initial_state=params.get_bool("V1G2Enabled"),
    callback=_v1_master,
    icon="warning.png",
  )
  return [
    master,
    pairing_row,
    forget_btn,
    _toggle(params, "V1G2Jbv1ProxyEnabled", "JBV1 BLE proxy", "Re-advertise the V1 service so JBV1 on a phone can connect through this device."),
    _toggle(params, "V1G2BlockJbv1Mute", "Block JBV1 mute commands", "When BluePilot auto-mute is on, ignore JBV1 mute/unmute writes."),
    _toggle(params, "V1G2AutoMuteEnabled", "Auto-mute under speed limit", "Mute the detector when driving below the map speed limit plus offset."),
    float_control_item(params, "V1G2MuteOffsetKph", tr("Mute offset (km/h)"), tr("Mute when below speed limit plus this offset."), 0.0, 30.0, 1.0),
    float_control_item(params, "V1G2MuteHysteresisKph", tr("Mute hysteresis (km/h)"), tr("Unmute when speed exceeds the mute threshold by this amount."), 0.0, 20.0, 1.0),
    float_control_item(params, "V1G2MuteFallbackKph", tr("Mute fallback speed"), tr("If no speed limit, mute below this speed (0 disables)."), 0.0, 130.0, 5.0),
    _toggle(params, "V1G2SpeedDropEnabled", "Temporary speed drop", "Reduce target cruise speed under strong Ka/Laser alerts."),
    float_control_item(params, "V1G2SpeedDropOffsetKph", tr("Speed drop offset (km/h)"), tr("Target = speed limit plus this (negative slows below limit)."), -30.0, 0.0, 1.0),
    float_control_item(params, "V1G2SpeedDropHoldSec", tr("Hold after alert (s)"), tr("Keep slowdown briefly after the alert clears."), 0.0, 120.0, 5.0),
    float_control_item(params, "V1G2SpeedDropCooldownSec", tr("Cooldown (s)"), tr("Wait before another slowdown."), 0.0, 60.0, 1.0),
    float_control_item(params, "V1G2SpeedDropMaxDecel", tr("Max decel (m/s²)"), tr("Cap comfort braking during V1G2 slowdown."), -3.0, -0.3, 0.1),
    _toggle(params, "V1G2SpeedDropKaEnabled", "Slowdown on Ka", "Enable temporary slowdown for Ka band."),
    _toggle(params, "V1G2SpeedDropLaserEnabled", "Slowdown on Laser", "Enable temporary slowdown for laser alerts."),
    _toggle(params, "V1G2SpeedDropKEnabled", "Slowdown on K", "K band slowdown (off by default)."),
    _toggle(params, "V1G2SpeedDropXEnabled", "Slowdown on X", "X band slowdown (off by default)."),
    int_control_item(params, "V1G2SpeedDropMinBarsKa", tr("Ka min bars"), tr("Minimum signal strength (1–8)."), 1, 8, 1),
    int_control_item(params, "V1G2SpeedDropMinBarsLaser", tr("Laser min bars"), tr("Minimum signal strength (1–8)."), 1, 8, 1),
    _toggle(params, "V1G2ShowHudOverlay", "Show onroad overlay", "Display V1G2 alert status on the driving view."),
  ]