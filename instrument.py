"""Standalone WebView2 interface. Local markup only; no web server or remote assets."""

import base64
import json
import os
from pathlib import Path
import re

import webview
from webview.dom import DOMEventHandler
from audio_io import ROOT, TAKES
from audio_devices import DeviceMonitor
from performance import Performance

UI = ROOT / "ui"
VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()


def markup():
    def read(name):
        return (UI / name).read_text(encoding="utf-8")

    def sheet(match):
        css = read(match[1])

        def font(m):
            data = base64.b64encode((UI / m[1]).read_bytes()).decode()
            return f"url('data:font/woff2;base64,{data}')"

        css = re.sub(r"url\('([\w-]+\.woff2)'\)", font, css)
        return "<style>" + css + "</style>"

    page = re.sub(
        r'<link rel="stylesheet" href="([\w-]+\.css)">', sheet, read("index.html")
    )
    qr = base64.b64encode((UI / "linkedin.png").read_bytes()).decode("ascii")
    page = page.replace("{{version}}", VERSION).replace(
        'src="linkedin.png"', f'src="data:image/png;base64,{qr}"'
    )
    return re.sub(
        r'<script src="([\w-]+\.js)"></script>',
        lambda m: "<script>" + read(m[1]) + "</script>",
        page,
    )


class Bridge:
    def __init__(self):
        self._session = Performance(DeviceMonitor())
        self._window = None

    def setup(self):
        p = self._session
        try:
            routes = p.refresh_audio(True)
        except Exception as exc:
            # Keep the deck and retry button usable during a driver transition.
            routes = dict(inputs={}, outputs={}, audioError=str(exc))
        return dict(
            **routes,
            sshEnabled=bool(p.ssh_host),
            library=p.catalog(),
            takes=list(p.takes),
        )

    def refresh_audio(self, force=False):
        return self._session.refresh_audio(force)

    def rescan(self):
        return self._session.catalog()

    def history(self):
        return list(self._session.takes)

    def browse(self, kind):
        folder = ROOT / "Models" if kind == "model" else ROOT
        types = ("MRT3 model (*.gguf)",) if kind == "model" else ("Wave audio (*.wav)",)
        files = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=str(folder if folder.is_dir() else ROOT),
            file_types=types,
        )
        if files:
            return self._accept(Path(files[0]))

    def _accept(self, path):
        if self._session.busy:
            raise ValueError("Stop the session before loading a file.")
        if path.suffix.casefold() == ".wav" and path.is_file():
            self._session.wav = path
            return dict(wav=path.name)
        return dict(library=self._session.catalog(path))

    def _drop(self, event):
        try:
            files = event["dataTransfer"]["files"]
            if len(files) != 1 or not files[0].get("pywebviewFullPath"):
                raise ValueError("Drop one file from Explorer or use Browse.")
            result = self._accept(Path(files[0]["pywebviewFullPath"]))
        except Exception as exc:
            result = {"error": str(exc)}
        self._window.run_js(f"acceptFile({json.dumps(result)})")

    def show_folder(self, kind):
        folder = ROOT / "Models" if kind == "models" else TAKES
        folder.mkdir(exist_ok=True)
        os.startfile(folder)

    def start(self, spec):
        self._session.start(spec)

    def stop(self):
        self._session.stop.set()

    def adjust(self, levels):
        self._session.mix.update(levels)

    def effects(self, spec):
        self._session.fx.update(spec)

    def click_track(self, spec, restart=False):
        self._session.adjust_click(spec, restart)

    def poll(self):
        return self._session.snapshot()

    def _bind(self):
        deck = self._window.dom.get_element("#deck")
        deck.on("drop", DOMEventHandler(self._drop, prevent_default=True))


def create(hidden=False):
    api = Bridge()
    win = webview.create_window(
        f"Sidejam  v{VERSION}    /    MRT3",
        html=markup(),
        js_api=api,
        width=1096,
        height=755,
        min_size=(780, 555),
        background_color="#101116",
        hidden=hidden,
    )
    api._window = win
    win.events.loaded += api._bind
    win.events.closed += api.stop
    return win, api


if __name__ == "__main__":
    _, bridge = create()
    try:
        webview.start(gui="edgechromium")
    finally:
        bridge._session.close()
