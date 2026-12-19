"""Process manager gate for v1_radard."""
from openpilot.common.params import Params
from openpilot.common.bluepilot import is_bluepilot


def should_run(started, params: Params, CP) -> bool:
  if not is_bluepilot():
    return False
  return params.get_bool("V1G2Enabled")