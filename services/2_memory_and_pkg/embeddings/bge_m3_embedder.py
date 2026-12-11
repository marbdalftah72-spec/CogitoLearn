import logging
from typing import List, Union

import numpy as np

logger = logging.getLogger(__name__)


class BGEM3Embedder:
    """BGE-M3 dense embedding service."""

    MODEL_NAME = "BAAI/bge-m3"
    # Settled contract: BGE-M3 = 1024 (common.contracts.EMBEDDING_DIMENSION,
    # enforced by the add08 guard in embedding_contract.py).
    EXPECTED_DIMENSION = 1024
    MAX_LENGTH = 8192

    def __init__(self, model_name: str = MODEL_NAME, device=None):
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load_model(self):
        if self._model is None:
            from FlagEmbedding import BGEM3FlagModel

            logger.info("Loading BGE-M3: %s", self.model_name)

            kwargs = {"use_fp16": False}

            if self.device:
                kwargs["devices"] = [self.device]

            self._model = BGEM3FlagModel(
                self.model_name,
                **kwargs
            )

        return self._model

    def encode(
        self,
        texts: Union[str, List[str]],
        batch_size: int = 8,
        normalize_embeddings: bool = True
    ) -> np.ndarray:

        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            return np.empty(
                (0, self.EXPECTED_DIMENSION),
                dtype=np.float32
            )

        result = self._load_model().encode(
            texts,
            batch_size=batch_size,
            max_length=self.MAX_LENGTH
        )

        vectors = np.asarray(
            result["dense_vecs"],
            dtype=np.float32
        )

        if vectors.ndim != 2:
            raise RuntimeError(
                f"Expected 2D embeddings, got shape {vectors.shape}"
            )

        if vectors.shape[1] != self.EXPECTED_DIMENSION:
            raise RuntimeError(
                f"Expected {self.EXPECTED_DIMENSION} dimensions, "
                f"got {vectors.shape[1]}"
            )

        if normalize_embeddings:
            norms = np.linalg.norm(
                vectors,
                axis=1,
                keepdims=True
            )

            vectors = vectors / np.maximum(norms, 1e-12)

        return vectors

    def encode_query(self, query: str) -> List[float]:
        return self.encode([query])[0].tolist()

    def get_embedding_dimension(self) -> int:
        return self.EXPECTED_DIMENSION