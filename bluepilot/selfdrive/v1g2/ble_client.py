"""BLE transport to V1G2 via BlueZ D-Bus (optional on dev hardware)."""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from typing import Callable

VENDOR = str(Path(__file__).resolve().parents[2] / "vendor")
if VENDOR not in sys.path:
  sys.path.insert(0, VENDOR)

SERVICE_UUID = "92A0AFF4-9E05-11E2-AA59-F23C91AEC05E"
CHAR_NOTIFY_SHORT = "92A0B2CE-9E05-11E2-AA59-F23C91AEC05E"
CHAR_NOTIFY_LONG = "92A0B4E0-9E05-11E2-AA59-F23C91AEC05E"
CHAR_WRITE_SHORT = "92A0B6D4-9E05-11E2-AA59-F23C91AEC05E"
CHAR_WRITE_LONG = "92A0B8D2-9E05-11E2-AA59-F23C91AEC05E"

BLUEZ = "org.bluez"
ADAPTER = "/org/bluez/hci0"

logger = logging.getLogger(__name__)


class V1BleTransport:
  """Thin wrapper; on PC without BlueZ, remains disconnected without raising."""

  def __init__(self, on_bytes: Callable[[bytes], None]):
    self._on_bytes = on_bytes
    self.connected = False
    self._write_char = None
    self._bus = None
    self._task: asyncio.Task | None = None

  async def run(self, address: str) -> None:
    if not address:
      return
    try:
      from dbus_next.aio import MessageBus
      from dbus_next.constants import BusType
    except ImportError:
      logger.warning("dbus_next unavailable; V1 BLE disabled")
      return
    try:
      self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    except Exception:
      logger.warning("system dbus unavailable; V1 BLE disabled")
      return
    device_path = await self._resolve_device(address)
    if not device_path:
      return
    await self._connect_device(device_path)
    await self._setup_notify(device_path)
    self.connected = True
    while self.connected:
      await asyncio.sleep(1.0)

  async def _resolve_device(self, address: str) -> str | None:
    introspection = await self._bus.introspect(BLUEZ, ADAPTER)
    adapter = self._bus.get_proxy_object(BLUEZ, ADAPTER, introspection)
    mgr = adapter.get_interface("org.bluez.Adapter1")
    path = await mgr.call_create_device({"Address": address})
    return str(path)

  async def _connect_device(self, device_path: str) -> None:
    introspection = await self._bus.introspect(BLUEZ, device_path)
    dev = self._bus.get_proxy_object(BLUEZ, device_path, introspection)
    dev_iface = dev.get_interface("org.bluez.Device1")
    await dev_iface.call_connect()

  async def _setup_notify(self, device_path: str) -> None:
    service_path = await self._find_service(device_path, SERVICE_UUID)
    if not service_path:
      return
    for uuid in (CHAR_NOTIFY_SHORT, CHAR_NOTIFY_LONG):
      char_path = await self._find_char(service_path, uuid)
      if not char_path:
        continue
      await self._start_notify(char_path)
    write_path = await self._find_char(service_path, CHAR_WRITE_SHORT)
    if write_path:
      self._write_char = write_path

  async def _find_service(self, device_path: str, uuid: str) -> str | None:
    introspection = await self._bus.introspect(BLUEZ, device_path)
    obj = self._bus.get_proxy_object(BLUEZ, device_path, introspection)
    props = obj.get_interface("org.freedesktop.DBus.Properties")
    services = await props.call_get("org.bluez.Device1", "UUIDs")
    if uuid not in list(services.value):
      return None
    tree = await self._bus.introspect(BLUEZ, device_path)
    # BlueZ nests services under device; walk children via ObjectManager is heavier — device/services resolved at connect
    return device_path + "/service0000"

  async def _find_char(self, service_path: str, uuid: str) -> str | None:
    try:
      introspection = await self._bus.introspect(BLUEZ, service_path)
    except Exception:
      return None
    for node in introspection.nodes:
      path = service_path.rstrip("/") + "/" + node
      try:
        intro = await self._bus.introspect(BLUEZ, path)
        obj = self._bus.get_proxy_object(BLUEZ, path, intro)
        props = obj.get_interface("org.freedesktop.DBus.Properties")
        got = await props.call_get("org.bluez.GattCharacteristic1", "UUID")
        if str(got.value).lower() == uuid.lower():
          return path
      except Exception:
        continue
    return None

  async def _start_notify(self, char_path: str) -> None:
    intro = await self._bus.introspect(BLUEZ, char_path)
    obj = self._bus.get_proxy_object(BLUEZ, char_path, intro)
    iface = obj.get_interface("org.bluez.GattCharacteristic1")

    def on_notify(values: "ay"):
      self._on_bytes(bytes(values))

    iface.on_properties_changed = lambda interface, changed, invalidated: None  # type: ignore
    await iface.call_start_notify()

  async def write(self, data: bytes) -> None:
    if not self._write_char or not self._bus:
      return
    intro = await self._bus.introspect(BLUEZ, self._write_char)
    obj = self._bus.get_proxy_object(BLUEZ, self._write_char, intro)
    iface = obj.get_interface("org.bluez.GattCharacteristic1")
    await iface.call_write_value(list(data), {})

  def stop(self) -> None:
    self.connected = False