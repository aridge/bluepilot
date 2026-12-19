import unittest

from openpilot.bluepilot.selfdrive.v1g2.config import kph_to_ms
from openpilot.bluepilot.selfdrive.v1g2.esp import PI_REQ_CURRENT_VOLUME, PI_REQ_WRITE_VOLUME
from openpilot.bluepilot.selfdrive.v1g2.tests.test_volume import _cfg
from openpilot.bluepilot.selfdrive.v1g2.v1_radard import handle_v1g2_ble_connection_edge
from openpilot.bluepilot.selfdrive.v1g2.volume import ZeroVolumeController


class TestBleConnectionEdge(unittest.TestCase):
  def test_rising_edge_calls_on_connected(self):
    zv = ZeroVolumeController()
    clear, prev = handle_v1g2_ble_connection_edge(True, False, zv)
    self.assertFalse(clear)
    self.assertTrue(prev)
    pkt = zv.update(_cfg(), 0.0, connected=True, now=100.0)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt[3], PI_REQ_CURRENT_VOLUME)

  def test_falling_edge_calls_on_ble_drop(self):
    zv = ZeroVolumeController()
    handle_v1g2_ble_connection_edge(True, False, zv)
    clear, prev = handle_v1g2_ble_connection_edge(False, True, zv)
    self.assertTrue(clear)
    self.assertFalse(prev)

  def test_volume_flow_after_connect(self):
    zv = ZeroVolumeController()
    cfg = _cfg()
    slow = kph_to_ms(5.0)

    clear, prev = handle_v1g2_ble_connection_edge(True, False, zv)
    self.assertFalse(clear)
    self.assertTrue(prev)

    req = zv.update(cfg, slow, connected=True, now=100.0)
    self.assertEqual(req[3], PI_REQ_CURRENT_VOLUME)

    zv.ingest_volume_response(6, 2)
    zero = zv.update(cfg, slow, connected=True, now=100.0)
    self.assertIsNotNone(zero)
    self.assertEqual(zero[3], PI_REQ_WRITE_VOLUME)
    self.assertTrue(zv.zero_vol_active)