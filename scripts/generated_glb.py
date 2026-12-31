"""Read tightly packed attributes from the local GLB exporters for regression checks."""

import json
from struct import Struct, unpack_from


class Glb:
    def __init__(self, raw):
        magic, version, size, n, kind = unpack_from("<4sIII4s", raw)
        binary = unpack_from("<I4s", raw, 20 + n)
        if (magic, version, size, kind) != (b"glTF", 2, len(raw), b"JSON") or binary != (
            size - n - 28,
            b"BIN\0",
        ):
            raise ValueError("Expected a GLB with one embedded buffer")
        self.data = json.loads(raw[20 : 20 + n])
        self.payload = memoryview(raw)[28 + n :]

    def read(self, index):
        stream = self.data["accessors"][index]
        view = self.data["bufferViews"][stream["bufferView"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[stream["type"]]
        kind = {5123: "H", 5125: "I", 5126: "f"}[stream["componentType"]]
        layout = Struct(f"<{width}{kind}")
        base = view.get("byteOffset", 0)
        start = base + stream.get("byteOffset", 0)
        end = start + stream["count"] * layout.size
        if (
            view["buffer"] != 0
            or not (0 <= base <= start <= end <= base + view["byteLength"] <= len(self.payload))
            or view.get("byteStride", layout.size) != layout.size
        ):
            raise ValueError("Invalid or interleaved GLB attribute")
        return layout.iter_unpack(self.payload[start:end])
