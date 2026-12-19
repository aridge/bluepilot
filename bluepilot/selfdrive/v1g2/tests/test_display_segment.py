import unittest

from openpilot.bluepilot.selfdrive.v1g2.display_data import (
  decode_bogey_counter_image,
  parse_inf_display_data,
)


class TestSevenSegmentBogeyCounter(unittest.TestCase):
  def test_digits_0_through_9(self):
    expected = {
      0x3F: 0,
      0x06: 1,
      0x5B: 2,
      0x4F: 3,
      0x66: 4,
      0x6D: 5,
      0x7D: 6,
      0x07: 7,
      0x7F: 8,
      0x6F: 9,
    }
    for pattern, digit in expected.items():
      count, mode = decode_bogey_counter_image(pattern)
      self.assertEqual(count, digit)
      self.assertEqual(mode, "")
      count_dp, mode_dp = decode_bogey_counter_image(pattern | 0x80)
      self.assertEqual(count_dp, digit)
      self.assertEqual(mode_dp, "")

  def test_mode_letters_yield_zero_bogey_count(self):
    cases = {
      0x38: "L",
      0x77: "A",
      0x18: "l",
      0x58: "c",
      0x39: "C",
      0x3E: "U",
      0x1C: "u",
      0x1E: "J",
      0x79: "E",
    }
    for pattern, char in cases.items():
      count, mode = decode_bogey_counter_image(pattern)
      self.assertEqual(count, 0, msg=f"0x{pattern:02x}")
      self.assertEqual(mode, char)
      count_dp, mode_dp = decode_bogey_counter_image(pattern | 0x80)
      self.assertEqual(count_dp, 0)
      self.assertEqual(mode_dp, char)

  def test_idle_advanced_logic_l_not_bogey_38(self):
    payload = bytes([0x38, 0, 0, 0, 0, 0, 0])
    disp = parse_inf_display_data(payload)
    self.assertIsNotNone(disp)
    self.assertEqual(disp.bogey_count, 0)
    self.assertEqual(disp.mode_char, "L")