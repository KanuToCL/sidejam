"""Idle-only audio discovery. DeviceMonitor owns the desktop PortAudio lifetime."""

from concurrent.futures import Future
from dataclasses import dataclass
from hashlib import sha256
from queue import Queue
from threading import Thread

from audio_io import audio_worker, devices, output_routes, sd
from wasapi import active_endpoints, endpoint_id


@dataclass(frozen=True)
class Routes:
    inputs: dict
    outputs: dict
    input_ids: dict
    output_ids: dict

    def snapshot(self):
        return dict(
            inputs={k: v[1] for k, v in self.inputs.items()},
            outputs={k: v.rate for k, v in self.outputs.items()},
            inputIds=self.input_ids,
            outputIds=self.output_ids,
        )


def _read_routes():
    inputs, outputs = devices("input"), output_routes()
    indices = {i for i, _ in inputs.values()} | {r.index for r in outputs.values()}
    # Keep raw Windows endpoint IDs out of the webview and distinguish output pairs.
    ids = {i: sha256(endpoint_id(i).encode()).hexdigest() for i in indices}
    return Routes(
        inputs,
        outputs,
        {label: ids[index] for label, (index, _) in inputs.items()},
        {label: f"{ids[r.index]}:{r.first}" for label, r in outputs.items()},
    )


class DeviceMonitor:
    """Serialize scans on the same COM thread, never the transient WebView callers.

    Construct on the Python thread that imported sounddevice. The transport
    holds its session lock and checks for open streams before requesting a scan.
    """

    def __init__(self):
        self._requests = Queue()
        self._ready = Future()
        self._signature = None
        self._thread = Thread(target=self._serve, name="WASAPI catalog", daemon=True)
        # sounddevice 0.5.5 initializes on import. Its bundled Windows PortAudio
        # caches endpoints until a balanced terminate/initialize pair.
        if sd._initialized != 1:
            raise RuntimeError("Audio discovery requires one PortAudio owner.")
        sd._terminate()
        self._thread.start()
        self._ready.result()

    def refresh(self, force=False):
        result = Future()
        self._requests.put((force, result))
        return result.result()

    def close(self):
        self._requests.put(None)
        self._thread.join()

    def _serve(self):
        try:
            with audio_worker():
                self._ready.set_result(None)
                try:
                    self._serve_scans()
                finally:
                    if sd._initialized:
                        sd._terminate()
        except Exception as exc:
            if self._ready.done():
                raise
            self._ready.set_exception(exc)

    def _serve_scans(self):
        while (request := self._requests.get()) is not None:
            force, result = request
            try:
                result.set_result(self._scan(force))
            except Exception as exc:
                self._signature = None
                result.set_exception(exc)

    def _scan(self, force):
        signature = active_endpoints()
        if not force and signature == self._signature:
            return None
        if sd._initialized:
            sd._terminate()
        sd._initialize()
        routes = _read_routes()
        self._signature = signature
        return routes
