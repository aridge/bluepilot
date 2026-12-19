"""Pure helpers for BlueZ ObjectManager / GATT parsing (unit-testable without D-Bus)."""
from __future__ import annotations

SERVICE_UUID_V1 = "92a0aff4-9e05-11e2-aa59-f23c91aec05e"

DEVICE_IFACE = "org.bluez.Device1"
GATT_CHAR_IFACE = "org.bluez.GattCharacteristic1"
PROPERTIES_IFACE = "org.freedesktop.DBus.Properties"


def normalize_uuid(uuid: str) -> str:
  return uuid.replace("-", "").lower()


def normalize_mac(address: str) -> str:
  return address.strip().upper().replace("-", ":")


def variant_value(val):
  if val is None:
    return None
  if hasattr(val, "value"):
    return val.value
  return val


def iface_prop(interfaces: dict, iface: str, key: str, default=None):
  block = interfaces.get(iface) or {}
  return variant_value(block.get(key, default))


def notify_bytes_from_properties_changed(interface: str, changed: dict) -> bytes | None:
  if interface != GATT_CHAR_IFACE or "Value" not in changed:
    return None
  raw = variant_value(changed["Value"])
  if raw is None:
    return None
  return bytes(raw)


def find_v1_device(
  managed_objects: dict,
  *,
  saved_address: str = "",
  service_uuid: str = SERVICE_UUID_V1,
) -> tuple[str | None, str | None]:
  """Return (device_path, mac) for saved address or first device advertising service_uuid."""
  want_mac = normalize_mac(saved_address) if saved_address else ""
  want_svc = normalize_uuid(service_uuid)
  fallback: tuple[str | None, str | None] = (None, None)

  for path, interfaces in managed_objects.items():
    if DEVICE_IFACE not in interfaces:
      continue
    addr = normalize_mac(str(iface_prop(interfaces, DEVICE_IFACE, "Address", "") or ""))
    if not addr:
      continue
    uuids = iface_prop(interfaces, DEVICE_IFACE, "UUIDs", []) or []
    uuid_set = {normalize_uuid(str(u)) for u in uuids}
    if want_mac and addr == want_mac:
      return path, addr
    if want_svc in uuid_set and fallback[0] is None:
      fallback = (path, addr)

  if want_mac:
    return None, None
  return fallback


def resolve_gatt_characteristics(
  managed_objects: dict,
  device_path: str,
  char_uuids: list[str],
) -> dict[str, str]:
  """Map normalized UUID (lowercase, no dashes) -> characteristic object path."""
  root = device_path.rstrip("/")
  wants = {normalize_uuid(u): u for u in char_uuids}
  found: dict[str, str] = {}

  for path, interfaces in managed_objects.items():
    if GATT_CHAR_IFACE not in interfaces:
      continue
    if not str(path).startswith(root + "/"):
      continue
    uuid = normalize_uuid(str(iface_prop(interfaces, GATT_CHAR_IFACE, "UUID", "") or ""))
    if uuid in wants and uuid not in found:
      found[uuid] = str(path)
  return found


def pick_write_characteristic(
  chars: dict[str, str],
  payload_len: int,
  short_uuid: str,
  long_uuid: str,
) -> str | None:
  short_k = normalize_uuid(short_uuid)
  long_k = normalize_uuid(long_uuid)
  if payload_len > 20 and long_k in chars:
    return chars[long_k]
  if short_k in chars:
    return chars[short_k]
  return chars.get(long_k)


def device_connected(managed_objects: dict, device_path: str) -> bool:
  interfaces = managed_objects.get(device_path) or {}
  return bool(iface_prop(interfaces, DEVICE_IFACE, "Connected", False))


def device_services_resolved(managed_objects: dict, device_path: str) -> bool:
  interfaces = managed_objects.get(device_path) or {}
  return bool(iface_prop(interfaces, DEVICE_IFACE, "ServicesResolved", False))