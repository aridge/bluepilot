import unittest

from openpilot.bluepilot.selfdrive.v1g2.alert_data import V1Band, parse_resp_alert_data
from openpilot.bluepilot.selfdrive.v1g2.display_data import parse_inf_display_data
from openpilot.bluepilot.selfdrive.v1g2.esp import try_parse_packet


class TestV1Parsing(unittest.TestCase):
  def test_inf_display_data(self):
    raw = bytes.fromhex("AAD8EA31095B5B1F38280C0000E7AB")
    pkt = try_parse_packet(raw)
    disp = parse_inf_display_data(pkt.payload)
    self.assertIsNotNone(disp)
    self.assertGreaterEqual(disp.signal_strength, 0)

  def test_resp_alert_data_frequency(self):
    # Example: index 1, X band 10525 MHz (from ESP spec table)
    payload = bytes([0x13, 0x29, 0x1D, 0x21, 0x85, 0x88])
    alert = parse_resp_alert_data(payload)
    self.assertIsNotNone(alert)
    self.assertEqual(alert.alert_count, 3)
    self.assertEqual(alert.alert_index, 1)
    self.assertEqual(alert.frequency_mhz, 10525)
    self.assertEqual(alert.band, V1Band.x)