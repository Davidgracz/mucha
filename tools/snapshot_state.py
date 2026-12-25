"""Zamraża stan Muchy razem z kodem i ustawieniami, także gdy Mucha działa.

Użycie: python tools/snapshot_state.py NAZWA [--out FOLDER]
Kopia nie zawiera .env. Zawiera dane rozmów i osób z Discorda: nie publikować wprost.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import stat
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRAIN = ROOT / "state" / "brain_state.npz"
DATABASES = ("language.sqlite3", "voice_episodes.sqlite3")
CONFIGS = ("config.toml", "config.local.toml")
FOLDERS = ("data/connectome", "voices", "assets")
HASH_ONLY = ("raw_flywire", "state/whisper")
SAVE_WAIT_SECONDS = 100


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def wait_for_fresh_save() -> bool:
    before = BRAIN.stat().st_mtime_ns
    deadline = time.monotonic() + SAVE_WAIT_SECONDS
    while time.monotonic() < deadline:
        if BRAIN.stat().st_mtime_ns != before:
            return True
        time.sleep(0.05)
    return False


def copy_state(target: Path) -> dict:
    target.mkdir(parents=True)
    fresh = wait_for_fresh_save()
    saved_at = BRAIN.stat().st_mtime
    shutil.copy2(BRAIN, target / BRAIN.name)
    for name in DATABASES:
        source = sqlite3.connect(f"file:{(ROOT / 'state' / name).as_posix()}?mode=ro", uri=True)
        copy = sqlite3.connect(target / name)
        with copy:
            source.backup(copy)
        copy.execute("PRAGMA journal_mode=DELETE")
        copy.close()
        source.close()
    # Klucz pseudonimów celowo zostaje tylko w state/.
    for path in sorted((ROOT / "state" / "decisions").glob("decyzje-*.jsonl")):
        (target / "decisions").mkdir(exist_ok=True)
        shutil.copy2(path, target / "decisions" / path.name)
    finished = time.time()
    if BRAIN.stat().st_mtime != saved_at:
        raise SystemExit("Stan zapisał się w trakcie kopiowania. Uruchom jeszcze raz.")
    return {
        "mucha_dzialala": fresh,
        "zapis_mozgu": datetime.fromtimestamp(saved_at).astimezone().isoformat(),
        "koniec_kopii_stanu": datetime.fromtimestamp(finished).astimezone().isoformat(),
        "rozrzut_sekund": round(finished - saved_at, 3) if fresh else 0.0,
    }


def copy_code(target: Path) -> dict:
    target.mkdir()
    subprocess.run(
        ["git", "bundle", "create", str(target / "mucha.bundle"), "HEAD"],
        cwd=ROOT, check=True, capture_output=True,
    )
    (target / "zmiany.patch").write_bytes(git("diff", "HEAD", "--binary"))
    # Pełny kod roboczy, razem z plikami spoza commita, ale bez ignorowanych.
    names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for name in filter(None, names.decode("utf-8").split("\0")):
        source = ROOT / name
        if source.is_file() and source.name != ".env":
            destination = target / "pliki" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    freeze = subprocess.run(
        [str(ROOT / ".venv/Scripts/python.exe"), "-m", "pip", "freeze"],
        capture_output=True, check=True,
    )
    (target / "pakiety.txt").write_bytes(freeze.stdout)
    return {
        "commit": git("rev-parse", "HEAD").decode().strip(),
        "galaz": git("branch", "--show-current").decode().strip(),
        "zmiany_poza_commitem": git("status", "--porcelain").decode("utf-8").splitlines(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--out", type=Path, default=ROOT.parent / "mucha-badania")
    args = parser.parse_args()

    target = args.out / f"{datetime.now():%Y%m%d-%H%M%S}-{args.name}"
    target.mkdir(parents=True)
    info = {"nazwa": args.name, "stan": copy_state(target / "state")}
    info["kod"] = copy_code(target / "kod")
    for name in CONFIGS:
        shutil.copy2(ROOT / name, target / name)
    for name in FOLDERS:
        shutil.copytree(ROOT / name, target / name)
    info["tylko_sumy_sha256"] = {
        path.relative_to(ROOT).as_posix(): sha256(path)
        for name in HASH_ONLY
        for path in sorted((ROOT / name).rglob("*"))
        if path.is_file()
    }
    files = sorted(path for path in target.rglob("*") if path.is_file())
    info["sha256"] = {path.relative_to(target).as_posix(): sha256(path) for path in files}
    manifest = target / "MANIFEST.json"
    manifest.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    for path in [*files, manifest]:
        path.chmod(stat.S_IREAD)
    print(target)
    print(json.dumps(info["stan"], ensure_ascii=False))


if __name__ == "__main__":
    main()
