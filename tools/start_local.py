"""Uruchamia bota lokalnie: jeden proces naraz i osobny log każdego uruchomienia.

Na początku logu zapisuje, na jakim kodzie, ustawieniach i stanie bot wystartował,
żeby później dało się odtworzyć warunki danego przebiegu. Nie czyta pliku .env.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import msvcrt
import os
import platform
import signal
import socket
import subprocess
import sys
import tomllib
from datetime import datetime
from pathlib import Path

NAME = "mucha"
ROOT = Path(__file__).resolve().parents[1]
HASHED_FILES = (
    "config.toml",
    "config.local.toml",
    "data/connectome/manifest.json",
    "state/brain_state.npz",
)
CHECK_PANEL_PORT = True


def sha256(path: Path) -> str:
    if not path.is_file():
        return "brak"
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(*args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8"
        )
    except OSError:
        return "brak"
    return result.stdout.strip() if result.returncode == 0 else "brak"


def panel_in_use() -> bool:
    port = 8765
    for name in ("config.toml", "config.local.toml"):
        path = ROOT / name
        if path.is_file():
            with path.open("rb") as handle:
                port = tomllib.load(handle).get("web_ui", {}).get("port", port)
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", int(port))) == 0


def header(started: datetime) -> list[str]:
    lines = [
        f"start: {started.astimezone().isoformat(timespec='seconds')}",
        f"python: {platform.python_version()}, {platform.platform()}",
        f"discord.py: {importlib.metadata.version('discord.py')}",
    ]
    if (ROOT / ".git").exists():
        lines.append(f"commit: {git('rev-parse', 'HEAD')} ({git('branch', '--show-current')})")
        changed = git("status", "--porcelain").splitlines()
        lines.append("zmiany poza commitem: " + ("; ".join(changed) or "brak"))
    lines += [f"sha256 {name}: {sha256(ROOT / name)}" for name in HASHED_FILES]
    return ["# " + line for line in lines]


def main() -> int:
    logs = ROOT / "state" / "logs"
    logs.mkdir(parents=True, exist_ok=True)

    lock = (ROOT / "state" / f"{NAME}.lock").open("a+")
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print(f"{NAME} już działa. Nie uruchamiam drugiej kopii.")
        return 1
    if CHECK_PANEL_PORT and panel_in_use():
        print(f"{NAME} już działa (port panelu jest zajęty). Nie uruchamiam drugiej kopii.")
        return 1

    started = datetime.now()
    log_path = logs / f"{NAME}-{started:%Y%m%d-%H%M%S}.log"
    with log_path.open("x", encoding="utf-8", buffering=1) as log:
        def emit(line: str) -> None:
            log.write(line + "\n")
            print(line, flush=True)

        info = header(started)
        for line in info:
            emit(line)
        print(f"\nLog: {log_path}\nZatrzymanie: Ctrl+C w tym oknie\n", flush=True)

        # Ctrl+C dostaje też bot; launcher czeka, aż sam się zamknie.
        signal.signal(signal.SIGINT, lambda *_: None)
        bot = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-u", "bot.py"],
            cwd=ROOT,
            env={**os.environ, "MUCHA_RUN_INFO": "\n".join(x[2:] for x in info)},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for line in bot.stdout:
            emit(line.rstrip("\r\n"))
        code = bot.wait()
        emit(f"# koniec: {datetime.now().astimezone().isoformat(timespec='seconds')}, kod {code}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
