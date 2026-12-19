import unittest
from unittest import mock

from openpilot.bluepilot.selfdrive.v1g2.config import (
  DEFAULT_MUTE_OFFSET_KPH,
  DEFAULT_SPEED_DROP_HOLD_S,
  DEFAULT_SPEED_DROP_MIN_BARS,
  DEFAULT_SPEED_DROP_OFFSET_KPH,
  DEFAULT_ZERO_VOLUME_SPEED_KPH,
  V1G2Config,
  load_config,
)


class TestV1G2ConfigDefaults(unittest.TestCase):
  def test_module_default_constants(self):
    self.assertAlmostEqual(DEFAULT_MUTE_OFFSET_KPH, 6.4)
    self.assertAlmostEqual(DEFAULT_SPEED_DROP_OFFSET_KPH, 4.8)
    self.assertAlmostEqual(DEFAULT_SPEED_DROP_HOLD_S, 15.0)
    self.assertEqual(DEFAULT_SPEED_DROP_MIN_BARS, 2)
    self.assertAlmostEqual(DEFAULT_ZERO_VOLUME_SPEED_KPH, 19.3)

  def test_load_config_uses_defaults_when_params_empty(self):
    params = mock.Mock()
    params.get_bool.return_value = False
    params.get.side_effect = lambda key, return_default=False: ("" if key == "V1G2BleAddress" else None)

    cfg = load_config(params)
    self.assertIsInstance(cfg, V1G2Config)
    self.assertAlmostEqual(cfg.mute_offset_kph, DEFAULT_MUTE_OFFSET_KPH)
    self.assertAlmostEqual(cfg.speed_drop_offset_kph, DEFAULT_SPEED_DROP_OFFSET_KPH)
    self.assertAlmostEqual(cfg.speed_drop_hold_s, DEFAULT_SPEED_DROP_HOLD_S)
    self.assertEqual(cfg.min_bars_ka, DEFAULT_SPEED_DROP_MIN_BARS)
    self.assertEqual(cfg.min_bars_laser, DEFAULT_SPEED_DROP_MIN_BARS)
    self.assertEqual(cfg.min_bars_k, DEFAULT_SPEED_DROP_MIN_BARS)
    self.assertEqual(cfg.min_bars_x, DEFAULT_SPEED_DROP_MIN_BARS)
    self.assertAlmostEqual(cfg.zero_volume_speed_kph, DEFAULT_ZERO_VOLUME_SPEED_KPH)