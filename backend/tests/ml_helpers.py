"""Test helpers: minimal protobuf TensorProto reader (avoids the `onnx` package)."""

from pathlib import Path

import numpy as np

FIXTURES = Path(__file__).parent / "fixtures" / "ferplus"


def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def read_tensor_pb(path: Path) -> np.ndarray:
    """Parse an ONNX TensorProto (float32 raw_data/float_data) from a .pb file."""
    buf = path.read_bytes()
    pos, dims, raw, floats = 0, [], b"", []
    data_type = None
    while pos < len(buf):
        key, pos = _varint(buf, pos)
        field, wire = key >> 3, key & 7
        if wire == 0:
            value, pos = _varint(buf, pos)
            if field == 1:
                dims.append(value)
            elif field == 2:
                data_type = value
        elif wire == 2:
            length, pos = _varint(buf, pos)
            chunk = buf[pos : pos + length]
            pos += length
            if field == 9:
                raw = chunk
            elif field == 4:
                floats.extend(np.frombuffer(chunk, dtype="<f4").tolist())
            elif field == 1:  # packed dims
                p = 0
                while p < len(chunk):
                    v, p = _varint(chunk, p)
                    dims.append(v)
        elif wire == 5:
            pos += 4
        elif wire == 1:
            pos += 8
        else:
            raise ValueError(f"unsupported wire type {wire}")
    assert data_type == 1, "expected FLOAT tensor"
    arr = np.frombuffer(raw, dtype="<f4") if raw else np.asarray(floats, dtype=np.float32)
    return arr.reshape(dims).astype(np.float32)
