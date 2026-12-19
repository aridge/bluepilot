import unittest
from unittest.mock import MagicMock, patch

from dbus_next.signature import SignatureTree

from openpilot.bluepilot.selfdrive.v1g2.ble_client import V1BleTransport, CHAR_WRITE_SHORT
from openpilot.bluepilot.selfdrive.v1g2.bluez_helpers import normalize_uuid


class TestV1BleTransport(unittest.TestCase):
  def test_send_uses_run_coroutine_threadsafe(self):
    transport = V1BleTransport()
    transport.connected = True
    transport._loop = MagicMock()
    transport._write_chars = {normalize_uuid(CHAR_WRITE_SHORT): "/char"}
    transport._session_bus = MagicMock()

    with patch("openpilot.bluepilot.selfdrive.v1g2.ble_client.asyncio.run_coroutine_threadsafe") as rcts:
      fut = MagicMock()
      fut.result.return_value = None
      rcts.return_value = fut
      self.assertTrue(transport.send(b"\xaa"))
      rcts.assert_called_once()

  def test_bump_config_increments_nonce(self):
    t = V1BleTransport()
    n0 = t._config_nonce
    t.bump_config()
    self.assertEqual(t._config_nonce, n0 + 1)

  def test_async_write_passes_bytes_for_ay_signature(self):
    tree = SignatureTree("ay")
    payload = bytes([0xAA, 0x37, 0x01])
    tree.verify([payload])
    with self.assertRaises(Exception):
      tree.verify([list(payload)])

  def test_clear_address_helper(self):
    from unittest.mock import MagicMock
    from openpilot.bluepilot.selfdrive.v1g2.pairing_store import BLE_ADDRESS_PARAM, clear_saved_v1_address

    p = MagicMock()
    clear_saved_v1_address(p)
    p.put.assert_called_with(BLE_ADDRESS_PARAM, "")