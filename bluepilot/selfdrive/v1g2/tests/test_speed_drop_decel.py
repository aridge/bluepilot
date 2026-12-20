import unittest
from unittest import mock

from openpilot.bluepilot.selfdrive.v1g2.speed_drop_decel import (
  SPEED_DROP_DECEL_PARAM,
  nearest_speed_drop_max_decel,
  preset_index_for_decel,
  preset_label_for_decel,
  write_speed_drop_max_decel,
)


class TestSpeedDropDecelPresets(unittest.TestCase):
  def test_exact_presets(self):
    self.assertEqual(nearest_speed_drop_max_decel(-0.5), -0.5)
    self.assertEqual(nearest_speed_drop_max_decel(-1.0), -1.0)
    self.assertEqual(nearest_speed_drop_max_decel(-2.5), -2.5)

  def test_legacy_default_maps_to_moderate(self):
    self.assertEqual(nearest_speed_drop_max_decel(-1.2), -1.0)
    self.assertEqual(preset_label_for_decel(-1.2), "Moderate")
    self.assertEqual(preset_index_for_decel(-2.5), 4)

  def test_put_uses_float_type(self):
    params = mock.Mock()
    write_speed_drop_max_decel(params, -1.5)
    params.put.assert_called_once_with(SPEED_DROP_DECEL_PARAM, -1.5, block=False)
    self.assertIsInstance(params.put.call_args[0][1], float)