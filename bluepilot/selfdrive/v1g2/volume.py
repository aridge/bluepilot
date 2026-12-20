"""V1G2 ESP volume save/restore for low-speed zero-volume mode."""
from __future__ import annotations

import time

from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config, kph_to_ms
from openpilot.bluepilot.selfdrive.v1g2.esp import (
  encode_req_current_volume,
  encode_write_volume,
)

SAVED_MAIN_VOLUME_PARAM = "V1G2SavedMainVolume"
SAVED_MUTE_VOLUME_PARAM = "V1G2SavedMuteVolume"
VOLUME_REFRESH_INTERVAL_S = 30.0


class ZeroVolumeController:
  """Drop V1G2 to volume 0 below a speed threshold; restore user's saved levels above."""

  WRITE_INTERVAL_S = 2.0

  def __init__(self, params=None) -> None:
    self._params = params
    self.saved_main: int | None = None
    self.saved_mute: int | None = None
    self.zero_vol_active = False
    self._want_current_volume = False
    self._last_write_mono = 0.0
    self._last_refresh_mono = 0.0
    self._last_device_main: int | None = None
    self._load_persisted()

  def reset(self) -> None:
    self.zero_vol_active = False
    self._want_current_volume = False
    self._last_write_mono = 0.0
    self._last_refresh_mono = 0.0
    self._last_device_main = None
    self.saved_main = None
    self.saved_mute = None
    self._load_persisted()

  def on_connected(self) -> None:
    self._want_current_volume = True

  def on_ble_drop(self) -> None:
    self.zero_vol_active = False
    self._want_current_volume = False

  def _load_persisted(self) -> None:
    if self._params is None:
      return
    main = int(self._params.get(SAVED_MAIN_VOLUME_PARAM) or 0)
    mute = int(self._params.get(SAVED_MUTE_VOLUME_PARAM) or 0)
    if main > 0:
      self.saved_main = max(1, min(9, main))
      self.saved_mute = max(0, min(9, mute))

  def _persist_saved(self) -> None:
    if self._params is None or self.saved_main is None or self.saved_main <= 0:
      return
    mute = self.saved_mute if self.saved_mute is not None else 0
    self._params.put(SAVED_MAIN_VOLUME_PARAM, int(self.saved_main), block=False)
    self._params.put(SAVED_MUTE_VOLUME_PARAM, int(mute), block=False)

  def note_device_volume(self, main_vol: int, mute_vol: int) -> None:
    main_vol = max(0, min(9, int(main_vol)))
    mute_vol = max(0, min(9, int(mute_vol)))
    was_wanting = self._want_current_volume
    self._want_current_volume = False
    self._last_device_main = main_vol
    if self.zero_vol_active:
      return
    if main_vol > 0:
      self.saved_main = main_vol
      self.saved_mute = mute_vol
      self._persist_saved()
      if was_wanting:
        # Allow zero-volume write on the same tick after learning current volume.
        self._last_write_mono = 0.0
    elif self.saved_main is None:
      return

  def ingest_volume_response(self, main_vol: int, mute_vol: int) -> None:
    self.note_device_volume(main_vol, mute_vol)

  def _can_write(self, mono: float) -> bool:
    return (mono - self._last_write_mono) >= self.WRITE_INTERVAL_S

  def _mark_write(self, mono: float) -> None:
    self._last_write_mono = mono

  def _saved_ok(self) -> bool:
    return self.saved_main is not None and self.saved_main > 0

  def restore_packet(self) -> bytes | None:
    if not self._saved_ok():
      self.zero_vol_active = False
      return None
    main, mute = self.saved_main, self.saved_mute if self.saved_mute is not None else 0
    self.zero_vol_active = False
    return encode_write_volume(main, mute)

  def _handle_device_at_zero_after_reconnect(
    self,
    cfg: V1G2Config,
    v_ego: float,
    mono: float,
  ) -> bytes | None:
    if not self._saved_ok() or self.zero_vol_active or self._last_device_main != 0:
      return None
    low_ms = kph_to_ms(cfg.zero_volume_speed_kph)
    high_ms = kph_to_ms(cfg.zero_volume_speed_kph + cfg.mute_hysteresis_kph)
    if v_ego > high_ms:
      if not self._can_write(mono):
        return None
      self._mark_write(mono)
      return self.restore_packet()
    if v_ego <= low_ms:
      self.zero_vol_active = True
    return None

  def update(
    self,
    cfg: V1G2Config,
    v_ego: float,
    *,
    connected: bool,
    now: float | None = None,
  ) -> bytes | None:
    if not connected or not cfg.enabled or cfg.zero_volume_speed_kph <= 0:
      if self.zero_vol_active:
        return self.restore_packet()
      return None

    mono = now if now is not None else time.monotonic()
    low_ms = kph_to_ms(cfg.zero_volume_speed_kph)
    high_ms = kph_to_ms(cfg.zero_volume_speed_kph + cfg.mute_hysteresis_kph)

    if self._want_current_volume and self._can_write(mono):
      self._mark_write(mono)
      return encode_req_current_volume()

    reconnect_restore = self._handle_device_at_zero_after_reconnect(cfg, v_ego, mono)
    if reconnect_restore is not None:
      return reconnect_restore

    if (
      self._saved_ok()
      and not self.zero_vol_active
      and not self._want_current_volume
      and v_ego > high_ms
      and (mono - self._last_refresh_mono) >= VOLUME_REFRESH_INTERVAL_S
      and self._can_write(mono)
    ):
      self._last_refresh_mono = mono
      self._mark_write(mono)
      return encode_req_current_volume()

    if not self._saved_ok():
      return None

    if not self.zero_vol_active and v_ego <= low_ms:
      if not self._can_write(mono):
        return None
      self._mark_write(mono)
      self.zero_vol_active = True
      return encode_write_volume(0, 0)

    if self.zero_vol_active and v_ego > high_ms:
      if not self._can_write(mono):
        return None
      self._mark_write(mono)
      return self.restore_packet()

    return None

  def disable_restore(self) -> bytes | None:
    if self.zero_vol_active:
      return self.restore_packet()
    return None