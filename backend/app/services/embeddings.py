"""Optional sentence embeddings (Sentence-BERT through sentence-transformers).

The package and model are large, so they are optional. When embeddings are
disabled or unavailable, ``create_backend`` returns ``None`` and the
matching engine uses TF-IDF similarity for the semantic feature.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class EmbeddingBackend(Protocol):
    name: str

    def encode(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerBackend:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # imported lazily

        self.name = model_name
        self._model = SentenceTransformer(model_name, device="cpu")
        self._cache: dict[str, list[float]] = {}

    def encode(self, texts: list[str]) -> list[list[float]]:
        keys = [hashlib.sha1(t.encode("utf-8")).hexdigest() for t in texts]
        missing = [(k, t) for k, t in zip(keys, texts, strict=True) if k not in self._cache]
        if missing:
            vectors = self._model.encode([t[:4000] for _, t in missing], normalize_embeddings=True)
            for (k, _), v in zip(missing, vectors, strict=True):
                self._cache[k] = [float(x) for x in v]
        return [self._cache[k] for k in keys]


def create_backend(enabled: bool, model_name: str) -> EmbeddingBackend | None:
    if not enabled:
        return None
    try:
        backend = SentenceTransformerBackend(model_name)
        logger.info("Loaded embedding model %s", model_name)
        return backend
    except Exception as exc:  # noqa: BLE001  (missing package, no network, bad model name)
        logger.warning("Embeddings disabled: %s", exc)
        return None
