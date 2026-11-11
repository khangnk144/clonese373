"""Local ONNX embeddings (fastembed). The model is downloaded once into runtime/models."""

import threading
from typing import Protocol

import numpy as np

from agent.config import ROOT

MODEL_NAME = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    name: str
    dim: int

    def embed_passages(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


def normalise(vectors) -> np.ndarray:
    array = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(array, axis=-1, keepdims=True)
    return array / np.where(norms == 0, 1, norms)


class LocalEmbedder:
    """Lazy wrapper: importing this module never loads or downloads the model."""

    def __init__(self, model_name: str = MODEL_NAME, cache_dir=None):
        self.name = model_name
        self.cache_dir = str(cache_dir or ROOT / "runtime" / "models")
        self._model = None
        self._dim = None
        self._lock = threading.Lock()

    @property
    def dim(self) -> int:
        with self._lock:
            if self._dim is None:
                from fastembed import TextEmbedding

                self._dim = int(TextEmbedding.get_embedding_size(self.name))
            return self._dim

    def _load(self):
        with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding

                try:
                    self._model = TextEmbedding(self.name, cache_dir=self.cache_dir)
                except Exception as error:  # fastembed raises various download/runtime errors
                    raise RuntimeError(
                        f"Không tải được model embedding {self.name}: {error}"
                    ) from error
            return self._model

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return normalise(list(self._load().passage_embed(texts)))

    def embed_query(self, text: str) -> np.ndarray:
        return normalise(list(self._load().query_embed(text))[0])
