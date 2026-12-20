"""V1G2 speed-drop deceleration preset picker (C3X list item)."""
from __future__ import annotations

from collections.abc import Callable

from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import (
  SPEED_DROP_DECEL_PRESETS,
  preset_label_for_decel,
  read_speed_drop_max_decel,
  write_speed_drop_max_decel,
)
from openpilot.common.params import Params
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.widgets import DialogResult
from openpilot.system.ui.widgets.list_view import ButtonAction, ListItem
from openpilot.system.ui.widgets.option_dialog import MultiOptionDialog


def _open_speed_drop_decel_dialog(params: Params) -> None:
  value = read_speed_drop_max_decel(params)
  current_label = tr(preset_label_for_decel(value))
  options = [tr(p.label) for p in SPEED_DROP_DECEL_PRESETS]
  if current_label not in options:
    current_label = options[1]

  dialog = MultiOptionDialog(tr("Speed drop decel"), options, current=current_label)

  def on_result(result: DialogResult) -> None:
    if result != DialogResult.CONFIRM:
      return
    for preset in SPEED_DROP_DECEL_PRESETS:
      if tr(preset.label) == dialog.selection:
        write_speed_drop_max_decel(params, preset.mps2, block=False)
        break

  dialog._callback = on_result
  gui_app.push_widget(dialog)


def speed_drop_decel_control_item(
  title: Callable[[], str],
  description: Callable[[], str],
  *,
  params: Params,
  icon: str = "",
) -> ListItem:
  action = ButtonAction(lambda: tr("Select"))
  action.set_value(lambda: tr(preset_label_for_decel(read_speed_drop_max_decel(params))))
  return ListItem(
    title=title,
    description=description,
    action_item=action,
    callback=lambda: _open_speed_drop_decel_dialog(params),
    icon=icon,
  )