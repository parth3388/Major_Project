"""ONNX model loading with integrity verification.

`python -m app.ml.visual.model` verifies the local weights against the manifest.
"""

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort

from app.ml.visual.labels import MODEL_CLASSES

BACKEND_DIR = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST = BACKEND_DIR / "models" / "manifest.json"


class VisualModelUnavailable(RuntimeError):
    """Weights missing, corrupt, or incompatible with the manifest."""


@dataclass(frozen=True)
class ModelManifest:
    name: str
    version: str
    sha256: str
    size_bytes: int
    class_order: tuple[str, ...]
    weights_path: Path

    @classmethod
    def load(cls, path: Path = DEFAULT_MANIFEST) -> "ModelManifest":
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            name=data["name"],
            version=data["version"],
            sha256=data["sha256"],
            size_bytes=int(data["size_bytes"]),
            class_order=tuple(data["output"]["class_order"]),
            weights_path=(path.parent / data["weights_file"]).resolve(),
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_weights(manifest: ModelManifest, weights_path: Path | None = None) -> Path:
    path = weights_path or manifest.weights_path
    if not path.is_file():
        raise VisualModelUnavailable(
            f"Model weights not found at {path}. See README 'Visual model weights'."
        )
    if path.stat().st_size != manifest.size_bytes or sha256_file(path) != manifest.sha256:
        raise VisualModelUnavailable("Model weights do not match the verified SHA-256/size")
    if manifest.class_order != MODEL_CLASSES:
        raise VisualModelUnavailable("Manifest class order differs from labels.MODEL_CLASSES")
    return path


class EmotionOnnxModel:
    """Thin wrapper: (1,1,64,64) float32 tensor -> 8 raw scores."""

    def __init__(self, manifest: ModelManifest | None = None, weights_path: Path | None = None):
        self.manifest = manifest or ModelManifest.load()
        path = verify_weights(self.manifest, weights_path)
        options = ort.SessionOptions()
        options.log_severity_level = 3
        self._session = ort.InferenceSession(
            str(path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self._input = self._session.get_inputs()[0].name

    @property
    def name(self) -> str:
        return f"{self.manifest.name}@{self.manifest.version}"

    def scores(self, tensor: np.ndarray) -> np.ndarray:
        if tensor.shape != (1, 1, 64, 64) or tensor.dtype != np.float32:
            raise ValueError("expected float32 tensor of shape (1, 1, 64, 64)")
        out = self._session.run(None, {self._input: tensor})[0]
        return np.asarray(out, dtype=np.float64).reshape(-1)


def main() -> int:
    try:
        manifest = ModelManifest.load()
        path = verify_weights(manifest)
    except VisualModelUnavailable as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {manifest.name} {path} sha256={manifest.sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
