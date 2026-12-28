"""Tworzy szablon pokoju do testów w grze: python narzedzia/pokoj.py"""
import gzip
import struct
from pathlib import Path

SIZE = (11, 9, 11)
OUT = Path(__file__).resolve().parents[1] / "src/gametest/resources/data/mucha/structure/pusty.nbt"
INT, STRING, LIST, COMPOUND = 3, 8, 9, 10


def text(value):
    data = value.encode()
    return struct.pack(">H", len(data)) + data


def tag(kind, name, payload):
    return bytes([kind]) + text(name) + payload


def items(kind, values):
    return bytes([kind if values else 0]) + struct.pack(">i", len(values)) + b"".join(values)


integer = lambda value: struct.pack(">i", value)
ints = lambda values: items(INT, [integer(v) for v in values])
state = lambda name: tag(STRING, "Name", text(name)) + b"\0"
blocks = [
    tag(LIST, "pos", ints((x, y, z))) + tag(INT, "state", integer(0 if y == 0 else 1)) + b"\0"
    for y in range(SIZE[1]) for x in range(SIZE[0]) for z in range(SIZE[2])
]
root = (
    tag(INT, "DataVersion", integer(3955))  # Minecraft 1.21.1
    + tag(LIST, "size", ints(SIZE))
    + tag(LIST, "palette", items(COMPOUND, [state("minecraft:stone"), state("minecraft:air")]))
    + tag(LIST, "blocks", items(COMPOUND, blocks))
    + tag(LIST, "entities", items(COMPOUND, []))
    + b"\0"
)
OUT.write_bytes(gzip.compress(tag(COMPOUND, "", root), 9, mtime=0))
print(OUT)
