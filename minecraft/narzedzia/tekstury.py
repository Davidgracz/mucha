"""Rysuje tekstury muchy: python narzedzia/tekstury.py (bez dodatkowych bibliotek).

Układ kostek musi się zgadzać z FlyModel.createLayer.
"""
import struct
import zlib
from pathlib import Path

W, H = 64, 32
OUT = Path(__file__).resolve().parents[1] / "src/main/resources/assets/mucha/textures/entity"


def shade(color, factor):
    return tuple(max(0, min(255, round(c * factor))) for c in color[:3]) + tuple(color[3:] or (255,))


def grain(x, y):
    """Stały, drobny wzorek zamiast płaskiego koloru."""
    return 1.0 + (((x * 7 + y * 13 + x * y * 3) % 5) - 2) * 0.035


def faces(u, v, w, h, d):
    """Ścianki kostki Minecrafta: nazwa -> (x, y, szerokość, wysokość)."""
    return {
        "up": (u + d, v, w, d), "down": (u + d + w, v, w, d),
        "right": (u, v + d, d, h), "front": (u + d, v + d, w, h),
        "left": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h),
    }


LIGHT = {"up": 1.15, "down": 0.7, "front": 1.0, "back": 0.9, "left": 0.92, "right": 0.92}


def box(img, u, v, w, h, d, paint):
    for name, (x0, y0, fw, fh) in faces(u, v, w, h, d).items():
        for y in range(fh):
            for x in range(fw):
                color = paint(name, x, y, fw, fh)
                if color is not None:
                    img[y0 + y][x0 + x] = shade(color, LIGHT[name] * grain(x0 + x, y0 + y))


def thorax(face, x, y, w, h):
    base = (74, 78, 86)
    # cztery ciemne paski wzdłuż grzbietu, jak u muchy domowej
    return (44, 46, 52) if face == "up" and x % 2 == 1 else base


def abdomen(face, x, y, w, h):
    along = y if face in ("up", "down") else x if face in ("left", "right") else 0
    if face == "down":
        return (150, 128, 88)
    return (58, 54, 50) if along % 3 == 2 else (108, 98, 80)


def head(face, x, y, w, h):
    return (92, 90, 92) if face == "front" and x in (1, 2) else (62, 62, 68)


def eye(asleep):
    def paint(face, x, y, w, h):
        if asleep:
            return (70, 58, 58) if y != h - 1 else (38, 26, 26)
        return (232, 92, 74) if (x, y) == (0, 0) and face in ("front", "left", "up") else (168, 30, 26)
    return paint


def wing(img):
    """Błona 5 na 10 z ciemniejszym użyłkowaniem i zaokrąglonym końcem."""
    for side in (0, 5):
        for y in range(10):
            for x in range(5):
                if (y, x) in {(9, 0), (9, 4), (8, 4), (0, 3), (0, 4), (1, 4)}:
                    continue
                vein = x == 0 or (x == 2 and y > 2) or (y == 6 and x > 0)
                img[10 + y][34 + side + x] = (120, 130, 140, 215) if vein else (205, 220, 232, 120)


def png(path, img):
    raw = b"".join(b"\0" + b"".join(bytes(p) for p in row) for row in img)
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    head_ = struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head_) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


for name, asleep in (("mucha", False), ("mucha_spi", True)):
    img = [[(0, 0, 0, 0)] * W for _ in range(H)]
    box(img, 0, 0, 5, 4, 5, thorax)
    box(img, 0, 10, 5, 4, 6, abdomen)
    box(img, 22, 0, 4, 4, 3, head)
    box(img, 36, 0, 2, 3, 3, eye(asleep))
    box(img, 46, 0, 1, 2, 1, lambda *_: (40, 36, 36))
    box(img, 52, 0, 1, 4, 1, lambda *_: (34, 32, 34))
    wing(img)
    png(OUT / f"{name}.png", img)
    print(OUT / f"{name}.png")
