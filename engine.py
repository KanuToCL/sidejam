"""audio.cpp: command/process, offline rendering, frame I/O, SSH preflight, streaming."""

import hashlib
import os
import re
import shlex
import shutil
import subprocess as sp
import sys
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

import numpy as np
from audio_io import ROOT, save, read, mix

BIN = ROOT / "engine"
DEFAULT_MODEL = BIN / "mrt3.gguf"
CUDA_RUNTIME = Path(sys.prefix) / "Lib/site-packages/nvidia/cu13/bin/x86_64"
LOG = ROOT / "engine.log"
FRAME = 1920


def check_engine(*, live, remote):
    """Check deployment before opening a microphone or writing a take."""
    if remote:
        if not shutil.which("ssh"):
            raise ValueError("Install the OpenSSH client or choose local CUDA.")
        return
    files = ("audiocpp_cli.exe", "init.wav") if live else ("audiocpp_cli.exe",)
    for name in files:
        if not (BIN / name).is_file():
            raise ValueError(f"Missing engine/{name}. Finish local engine setup first.")


def command(style, role, seed, model_path: Path = DEFAULT_MODEL):
    return [
        str(BIN / "audiocpp_cli.exe"),
        "--model",
        str(model_path),
        "--family",
        "magenta_realtime_3",
        "--task",
        "gen",
        "--backend",
        "cuda",
        "--threads",
        "6",
        "--text",
        style,
        "--request-option",
        "target_role=" + role,
        "--request-option",
        "seed=" + str(seed),
    ]


def engine_environment(live=False):
    """Make the ZIP's private GPU runtime visible only to the engine child."""
    env = os.environ.copy()
    if CUDA_RUNTIME.is_dir():
        env["PATH"] = str(CUDA_RUNTIME) + os.pathsep + env.get("PATH", "")
    env.pop("LOCAL_MRT3_PIPE", None)
    if live:
        env["LOCAL_MRT3_PIPE"] = "1"
    return env


@contextmanager
def process(args, live=False):
    with LOG.open("wb") as log:
        proc = sp.Popen(
            args,
            cwd=BIN if BIN.is_dir() else ROOT,
            env=engine_environment(live),
            creationflags=sp.CREATE_NO_WINDOW,
            stdin=sp.PIPE if live else sp.DEVNULL,
            stdout=sp.PIPE if live else log,
            stderr=log,
        )
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            for pipe in (proc.stdin, proc.stdout):
                if pipe:
                    pipe.close()


def render(settings, folder, audio, seconds, stop):
    stem = folder / "Part.wav"
    args = command(*settings) + ["--out", str(stem), "--log"]
    if audio is not None:
        save(folder / "Input.wav", audio)
        args += ["--audio", str(folder / "Input.wav")]
    else:
        args += ["--request-option", f"duration_sec={seconds}"]
    with process(args) as proc:
        while proc.poll() is None:
            if stop.wait(0.1):
                return None
        if proc.returncode:
            raise RuntimeError(f"Engine exited {proc.returncode}. See {LOG}")
    part = read(stem)
    if audio is None:
        return stem
    save(folder / "Mix.wav", mix(audio, part))
    return folder / "Mix.wav"


def exchange(proc, mono):
    send_frame(proc, mono)
    return receive_frame(proc)


def send_frame(proc, mono):
    proc.stdin.write(mono.astype("<f4", copy=False).tobytes())
    proc.stdin.flush()


def receive_frame(proc):
    raw = proc.stdout.read(FRAME * 8)
    if len(raw) != FRAME * 8:
        raise RuntimeError(f"Stream stopped. See {LOG}")
    return np.frombuffer(raw, "<f4").reshape(FRAME, 2)


def _fingerprint(path, stop):
    """Hash in bounded chunks so a stopped session needn't finish reading GBs."""
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as file:
        while True:
            if stop is not None and stop.is_set():
                raise InterruptedError("Stopped")
            block = file.read(4 * 1024 * 1024)
            if not block:
                return size, digest.hexdigest()
            digest.update(block)
            size += len(block)


def _ssh_command(host, args, stop):
    """Use only the selected GGUF's matching copy, never send a local path or file."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", host):
        raise ValueError("Enter an SSH alias or user@hostname.")
    remote_args = args[1:]
    slot = remote_args.index("--model") + 1
    path = BIN / Path(remote_args[slot])
    model = path.name if path == DEFAULT_MODEL else f"Models/{path.name}"
    remote_args[slot] = model
    size, digest = _fingerprint(path, stop)
    # Keep stdout binary-clean on success; error markers precede MRT3_READY.
    script = (
        'cd "$HOME/mrt3-local" || exit 1; '
        f"model={shlex.quote(model)}; "
        '[ -f "$model" ] && [ -r "$model" ] || { echo MRT3_MISSING; exit 1; }; '
        f'[ "$(stat -c %s -- "$model")" = {size} ] && '
        'hash=$(sha256sum < "$model") && '
        f'[ "${{hash%% *}}" = {digest} ] || {{ echo MRT3_MISMATCH; exit 1; }}; '
        "exec env LOCAL_MRT3_PIPE=1 ./audiocpp_cli " + shlex.join(remote_args)
    )
    return [
        "ssh",
        "-T",
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oConnectTimeout=6",
        "-oServerAliveInterval=5",
        "-oServerAliveCountMax=2",
        host,
        script,
    ], model


@contextmanager
def streaming(settings, host="", stop=None):
    args = command(*settings) + [
        "--mode",
        "streaming",
        "--audio",
        "init.wav",
        "--out",
        "unused.wav",
    ]
    remote_model = None
    if host:
        args, remote_model = _ssh_command(host, args, stop)
    with process(args, live=True) as proc:

        def cancel():
            while proc.poll() is None:
                if stop.wait(0.1):
                    if proc.poll() is None:
                        proc.kill()
                    return

        if stop is not None:
            Thread(target=cancel, daemon=True).start()
        while True:
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError(f"No stream. See {LOG}")
            if remote_model and line.strip() in (b"MRT3_MISSING", b"MRT3_MISMATCH"):
                issue = "missing" if line.strip() == b"MRT3_MISSING" else "different"
                raise RuntimeError(
                    f"Remote model is {issue}. Copy the selected GGUF to "
                    f"~/mrt3-local/{remote_model} on the host or choose local CUDA."
                )
            if line.endswith(b"MRT3_READY\n"):
                break
        silence = np.zeros(FRAME, "f")
        for _ in range(20):
            exchange(proc, silence)
        yield proc
