"""Bounded full-duplex bridge. Never save microphone samples."""

from queue import Queue, Empty, Full
from time import perf_counter
from threading import Thread
import numpy as np
from audio_io import sd, convert, RATE, OutputRoute
from engine import streaming, send_frame, receive_frame


class LiveMix:
    """Atomically exchange three linear gains and a meter snapshot per block."""

    def __init__(self):
        self.gains = (1.0, 0.32, 0.55)
        self.peaks = (0.0, 0.0)
        self.misses = 0
        self.frame_ms = 0.0

    def update(self, levels):
        source, loop, wet = levels
        if not (-30 <= source <= 12 and -30 <= loop <= 0 and -30 <= wet <= 0):
            raise ValueError("Gain out of range")
        self.gains = tuple(0.0 if db == -30 else 10 ** (db / 20) for db in levels)


def loop_block(track, start, count):
    """Silence before playback, then wrap even for loops shorter than a block."""
    indices = np.arange(start, start + count)
    block = track[indices % len(track)]
    block[indices < 0] = 0
    return block


def jam(
    settings,
    source,
    speakers: OutputRoute,
    delay,
    host,
    stop,
    status,
    loop=None,
    mix=None,
    post=None,
    metronome=None,
):
    mix = mix or LiveMix()
    src, rate = source
    if rate != speakers.rate or rate % 25:
        raise ValueError("Choose devices on the same clock at 44.1 or 48 kHz.")
    sd.check_output_settings(
        speakers.index, speakers.channels, "float32", samplerate=rate
    )
    stereo = np.empty((rate // 25, 2), dtype="float32")
    if metronome is not None:
        metronome.prepare(rate)
    incoming = Queue(3)
    pending = Queue(delay)
    ready = {}
    tick = misses = 0
    if loop is not None:
        loop = convert(loop, RATE, rate)
        if loop.ndim == 1:
            loop = loop[:, None]
        loop = loop / max(0.05, np.max(np.abs(loop)))

    def callback(indata, outdata, frames, timing, flags):
        nonlocal tick, misses
        if stop.is_set():
            outdata.fill(0)
            raise sd.CallbackStop
        gain, loop_gain, jam_gain = mix.gains
        result = ready.pop(tick, None)
        if result is not None:
            np.multiply(result, jam_gain, out=stereo)
            np.clip(stereo, -0.85, 0.85, out=stereo)
        else:
            stereo.fill(0)
            if tick >= delay:
                misses += 1
        mic = indata[:, 0] * gain
        # Post-ML return only. Keep the dry capture for the model, not the mix.
        if post is not None:
            post.process(stereo,mic)
        jam_peak = float(np.max(np.abs(stereo)))
        if loop is not None:
            # Match the loop the player heard at capture, not the future DAC block.
            lag = max(
                0,
                round((timing.outputBufferDacTime - timing.inputBufferAdcTime) * rate),
            )
            position = tick * frames
            stereo[:] += loop_gain * loop_block(loop, position, frames)
            np.clip(stereo, -0.9, 0.9, out=stereo)
            mic += loop_gain * loop_block(loop, position - lag, frames).mean(axis=1)
        np.clip(mic, -1, 1, out=mic)
        mix.peaks = (float(np.max(np.abs(mic))), jam_peak)
        mix.misses = misses
        # Clock the click from output samples, even if a model frame is late.
        # It never touches the mic, model send, meters, loop or FX histories.
        if metronome is not None:
            metronome.process(stereo)
        speakers.write(outdata, stereo)
        try:
            incoming.put_nowait((tick, mic))
        except Full:
            misses += 1
        tick += 1

    with streaming(settings, host, stop) as proc:
        if stop.is_set():
            return

        def send():
            try:
                while not stop.is_set() and proc.poll() is None:
                    try:
                        index, data = incoming.get(timeout=0.1)
                    except Empty:
                        continue
                    pending.put((index, perf_counter()), timeout=1)
                    send_frame(proc, convert(data, rate))
            except Exception:
                if proc.poll() is None:
                    proc.kill()

        Thread(target=send, daemon=True).start()
        with sd.Stream(
            device=(src, speakers.index),
            samplerate=rate,
            blocksize=rate // 25,
            channels=(
                min(2, sd.query_devices(src, "input")["max_input_channels"]),
                speakers.channels,
            ),
            dtype="float32",
            latency="low",
            callback=callback,
        ) as stream:
            status("Live  •  listening on the selected input")
            while not stop.is_set():
                try:
                    i, start = pending.get(timeout=0.25)
                except Empty:
                    if proc.poll() is not None:
                        raise RuntimeError("Audio engine stopped.")
                    if not stream.active:
                        raise RuntimeError("Audio device stopped.")
                    continue
                output = receive_frame(proc)
                output = convert(output, RATE, rate)
                elapsed = 1000 * (perf_counter() - start)
                if not np.isfinite(output).all():
                    raise RuntimeError("Invalid audio returned.")
                ready[i + delay] = output
                mix.frame_ms = elapsed
                for key in list(ready):
                    if key < tick:
                        ready.pop(key, None)
                if i % 25 == 0:
                    status(
                        f"Live   •   last frame {elapsed:.1f} ms   •   missed blocks {misses}"
                    )
