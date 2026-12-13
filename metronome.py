"""Playback-only click: immutable controls, presynthesized voices, device-rate clock."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class _Settings:
    enabled: bool = False
    tempo: int = 1200  # tenths of a beat per minute
    beats: int = 4
    division: int = 1
    accent: bool = True
    tone: str = "wood"
    gain: float = 10 ** (-18 / 20)


def _validate(*, enabled, bpm, beats, unit, division, accent, tone, level):
    # BPM always counts the selected beat; the written denominator is a label.
    if not (
        type(enabled) is bool
        and type(accent) is bool
        and type(bpm) in (float, int)
        and 30 <= bpm <= 300
        and abs(bpm - round(bpm, 1)) < 1e-9
        and type(beats) is int
        and 1 <= beats <= 12
        and type(unit) is int
        and unit in (2, 4, 8, 16)
        and type(division) is int
        and 1 <= division <= 4
        and type(tone) is str
        and tone in ("wood", "click", "beep")
        and type(level) in (float, int)
        and -60 <= level <= 0
    ):
        raise ValueError("Invalid metronome settings.")
    gain = 0.0 if level == -60 else 10 ** (level / 20)
    return _Settings(enabled, round(bpm * 10), beats, division, accent, tone, gain)


def _click(rate, pitch, duration, overtone, decay):
    """Peak-normalized stereo burst with a short raised-cosine attack and release."""
    count = round(rate * duration)
    t = (np.arange(count) + 0.5) / rate
    phase = (2 * np.pi * pitch) * t
    y = (np.sin(phase) + overtone * np.sin(phase * 1.65)) * np.exp(-decay * t)
    edge = np.minimum(t / 0.0007, (count / rate - t) / 0.003)
    y *= np.sin(np.minimum(edge, 1) * (np.pi / 2)) ** 2
    y /= np.max(np.abs(y))
    return np.column_stack((y, y)).astype(np.float32)


class Metronome:
    """One clock per transport. Only the playback thread touches audio state.

    UI: update(spec), reset(), beat (one-based or zero), pulse (enabled beat
    count since prepare, excluding subdivisions). Worker: prepare, then process.
    """

    def __init__(self):
        self._settings = _Settings()
        self._period = 0
        self._last = -1
        self._seen = self._request = None
        self.pulse = 0

    def update(self, spec):
        """Validate on the UI thread, then publish a single immutable snapshot."""
        try:
            self._settings = _validate(**spec)
        except TypeError as exc:
            raise ValueError("Expected a complete metronome settings object.") from exc

    def prepare(self, rate):
        """Synthesize the three timbres and their accents before the stream opens."""
        if (
            type(rate) not in (int, float)
            or not 8000 <= rate <= 384000
            or rate != int(rate)
        ):
            raise ValueError("Expected an integer device sample rate.")
        rate = int(rate)
        self._sounds = {}
        for accent, factor in ((False, 1.0), (True, 1.3)):
            self._sounds["wood", accent] = _click(rate, 820 * factor, 0.021, 0.46, 175)
            self._sounds["click", accent] = _click(rate, 1580 * factor, 0.009, 0.7, 350)
            self._sounds["beep", accent] = _click(rate, 680 * factor, 0.028, 0, 30)
        self._scratch = np.empty_like(self._sounds["beep", False])
        self._period = 600 * rate
        self._last = -1
        self.pulse = 0
        self.reset()

    def reset(self):
        """Request a downbeat at the first sample of the next nonempty block."""
        self._request = object()

    @property
    def beat(self):
        settings = self._settings
        if not settings.enabled or self._last < 0:
            return 0
        return (self._last // self._period) % settings.beats + 1

    def process(self, stereo):
        """Mix clicks in place, last in the playback chain. Never feed these to ML."""
        if not self._period:
            raise RuntimeError("Call prepare(rate) before playback.")
        if (
            not isinstance(stereo, np.ndarray)
            or stereo.dtype != np.float32
            or stereo.ndim != 2
            or stereo.shape[1] != 2
            or not stereo.flags.writeable
        ):
            raise ValueError("Expected a writable float32 stereo block.")
        if not len(stereo):
            return
        settings = self._settings
        request = self._request
        if request is not self._seen:
            self._seen = request
            self._next, self._last, self._tail = 0, -1, None

        # Integer phase: tempo ticks per sample, 600*rate ticks per beat. Every
        # allowed subdivision divides the period exactly, including triplets.
        start, previous = self._next, self._last
        self._next = start + len(stereo) * settings.tempo
        self._last = self._next - settings.tempo
        if settings.enabled:
            self.pulse += self._last // self._period - previous // self._period
        if not settings.enabled or not settings.gain:
            self._tail = None
            return

        spacing = self._period // settings.division
        event = (previous // spacing + 1) * spacing
        cursor = 0
        while event <= self._last:
            # First sample at or after the boundary, even across a tempo edit.
            index = max(0, -((start - event) // settings.tempo))
            self._mix(stereo, cursor, index)
            beat, fraction = divmod(event, self._period)
            downbeat = not fraction and settings.accent and beat % settings.beats == 0
            self._tail = self._sounds[settings.tone, downbeat]
            weight = (
                0.4 if fraction else 0.7 if settings.accent and not downbeat else 1.0
            )
            self._gain = settings.gain * weight
            cursor = index
            event += spacing
        self._mix(stereo, cursor, len(stereo))

    def _mix(self, stereo, start, stop):
        if self._tail is None or start == stop:
            return
        n = min(len(self._tail), stop - start)
        scratch = self._scratch[:n]
        np.multiply(self._tail[:n], self._gain, out=scratch)
        target = stereo[start : start + n]
        target += scratch
        np.clip(target, -0.98, 0.98, out=target)
        self._tail = self._tail[n:] if n < len(self._tail) else None
