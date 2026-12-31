"""Certyfikat szyfrowanego mostu Minecraft: python tools/most_certyfikat.py [folder]

Tworzy most-certyfikat.pem i most-klucz.pem (domyślnie w state/) i wypisuje
odcisk, który wpisuje się w ustawieniach moda. Istniejącej pary nie zmienia,
tylko wypisuje jej odcisk. Klucza nie wolno nikomu dawać, odcisk nie jest tajny.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mucha.minecraft_bridge import fingerprint


def openssl() -> str:
    found = shutil.which("openssl")
    if found is None and (git := shutil.which("git")):  # Windows: jest w Gicie
        for folder in Path(git).resolve().parents:
            for inside in ("mingw64/bin/openssl.exe", "usr/bin/openssl.exe"):
                if (folder / inside).is_file():
                    return str(folder / inside)
    if found is None:
        raise SystemExit("Nie znaleziono programu openssl")
    return found


def create(folder: Path) -> tuple[Path, Path, str]:
    """Zwraca certyfikat, klucz i odcisk. Gotowej pary nie rusza."""
    certificate, key = folder / "most-certyfikat.pem", folder / "most-klucz.pem"
    if certificate.exists() != key.exists():
        raise SystemExit(f"W {folder} jest tylko połowa pary, sprawdź ją ręcznie")
    if not certificate.exists():
        folder.mkdir(parents=True, exist_ok=True)
        # Pusty plik z prawami 600, zanim trafi do niego klucz.
        os.close(os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        try:
            subprocess.run(
                [openssl(), "req", "-x509", "-newkey", "ec",
                 "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                 "-days", "3650", "-subj", "/CN=mucha",
                 "-keyout", str(key), "-out", str(certificate)],
                check=True, capture_output=True, text=True,
            )
        except BaseException as error:
            key.unlink(missing_ok=True)
            certificate.unlink(missing_ok=True)
            if isinstance(error, subprocess.CalledProcessError):
                raise SystemExit(f"openssl: {error.stderr.strip()}")
            raise
    return certificate, key, fingerprint(certificate)


if __name__ == "__main__":
    made = create(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "state")
    print(f"certyfikat: {made[0]}")
    print(f"klucz:      {made[1]}")
    print(f"odcisk:     {made[2]}")
