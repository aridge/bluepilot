"""V1G2 settings items for TICI BluePilot layout."""
from openpilot.common.params import Params
from openpilot.selfdrive.ui.bp.lib.v1g2_kph_units import (
  V1G2_RANGES_MUTE_FALLBACK,
  V1G2_RANGES_MUTE_HYSTERESIS,
  V1G2_RANGES_MUTE_OFFSET,
  V1G2_RANGES_SPEED_DROP_OFFSET,
  V1G2_RANGES_ZERO_VOLUME,
  v1g2_is_metric,
)
from openpilot.selfdrive.ui.bp.widgets.float_control_item import float_control_item, int_control_item
from openpilot.selfdrive.ui.bp.widgets.speed_drop_decel_item import speed_drop_decel_control_item
from openpilot.selfdrive.ui.bp.widgets.kph_param_control import kph_float_control_item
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
  )
  return [
    master,
    pairing_row,
    forget_btn,
    _toggle(params, "V1G2Jbv1ProxyEnabled", "JBV1 BLE proxy", "Re-advertise the V1 service so JBV1 on a phone can connect through this device."),
    _toggle(params, "V1G2BlockJbv1Mute", "Block JBV1 mute commands", "When BluePilot auto-mute is on, ignore JBV1 mute/unmute writes."),
    _toggle(params, "V1G2AutoMuteEnabled", "Auto-mute under speed limit", "Mute the detector when driving below the map speed limit plus offset."),
    kph_float_control_item(
      lambda: tr("Mute offset (mph)") if not v1g2_is_metric() else tr("Mute offset (km/h)"),
      lambda: tr("Mute when below speed limit plus this offset."),
      param="V1G2MuteOffsetKph",
      ranges=V1G2_RANGES_MUTE_OFFSET,
    ),
    kph_float_control_item(
      lambda: tr("Mute hysteresis (mph)") if not v1g2_is_metric() else tr("Mute hysteresis (km/h)"),
      lambda: tr("Unmute when speed exceeds the mute threshold by this amount."),
      param="V1G2MuteHysteresisKph",
      ranges=V1G2_RANGES_MUTE_HYSTERESIS,
    ),
    kph_float_control_item(
      lambda: tr("Mute fallback speed (mph)") if not v1g2_is_metric() else tr("Mute fallback speed (km/h)"),
      lambda: tr("If no speed limit, mute below this speed (0 disables)."),
      param="V1G2MuteFallbackKph",
      ranges=V1G2_RANGES_MUTE_FALLBACK,
    ),
    _toggle(params, "V1G2SpeedDropEnabled", "Temporary speed drop", "Reduce target cruise speed under strong Ka/Laser alerts."),
    kph_float_control_item(
      lambda: tr("Speed drop offset (mph)") if not v1g2_is_metric() else tr("Speed drop offset (km/h)"),
      lambda: tr("Temporary target = speed limit plus this tolerance."),
      param="V1G2SpeedDropOffsetKph",
      ranges=V1G2_RANGES_SPEED_DROP_OFFSET,
    ),
    float_control_item(
      lambda: tr("Hold after alert (s)"),
      lambda: tr("Keep slowdown briefly after the alert clears."),
      param="V1G2SpeedDropHoldSec",
      min_value=0.0,
      max_value=120.0,
      step=5.0,
    ),
    float_control_item(
      lambda: tr("Cooldown (s)"),
      lambda: tr("Wait before another slowdown."),
      param="V1G2SpeedDropCooldownSec",
      min_value=0.0,
      max_value=60.0,
      step=1.0,
    ),
    speed_drop_decel_control_item(
      lambda: tr("Speed drop decel"),
      lambda: tr("How firmly openpilot slows during V1G2 radar slowdown."),
      params=params,
    ),
    _toggle(params, "V1G2SpeedDropKaEnabled", "Slowdown on Ka", "Enable temporary slowdown for Ka band."),
    _toggle(params, "V1G2SpeedDropLaserEnabled", "Slowdown on Laser", "Enable temporary slowdown for laser alerts."),
    _toggle(params, "V1G2SpeedDropKEnabled", "Slowdown on K", "K band slowdown (off by default)."),
    _toggle(params, "V1G2SpeedDropXEnabled", "Slowdown on X", "X band slowdown (off by default)."),
    int_control_item(
      lambda: tr("Ka min bars"),
      lambda: tr("Minimum signal strength (1–8)."),
      param="V1G2SpeedDropMinBarsKa",
      min_value=1,
      max_value=8,
      step=1,
    ),
    int_control_item(
      lambda: tr("Laser min bars"),
      lambda: tr("Minimum signal strength (1–8)."),
      param="V1G2SpeedDropMinBarsLaser",
      min_value=1,
      max_value=8,
      step=1,
    ),
    int_control_item(
      lambda: tr("K min bars"),
      lambda: tr("Minimum signal strength (1–8)."),
      param="V1G2SpeedDropMinBarsK",
      min_value=1,
      max_value=8,
      step=1,
    ),
    int_control_item(
      lambda: tr("X min bars"),
      lambda: tr("Minimum signal strength (1–8)."),
      param="V1G2SpeedDropMinBarsX",
      min_value=1,
      max_value=8,
      step=1,
    ),
    kph_float_control_item(
      lambda: tr("Zero volume below (mph)") if not v1g2_is_metric() else tr("Zero volume below (km/h)"),
      lambda: tr("Set V1G2 volume to 0 below this speed when connected (0 disables)."),
      param="V1G2ZeroVolumeSpeedKph",
      ranges=V1G2_RANGES_ZERO_VOLUME,
    ),
    _toggle(params, "V1G2ShowHudOverlay", "Show onroad overlay", "Display V1G2 alert status on the driving view."),
  ]