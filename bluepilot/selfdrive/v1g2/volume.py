"""V1G2 ESP volume save/restore for low-speed zero-volume mode."""
from __future__ import annotations

import time

from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config, kph_to_ms
from openpilot.bluepilot.selfdrive.v1g2.esp import (
  encode_req_current_volume,
  encode_write_volume,
)


class ZeroVolumeController:
  """Drop V1G2 to volume 0 below a speed threshold; restore user's saved levels above."""

  WRITE_INTERVAL_S = 2.0

  def __init__(self) -> None:
    self.saved_main: int | None = None
    self.saved_mute: int | None = None
    self.zero_vol_active = False
    self._want_current_volume = False
    self._last_write_mono = 0.0

  def reset(self) -> None:
    self.saved_main = None
    self.saved_mute = None
    self.zero_vol_active = False
    self._want_current_volume = False
    self._last_write_mono = 0.0

  def on_connected(self) -> None:
    self._want_current_volume = True

  def on_ble_drop(self) -> None:
    self.zero_vol_active = False
    self._want_current_volume = False

  def note_device_volume(self, main_vol: int, mute_vol: int) -> None:
    main_vol = max(0, min(9, int(main_vol)))
    mute_vol = max(0, min(9, int(mute_vol)))
    was_wanting = self._want_current_volume
    self._want_current_volume = False
    if self.zero_vol_active:
      return
    if main_vol > 0:
      self.saved_main = main_vol
      self.saved_mute = mute_vol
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

    if self._want_current_volume and self._can_write(mono):
      self._mark_write(mono)
      return encode_req_current_volume()

    if not self._saved_ok():
      return None

    low_ms = kph_to_ms(cfg.zero_volume_speed_kph)
    high_ms = kph_to_ms(cfg.zero_volume_speed_kph + cfg.mute_hysteresis_kph)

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