import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from openpilot.bluepilot.selfdrive.v1g2.ble_client import V1BleTransport, CHAR_WRITE_SHORT
from openpilot.bluepilot.selfdrive.v1g2.bluez_helpers import normalize_uuid


class TestBleAsyncWrite(unittest.IsolatedAsyncioTestCase):
  async def test_async_write_calls_write_value_with_bytes(self):
    transport = V1BleTransport()
    char_path = "/org/bluez/hci0/dev_XX/char0"
    transport._write_chars = {normalize_uuid(CHAR_WRITE_SHORT): char_path}
    bus = MagicMock()
    transport._session_bus = bus
    intro = object()
    bus.introspect = AsyncMock(return_value=intro)
    iface = MagicMock()
    iface.call_write_value = AsyncMock()
    proxy = MagicMock()
    proxy.get_interface.return_value = iface
    bus.get_proxy_object.return_value = proxy

    data = bytes([0xAA, 0xDA, 0xE6, 0x37, 0x01, 0xA0, 0xAB])
    await transport._async_write(data)

    iface.call_write_value.assert_awaited_once_with(data, {})
    called_arg = iface.call_write_value.await_args.args[0]
    self.assertIsInstance(called_arg, bytes)