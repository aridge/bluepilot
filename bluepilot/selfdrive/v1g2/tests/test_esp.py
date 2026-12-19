import unittest

from openpilot.bluepilot.selfdrive.v1g2.esp import (
  DEFAULT_CLIENT_DEVICE_ID,
  DEFAULT_V1_DEVICE_ID,
  PI_INF_DISPLAY_DATA,
  PI_REQ_CURRENT_VOLUME,
  PI_REQ_MUTE_ON,
  PI_REQ_WRITE_VOLUME,
  PI_RESP_ALERT_DATA,
  encode_mute_on,
  encode_req_current_volume,
  encode_start_alert_data,
  encode_write_volume,
  feed_packets,
  parse_resp_current_volume,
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
    self.assertEqual(DEFAULT_V1_DEVICE_ID, 0x0A)
    self.assertEqual(DEFAULT_CLIENT_DEVICE_ID, 0x04)
    mute = encode_mute_on()
    self.assertEqual(mute[1], 0xDA)
    self.assertEqual(mute[2], 0xE4)
    self.assertEqual(mute[3], PI_REQ_MUTE_ON)
    start = encode_start_alert_data()
    self.assertTrue(try_parse_packet(start))

  def test_parse_v1_response_to_client(self):
    # V1 (src 0x0A, OI 0xEA) -> client (dest 0x04, DI 0xD4), resp current volume
    raw = bytes.fromhex("AAD4EA38030205AAAB")
    pkt = try_parse_packet(raw)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt.src_id, DEFAULT_V1_DEVICE_ID)
    self.assertEqual(pkt.dest_id, DEFAULT_CLIENT_DEVICE_ID)
    self.assertEqual(parse_resp_current_volume(pkt.payload), (2, 5))

  def test_stream_feed(self):
    buf = bytearray()
    buf.extend(bytes.fromhex("AAD8EA31095B5B1F38280C0000E7AB"))
    buf.extend(bytes.fromhex("AAD6EA4307000000000000B4AB"))
    pkts = feed_packets(buf)
    self.assertEqual(len(pkts), 2)
    self.assertEqual(pkts[1].packet_id, PI_RESP_ALERT_DATA)

  def test_volume_encode_decode(self):
    req = encode_req_current_volume()
    self.assertEqual(req[3], PI_REQ_CURRENT_VOLUME)
    write = encode_write_volume(3, 7, aux0=0)
    self.assertEqual(write[3], PI_REQ_WRITE_VOLUME)
    pkt = try_parse_packet(write)
    self.assertIsNotNone(pkt)
    self.assertEqual(pkt.payload, bytes([3, 7, 0]))
    self.assertEqual(parse_resp_current_volume(bytes([5, 1])), (5, 1))