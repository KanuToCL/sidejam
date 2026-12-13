"""Sidejam transport: library and routing, session lifetimes, live, render, listen."""

from datetime import datetime
import os
import secrets
from threading import Event, Lock, Thread
from time import monotonic

import numpy as np
from audio_io import (
    ROOT,
    TAKES,
    RATE,
    audio_worker,
    devices,
    output_routes,
    read,
    convert,
    record,
    saved_takes,
    sd,
)
from engine import check_engine, render
from effects import DSP, PlaybackFX
from live import jam, LiveMix
from models import inspect_model, scan_models
from metronome import Metronome

ROLES = (
    "bass",
    "drums",
    "other",
    "bass+drums",
    "bass+other",
    "drums+other",
    "bass+drums+other",
    "masked",
)


class Performance:
    def __init__(self, monitor=None):
        self._monitor = monitor
        self._closed = False
        self.inputs = devices("input") if monitor is None else {}
        self.outputs = output_routes() if monitor is None else {}
        self.takes = saved_takes(TAKES)
        self.ssh_host = os.environ.get("MRT3_SSH_HOST", "").strip()
        self.lock = Lock()
        self.stop = Event()
        self.external = []
        self.models = {}
        self.wav = None
        self.mix = LiveMix()
        self.fx = PlaybackFX()
        self.metronome = Metronome()
        self.busy = False
        self.status = "Ready"
        self.error = ""
        self.started = None
        self.worker = None

    def refresh_audio(self, force=False):
        with self.lock:
            if self.busy or self._closed or self._monitor is None:
                return None
            try:
                routes = self._monitor.refresh(force)
            except Exception:
                # The driver may already have assigned these indices elsewhere.
                self.inputs, self.outputs = {}, {}
                raise
            if routes is None:
                return None
            self.inputs, self.outputs = routes.inputs, routes.outputs
            return routes.snapshot()

    def catalog(self, extra=None):
        with self.lock:
            if self.busy:
                raise ValueError("Stop the session before changing models.")
            if extra:
                path = inspect_model(extra).path
                if path not in self.external:
                    self.external.append(path)
            models, errors = scan_models(ROOT)
            known = {m.path: m for m in models}
            for path in self.external:
                if path not in known:
                    try:
                        known[path] = inspect_model(path)
                    except ValueError as exc:
                        errors.append(f"{path.name}: {exc}")
            self.models = {str(path): m for path, m in known.items()}
            return dict(
                files=[
                    dict(id=k, name=m.path.name, precision=m.precision, size=m.size)
                    for k, m in self.models.items()
                ],
                selected=str(extra.resolve()) if extra else "",
                errors=errors,
            )

    def snapshot(self):
        with self.lock:
            return dict(
                busy=self.busy,
                status=self.status,
                error=self.error,
                time=monotonic() - self.started if self.started else 0,
                peaks=self.mix.peaks if self.busy else (0, 0),
                misses=self.mix.misses,
                ms=round(self.mix.frame_ms, 1),
                beat=self.metronome.beat if self.busy else 0,
                pulse=self.metronome.pulse,
            )

    def adjust_click(self, spec, restart=False):
        with self.lock:
            if self.busy and not self._closed:
                self.metronome.update(spec)
                if restart:
                    self.metronome.reset()

    def start(self, spec):
        with self.lock:
            if self._closed:
                raise ValueError("The audio session is closed.")
            if self.busy:
                raise ValueError("Stop the current session first.")
            mode = spec["mode"]
            live = mode in ("live", "loop")
            if mode != "listen":
                if spec.get("model") not in self.models:
                    raise ValueError("Select an MRT3 GGUF from the model menu first.")
                remote = live and spec.get("remote") is True
                if remote and not self.ssh_host:
                    raise ValueError("Set MRT3_SSH_HOST and restart to enable SSH.")
                check_engine(live=live, remote=remote)
            if (live or mode == "listen") and not DSP.is_file():
                raise ValueError("Missing dsp/jamfx.dll. Build the playback FX first.")
            self.mix = LiveMix()
            self.fx = PlaybackFX()
            self.metronome = Metronome()
            if spec.get("metronome"):
                self.metronome.update(spec["metronome"])
            if spec.get("fx"):
                self.fx.update(spec["fx"])
            self.mix.update(spec["levels"][:3])
            self.stop.clear()
            self.started = None
            self.status = "Preparing"
            self.error = ""
            self.busy = True
            self.worker = Thread(
                target=self._perform, args=(spec, self.wav), daemon=True
            )
            self.worker.start()

    def close(self):
        with self.lock:
            if self._closed:
                return
            self._closed = True
            self.stop.set()
        if self.worker:
            self.worker.join()
        if self._monitor is not None:
            self._monitor.close()

    def _active(self, name):
        self.status = name
        if not self.started:
            self.started = monotonic()

    def _perform(self, spec, wav):
        try:
            with audio_worker():
                if spec["mode"] == "listen":
                    self._listen(spec)
                else:
                    self._generate(spec, wav)
        except Exception as exc:
            self.error = str(exc) or "Audio session failed."
        finally:
            with self.lock:
                if self.stop.is_set():
                    self.error = ""
                self.started = None
                self.status = "Ready" if not self.error else "Stopped"
                self.busy = False

    def _generate(self, spec, wav):
        mode = spec["mode"]
        path = self.models[spec["model"]].path
        inspect_model(path)
        if spec["role"] not in ROLES:
            raise ValueError("Invalid accompaniment choice.")
        settings = (spec["style"], spec["role"], secrets.randbits(30), path)
        source = self.inputs.get(spec["input"])
        if mode in ("live", "loop", "mic") and source is None:
            raise ValueError("Choose an input in settings.")
        if mode in ("loop", "wav") and not wav:
            raise ValueError("Choose a WAV first.")
        if mode in ("live", "loop"):
            target = self.outputs.get(spec["output"])
            if not target:
                raise ValueError("Choose an output in settings.")
            delay = int(spec["levels"][3])
            if delay not in range(80, 361, 40):
                raise ValueError("Choose a buffer from 80 to 360 ms.")
            self.status = "Loading"
            with self.fx.open(target.rate):
                jam(
                    settings,
                    source,
                    target,
                    delay // 40,
                    self.ssh_host if spec.get("remote") is True else "",
                    self.stop,
                    lambda msg: self._active("Live"),
                    read(wav) if mode == "loop" else None,
                    self.mix,
                    self.fx,
                    metronome=self.metronome,
                )
            return
        seconds = int(spec["seconds"])
        if seconds not in (4, 8, 12, 16, 30, 60):
            raise ValueError("Invalid take duration.")
        if mode == "mic":
            self._active("Recording")
            audio = record(source, seconds, self.stop)
        elif mode in ("wav", "demo"):
            track = wav if mode == "wav" else ROOT / "Chords.wav"
            if not track.is_file():
                raise ValueError(f"Missing {track.name}. Choose a different WAV.")
            audio = read(track)
        elif mode == "text":
            audio = None
        else:
            raise ValueError("Invalid take source.")
        if self.stop.is_set():
            return
        self._active("Rendering")
        folder = TAKES / datetime.now().strftime("%Y-%m-%d %H-%M-%S-%f")
        folder.mkdir(parents=True)
        result = render(settings, folder, audio, seconds, self.stop)
        if result:
            self.takes = saved_takes(TAKES)

    def _listen(self, spec):
        target = self.outputs.get(spec["output"])
        if not target:
            raise ValueError("Choose an output in settings.")
        path = self.takes.get(spec["take"])
        if not path:
            raise ValueError("Choose a saved take.")
        if spec["part"]:
            path = path.with_name("Part.wav")
        audio = convert(read(path), RATE, target.rate)
        if audio.ndim == 1:
            audio = np.repeat(audio[:, None], 2, axis=1)
        block = target.rate // 25
        buffer = np.empty((block, target.channels), "f")
        self.metronome.prepare(target.rate)
        with (
            self.fx.open(target.rate),
            sd.OutputStream(
                device=target.index,
                samplerate=target.rate,
                channels=target.channels,
                dtype="float32",
            ) as output,
        ):
            self._active("Playing")
            for pos in range(0, len(audio), block):
                if self.stop.is_set():
                    break
                x = np.ascontiguousarray(
                    audio[pos : pos + block] * 0.55, dtype="float32"
                )
                self.fx.process(x)
                self.metronome.process(x)
                target.write(buffer[: len(x)], x)
                output.write(buffer[: len(x)])
            if not self.stop.is_set():
                for tail in self.fx.tails():
                    if self.stop.is_set():
                        break
                    target.write(buffer, tail)
                    output.write(buffer)
