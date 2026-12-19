"""V1G2 pairing persistence helpers (no cereal imports)."""
from __future__ import annotations

BLE_ADDRESS_PARAM = "V1G2BleAddress"


def clear_saved_v1_address(params) -> None:
  params.put(BLE_ADDRESS_PARAM, "")