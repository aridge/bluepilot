import unittest

from openpilot.bluepilot.selfdrive.v1g2.bluez_helpers import (
  GATT_CHAR_IFACE,
  DEVICE_IFACE,
  find_v1_device,
  notify_bytes_from_properties_changed,
  pick_write_characteristic,
  resolve_gatt_characteristics,
  normalize_uuid,
)


class TestBluezHelpers(unittest.TestCase):
  def test_notify_extraction(self):
    class V:
      def __init__(self, value):
        self.value = value

    data = notify_bytes_from_properties_changed(
      GATT_CHAR_IFACE, {"Value": V([0xAA, 0xAB])},
    )
    self.assertEqual(data, b"\xaa\xab")
    self.assertIsNone(notify_bytes_from_properties_changed("other", {"Value": V([1])}))

  def test_find_by_uuid_and_mac(self):
    svc = "92A0AFF4-9E05-11E2-AA59-F23C91AEC05E"
    objs = {
      "/org/bluez/hci0/dev_AA": {
        DEVICE_IFACE: {"Address": "AA:BB:CC:DD:EE:FF", "UUIDs": [svc]},
      },
    }
    path, mac = find_v1_device(objs, saved_address="", service_uuid=svc)
    self.assertEqual(path, "/org/bluez/hci0/dev_AA")
    self.assertEqual(mac, "AA:BB:CC:DD:EE:FF")

    path2, _ = find_v1_device(objs, saved_address="aa:bb:cc:dd:ee:ff", service_uuid=svc)
    self.assertEqual(path2, path)

  def test_resolve_characteristics(self):
    short = "92A0B6D4-9E05-11E2-AA59-F23C91AEC05E"
    long = "92A0B8D2-9E05-11E2-AA59-F23C91AEC05E"
    device = "/org/bluez/hci0/dev_11"
    objs = {
      device: {DEVICE_IFACE: {"Address": "11:22:33:44:55:66"}},
      f"{device}/service00/char00": {GATT_CHAR_IFACE: {"UUID": short}},
      f"{device}/service00/char01": {GATT_CHAR_IFACE: {"UUID": long}},
      "/org/bluez/hci0/other/char00": {GATT_CHAR_IFACE: {"UUID": short}},
    }
    found = resolve_gatt_characteristics(objs, device, [short, long])
    self.assertIn(normalize_uuid(short), found)
    self.assertTrue(found[normalize_uuid(short)].startswith(device))

  def test_pick_write_char(self):
    short = "92A0B6D4-9E05-11E2-AA59-F23C91AEC05E"
    long = "92A0B8D2-9E05-11E2-AA59-F23C91AEC05E"
    chars = {normalize_uuid(short): "/s", normalize_uuid(long): "/l"}
    self.assertEqual(pick_write_characteristic(chars, 10, short, long), "/s")
    self.assertEqual(pick_write_characteristic(chars, 30, short, long), "/l")