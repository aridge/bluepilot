"""BluePilot-owned V1G2 auto-mute with hysteresis."""
from __future__ import annotations

import time

from openpilot.bluepilot.selfdrive.v1g2.config import V1G2Config, kph_to_ms


class AutoMuteController:
  """Request mute when below speed limit + offset; debounce command spam."""

  def __init__(self):
    self._bp_wants_mute = False
    self._last_command: str | None = None
    self._last_command_mono = 0.0
    self._command_interval_s = 2.0

  @property
  def bp_wants_mute(self) -> bool:
    return self._bp_wants_mute

  def reset(self) -> None:
    self._bp_wants_mute = False
    self._last_command = None

  def update(
    self,
    cfg: V1G2Config,
    v_ego: float,
    speed_limit_kph: float | None,
    *,
    has_active_alert: bool = False,
    v1_soft_muted: bool = False,
    now: float | None = None,
  ) -> str | None:
    """Return 'mute_on', 'mute_off', or None (no command)."""
    mono = now if now is not None else time.monotonic()
    if not cfg.auto_mute:
      self._bp_wants_mute = False
      return self._maybe_mute_off(v1_soft_muted, mono)

    threshold_ms: float | None = None
    if speed_limit_kph is not None and speed_limit_kph > 0:
      threshold_ms = kph_to_ms(speed_limit_kph + cfg.mute_offset_kph)
    elif cfg.mute_fallback_kph > 0:
      threshold_ms = kph_to_ms(cfg.mute_fallback_kph)

    if threshold_ms is None:
      self._bp_wants_mute = False
      return self._maybe_mute_off(v1_soft_muted, mono)

    enter_ms = threshold_ms
    exit_ms = kph_to_ms((speed_limit_kph or cfg.mute_fallback_kph) + cfg.mute_offset_kph + cfg.mute_hysteresis_kph)

    if not self._bp_wants_mute and v_ego <= enter_ms:
      self._bp_wants_mute = True
    elif self._bp_wants_mute and v_ego > exit_ms:
      self._bp_wants_mute = False

    if self._bp_wants_mute and has_active_alert and not v1_soft_muted:
      return self._maybe_command("mute_on", mono)
    if not self._bp_wants_mute and v1_soft_muted:
      return self._maybe_mute_off(True, mono)
    return None

  def _maybe_mute_off(self, v1_soft_muted: bool, mono: float) -> str | None:
    if not v1_soft_muted:
      return None
    return self._maybe_command("mute_off", mono)

  def _maybe_command(self, cmd: str, mono: float) -> str | None:
    if self._last_command == cmd and (mono - self._last_command_mono) < self._command_interval_s:
      return None
    self._last_command = cmd
    self._last_command_mono = mono
    return cmd


def jbv1_mute_allowed(cfg: V1G2Config, command: str) -> bool:
  """When BluePilot owns muting, optionally block proxied phone mute commands."""
  if not cfg.block_jbv1_mute or not cfg.auto_mute:
    return True
  return command not in ("mute_on", "mute_off")