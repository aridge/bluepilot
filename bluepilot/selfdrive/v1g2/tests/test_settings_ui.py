"""V1G2 settings layout must bind real param keys (startup-safe widget API)."""
import ast
import unittest
from pathlib import Path

_SETTINGS = (
  Path(__file__).resolve().parents[4]
  / "openpilot/selfdrive/ui/bp/layouts/settings/v1g2_settings_bp.py"
)

V1G2_FLOAT_PARAMS = {
  "V1G2SpeedDropHoldSec",
  "V1G2SpeedDropCooldownSec",
}

V1G2_KPH_PARAMS = {
  "V1G2MuteOffsetKph",
  "V1G2MuteHysteresisKph",
  "V1G2MuteFallbackKph",
  "V1G2SpeedDropOffsetKph",
  "V1G2ZeroVolumeSpeedKph",
}

V1G2_INT_PARAMS = {
  "V1G2SpeedDropMinBarsKa",
  "V1G2SpeedDropMinBarsLaser",
  "V1G2SpeedDropMinBarsK",
  "V1G2SpeedDropMinBarsX",
}


def _kwarg_str(node: ast.Call, name: str) -> str | None:
  for kw in node.keywords:
    if kw.arg == name and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
      return kw.value.value
  return None


class TestV1G2SettingsUi(unittest.TestCase):
  def test_float_and_int_controls_use_keyword_param_keys(self):
    tree = ast.parse(_SETTINGS.read_text(encoding="utf-8"))
    float_keys: set[str] = set()
    kph_keys: set[str] = set()
    int_keys: set[str] = set()
    for node in ast.walk(tree):
      if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        continue
      if node.func.id == "kph_float_control_item":
        param = _kwarg_str(node, "param")
        self.assertIsNotNone(param, "kph_float_control_item must pass param=...")
        kph_keys.add(param)
      elif node.func.id == "float_control_item":
        param = _kwarg_str(node, "param")
        self.assertIsNotNone(param, "float_control_item must pass param=...")
        self.assertTrue(param.startswith("V1G2"), msg=f"unexpected float param {param!r}")
        float_keys.add(param)
        # Old startup-crash shape: float_control_item(params, "V1G2...", ...)
        if node.args:
          first = node.args[0]
          self.assertNotIsInstance(first, ast.Name, msg="do not pass Params as first positional arg")
      elif node.func.id == "int_control_item":
        param = _kwarg_str(node, "param")
        self.assertIsNotNone(param, "int_control_item must pass param=...")
        self.assertTrue(param.startswith("V1G2"), msg=f"unexpected int param {param!r}")
        int_keys.add(param)
    self.assertEqual(float_keys, V1G2_FLOAT_PARAMS)
    self.assertEqual(kph_keys, V1G2_KPH_PARAMS)
    self.assertEqual(int_keys, V1G2_INT_PARAMS)

  def test_speed_drop_decel_uses_preset_picker(self):
    text = _SETTINGS.read_text(encoding="utf-8")
    self.assertIn("speed_drop_decel_control_item", text)
    self.assertNotIn('param="V1G2SpeedDropMaxDecel"', text)

  def test_no_warning_png_icon_on_toggles(self):
    text = _SETTINGS.read_text(encoding="utf-8")
    self.assertNotIn('icon="warning.png"', text)