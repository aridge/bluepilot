import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from openpilot.bluepilot.selfdrive.v1g2.ble_client import ADAPTER, BLUEZ, V1BleTransport


class TestBleAdapterPower(unittest.IsolatedAsyncioTestCase):
  async def test_powers_on_when_adapter_is_off(self):
    transport = V1BleTransport()
    props = MagicMock()
    props.call_get = AsyncMock(return_value=MagicMock(value=False))
    props.call_set = AsyncMock()
    adapter = MagicMock()
    adapter.get_interface.return_value = props
    bus = MagicMock()
    bus.introspect = AsyncMock(return_value=MagicMock())
    bus.get_proxy_object.return_value = adapter

    with patch("openpilot.bluepilot.selfdrive.v1g2.ble_client.variant_value", return_value=False), \
         patch("dbus_next.Variant", side_effect=lambda t, v: (t, v)):
      await transport._ensure_adapter_powered(bus)

    props.call_set.assert_awaited_once()
    args = props.call_set.await_args.args
    self.assertEqual(args[0], "org.bluez.Adapter1")
    self.assertEqual(args[1], "Powered")
    self.assertEqual(args[2][1], True)

  async def test_skips_set_when_already_powered(self):
    transport = V1BleTransport()
    props = MagicMock()
    props.call_get = AsyncMock(return_value=MagicMock(value=True))
    props.call_set = AsyncMock()
    adapter = MagicMock()
    adapter.get_interface.return_value = props
    bus = MagicMock()
    bus.introspect = AsyncMock(return_value=MagicMock())
    bus.get_proxy_object.return_value = adapter

    with patch("openpilot.bluepilot.selfdrive.v1g2.ble_client.variant_value", return_value=True):
      await transport._ensure_adapter_powered(bus)

    props.call_set.assert_not_awaited()


class TestBleDiscoveryFilter(unittest.IsolatedAsyncioTestCase):
  async def test_set_discovery_filter_before_start_without_args(self):
    transport = V1BleTransport()
    transport._session_stop = asyncio.Event()
    transport._session_stop.set()
    adapter = MagicMock()
    adapter.call_set_discovery_filter = AsyncMock()
    adapter.call_start_discovery = AsyncMock()
    adapter.call_stop_discovery = AsyncMock()
    proxy = MagicMock()
    proxy.get_interface.return_value = adapter
    bus = MagicMock()
    bus.introspect = AsyncMock(return_value=MagicMock())
    bus.get_proxy_object.return_value = proxy

    async def empty_objects(_bus):
      return {}

    transport._get_managed_objects = empty_objects  # type: ignore[method-assign]

    with patch("dbus_next.Variant", side_effect=lambda t, v: (t, v)):
      path, mac = await transport._discovery_scan(bus, "")

    self.assertIsNone(path)
    adapter.call_set_discovery_filter.assert_awaited_once()
    filter_arg = adapter.call_set_discovery_filter.await_args.args[0]
    self.assertIn("Transport", filter_arg)
    adapter.call_start_discovery.assert_awaited_once()
    self.assertEqual(adapter.call_start_discovery.await_args.args, ())
    adapter.call_stop_discovery.assert_awaited_once()