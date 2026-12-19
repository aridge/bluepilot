import unittest

from openpilot.bluepilot.selfdrive.v1g2.esp import (
  PI_INF_DISPLAY_DATA,
  PI_REQ_MUTE_ON,
  PI_RESP_ALERT_DATA,
  encode_mute_on,
  encode_start_alert_data,
  feed_packets,
  try_parse_packet,
)


class TestV1Esp(unittest.TestCase):
  def test_checksum_inf_display_example(self):
    raw = bytes.fromhex("AAD8EA31095B5B1F38280C0000E7AB")
    pkt = try_parse_packet(raw)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt.packet_id, PI_INF_DISPLAY_DATA)
    self.assertEqual(len(pkt.payload), 8)

  def test_encode_mute_and_alert_start(self):
    mute = encode_mute_on()
    self.assertEqual(mute[3], PI_REQ_MUTE_ON)
    start = encode_start_alert_data()
    self.assertTrue(try_parse_packet(start))

  def test_stream_feed(self):
    buf = bytearray()
    buf.extend(bytes.fromhex("AAD8EA31095B5B1F38280C0000E7AB"))
    buf.extend(bytes.fromhex("AAD6EA4307000000000000B4AB"))
    pkts = feed_packets(buf)
    self.assertEqual(len(pkts), 2)
    self.assertEqual(pkts[1].packet_id, PI_RESP_ALERT_DATA)