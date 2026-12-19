"""BLE transport to V1G2 via BlueZ D-Bus on hci0."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import queue
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openpilot.bluepilot.selfdrive.v1g2.bluez_helpers import (
  DEVICE_IFACE,
  GATT_CHAR_IFACE,
  PROPERTIES_IFACE,
  SERVICE_UUID_V1,
  device_services_resolved,
  find_v1_device,
  normalize_mac,
  normalize_uuid,
  notify_bytes_from_properties_changed,
  variant_value,
  pick_write_characteristic,
  resolve_gatt_characteristics,
)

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
OM_PATH = "/"

DISCOVERY_TIMEOUT_S = 90.0
SERVICES_RESOLVED_TIMEOUT_S = 30.0
BACKOFF_S = (2.0, 5.0)

logger = logging.getLogger(__name__)

SaveAddressFn = Callable[[str], None]
GetAddressFn = Callable[[], str]
IsEnabledFn = Callable[[], bool]


class V1BleTransport:
  """Thread-backed BlueZ client; rx via :attr:`rx_queue`, tx via :meth:`send`."""

  def __init__(self) -> None:
    self.rx_queue: queue.Queue[bytes] = queue.Queue()
    self.connected = False
    self._loop: asyncio.AbstractEventLoop | None = None
    self._thread: threading.Thread | None = None
    self._shutdown = threading.Event()
    self._session_stop = asyncio.Event()
    self._config_nonce = 0
    self._write_chars: dict[str, str] = {}
    self._prop_callbacks: list = []
    self._session_bus: Any = None
    self._is_enabled: IsEnabledFn = lambda: True
    self._get_address: GetAddressFn = lambda: ""
    self._save_address: SaveAddressFn = lambda _a: None
    self._last_watched_address = ""

  def configure(
    self,
    *,
    is_enabled: IsEnabledFn,
    get_address: GetAddressFn,
    save_address: SaveAddressFn,
  ) -> None:
    self._is_enabled = is_enabled
    self._get_address = get_address
    self._save_address = save_address

  def bump_config(self) -> None:
    """Call when ``V1G2BleAddress`` or enablement changes outside the BLE thread."""
    self._config_nonce += 1
    loop = self._loop
    stop_evt = self._session_stop
    if loop is None or loop.is_closed() or stop_evt is None:
      return
    try:
      loop.call_soon_threadsafe(stop_evt.set)
    except RuntimeError:
      pass

  def start(self) -> None:
    if self._thread and self._thread.is_alive():
      return
    self._shutdown.clear()
    self._thread = threading.Thread(target=self._thread_main, name="v1g2-ble", daemon=True)
    self._thread.start()

  def stop(self) -> None:
    self._shutdown.set()
    self.bump_config()
    if self._thread:
      self._thread.join(timeout=8.0)

  def send(self, data: bytes) -> bool:
    if not self.connected or not self._loop:
      return False
    future = asyncio.run_coroutine_threadsafe(self._async_write(data), self._loop)
    try:
      future.result(timeout=8.0)
      return True
    except Exception:
      logger.warning("V1 BLE write failed", exc_info=True)
      return False

  def _thread_main(self) -> None:
    try:
      asyncio.run(self._outer_loop())
    except Exception:
      logger.exception("V1 BLE thread exited")
    finally:
      self.connected = False

  async def _outer_loop(self) -> None:
    try:
      from dbus_next.aio import MessageBus
      from dbus_next.constants import BusType
    except ImportError:
      logger.warning("dbus_next unavailable; V1 BLE disabled")
      return

    backoff_idx = 0
    while not self._shutdown.is_set():
      if not self._is_enabled():
        self.connected = False
        await asyncio.sleep(0.5)
        continue

      try:
        bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
      except Exception:
        logger.warning("system D-Bus unavailable")
        await asyncio.sleep(BACKOFF_S[min(backoff_idx, 1)])
        backoff_idx = min(backoff_idx + 1, 1)
        continue

      self._loop = asyncio.get_running_loop()
      self._session_bus = bus
      self._session_stop = asyncio.Event()
      try:
        await self._session(bus)
        backoff_idx = 0
      except asyncio.CancelledError:
        raise
      except Exception:
        logger.exception("V1 BLE session error")
        backoff_idx = min(backoff_idx + 1, 1)
      finally:
        self.connected = False
        self._write_chars = {}
        self._prop_callbacks = []
        self._session_bus = None
        self._loop = None
        try:
          bus.disconnect()
        except Exception:
          pass

      if self._shutdown.is_set() or not self._is_enabled():
        continue
      delay = BACKOFF_S[min(backoff_idx, len(BACKOFF_S) - 1)]
      await asyncio.sleep(delay)

  async def _session(self, bus) -> None:
    nonce_at_start = self._config_nonce
    self._last_watched_address = self._get_address()

    device_path, mac = await self._discover_device(bus)
    if device_path is None or self._shutdown.is_set() or not self._is_enabled():
      return
    if self._config_nonce != nonce_at_start:
      return

    if not self._get_address() and mac:
      self._save_address(mac)
      self._last_watched_address = mac

    await self._connect_and_gatt(bus, device_path)
    if not self.connected:
      return

    await self._watch_until_drop(bus, device_path, nonce_at_start)

  async def _ensure_adapter_powered(self, bus) -> None:
    """BlueZ leaves hci0 Powered=false when Companion Bluetooth never enabled it."""
    try:
      from dbus_next import Variant
    except ImportError:
      return
    try:
      intro = await bus.introspect(BLUEZ, ADAPTER)
      adapter = bus.get_proxy_object(BLUEZ, ADAPTER, intro)
      props = adapter.get_interface(PROPERTIES_IFACE)
      try:
        powered = variant_value(await props.call_get("org.bluez.Adapter1", "Powered"))
        if powered is True:
          return
      except Exception:
        pass
      await props.call_set("org.bluez.Adapter1", "Powered", Variant("b", True))
    except Exception:
      logger.debug("V1G2: could not power hci0 adapter", exc_info=True)

  async def _discover_device(self, bus) -> tuple[str | None, str | None]:
    await self._ensure_adapter_powered(bus)
    objects = await self._get_managed_objects(bus)
    saved = self._get_address()
    path, mac = find_v1_device(objects, saved_address=saved, service_uuid=SERVICE_UUID_V1)
    if path:
      return path, mac

    return await self._discovery_scan(bus, saved)

  async def _discovery_scan(self, bus, saved_address: str) -> tuple[str | None, str | None]:
    intro = await bus.introspect(BLUEZ, ADAPTER)
    adapter = bus.get_proxy_object(BLUEZ, ADAPTER, intro).get_interface("org.bluez.Adapter1")
    discovery = False
    try:
      from dbus_next import Variant
      with contextlib.suppress(Exception):
        await adapter.call_set_discovery_filter({"Transport": Variant("s", "le")})
      await adapter.call_start_discovery()
      discovery = True
      deadline = time.monotonic() + DISCOVERY_TIMEOUT_S
      while time.monotonic() < deadline:
        if self._shutdown.is_set() or not self._is_enabled() or self._session_stop.is_set():
          break
        objects = await self._get_managed_objects(bus)
        path, mac = find_v1_device(objects, saved_address=saved_address, service_uuid=SERVICE_UUID_V1)
        if path:
          if not saved_address and mac:
            self._save_address(mac)
          return path, mac
        await asyncio.sleep(0.5)
    finally:
      if discovery:
        with contextlib.suppress(Exception):
          await adapter.call_stop_discovery()
    return None, None

  async def _connect_and_gatt(self, bus, device_path: str) -> None:
    await self._ensure_adapter_powered(bus)
    intro = await bus.introspect(BLUEZ, device_path)
    dev = bus.get_proxy_object(BLUEZ, device_path, intro)
    dev_iface = dev.get_interface(DEVICE_IFACE)
    await dev_iface.call_connect()

    if not await self._wait_services_resolved(bus, device_path):
      return

    objects = await self._get_managed_objects(bus)
    all_uuids = [CHAR_NOTIFY_SHORT, CHAR_NOTIFY_LONG, CHAR_WRITE_SHORT, CHAR_WRITE_LONG]
    chars = resolve_gatt_characteristics(objects, device_path, all_uuids)
    if not chars:
      logger.warning("V1G2: no GATT characteristics under %s", device_path)
      return

    notify_keys = [normalize_uuid(CHAR_NOTIFY_SHORT), normalize_uuid(CHAR_NOTIFY_LONG)]
    self._write_chars = chars
    self._prop_callbacks = []

    for key in notify_keys:
      char_path = chars.get(key)
      if not char_path:
        continue
      await self._subscribe_notify(bus, char_path)

    self.connected = True

  async def _wait_services_resolved(self, bus, device_path: str) -> bool:
    deadline = time.monotonic() + SERVICES_RESOLVED_TIMEOUT_S
    while time.monotonic() < deadline:
      if self._session_stop.is_set() or self._shutdown.is_set():
        return False
      objects = await self._get_managed_objects(bus)
      if device_services_resolved(objects, device_path):
        return True
      await asyncio.sleep(0.3)
    return False

  async def _subscribe_notify(self, bus, char_path: str) -> None:
    intro = await bus.introspect(BLUEZ, char_path)
    proxy = bus.get_proxy_object(BLUEZ, char_path, intro)
    char_iface = proxy.get_interface(GATT_CHAR_IFACE)
    props = proxy.get_interface(PROPERTIES_IFACE)

    def on_props_changed(interface, changed, _invalidated):
      data = notify_bytes_from_properties_changed(interface, changed)
      if data:
        self.rx_queue.put(data)

    props.on_properties_changed(on_props_changed)  # type: ignore[attr-defined]
    self._prop_callbacks.append((props, on_props_changed))
    await char_iface.call_start_notify()

  async def _watch_until_drop(self, bus, device_path: str, nonce_at_start: int) -> None:
    intro = await bus.introspect(BLUEZ, device_path)
    dev = bus.get_proxy_object(BLUEZ, device_path, intro)
    props = dev.get_interface(PROPERTIES_IFACE)

    disconnect_evt = asyncio.Event()

    def on_dev_changed(interface, changed, _invalidated):
      if interface != DEVICE_IFACE or "Connected" not in changed:
        return
      if variant_value(changed["Connected"]) is False:
        disconnect_evt.set()

    props.on_properties_changed(on_dev_changed)  # type: ignore[attr-defined]

    while not self._shutdown.is_set() and self._is_enabled():
      if self._config_nonce != nonce_at_start:
        current = self._get_address()
        if current != self._last_watched_address:
          self._last_watched_address = current
          await self._try_disconnect_device(bus, device_path)
          return
      if self._session_stop.is_set():
        await self._try_disconnect_device(bus, device_path)
        return
      if disconnect_evt.is_set():
        self.connected = False
        return
      await asyncio.sleep(0.25)

  async def _try_disconnect_device(self, bus, device_path: str) -> None:
    self.connected = False
    try:
      intro = await bus.introspect(BLUEZ, device_path)
      dev = bus.get_proxy_object(BLUEZ, device_path, intro).get_interface(DEVICE_IFACE)
      await dev.call_disconnect()
    except Exception:
      pass

  async def _async_write(self, data: bytes) -> None:
    if not self._write_chars:
      return
    char_path = pick_write_characteristic(
      self._write_chars, len(data), CHAR_WRITE_SHORT, CHAR_WRITE_LONG,
    )
    if not char_path or not self._session_bus:
      return
    intro = await self._session_bus.introspect(BLUEZ, char_path)
    iface = self._session_bus.get_proxy_object(BLUEZ, char_path, intro).get_interface(GATT_CHAR_IFACE)
    await iface.call_write_value(bytes(data), {})

  async def _get_managed_objects(self, bus) -> dict:
    intro = await bus.introspect(BLUEZ, OM_PATH)
    om = bus.get_proxy_object(BLUEZ, OM_PATH, intro).get_interface("org.freedesktop.DBus.ObjectManager")
    return await om.call_get_managed_objects()