import os
import logging
from typing import List, Union
import numpy as np

logger = logging.getLogger(__name__)

class BGEM3Embedder:
    """
    Embedding service using BAAI/bge-m3 model.
    Supports dense vectors and batch encoding.
    """
    def __init__(self, model_name: str = "BAAI/bge-m3", device: str = None):
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load_model(self):
        if self._model is None:
            logger.info(f"Loading SentenceTransformer model: {self.model_name}")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    def encode(self, texts: Union[str, List[str]], normalize_embeddings: bool = True, batch_size: int = 32) -> np.ndarray:
        model = self._load_model()
        if isinstance(texts, str):
            texts = [texts]
        embeddings = model.encode(
            texts,
            normalize_embeddings=normalize_embeddings,
            batch_size=batch_size,
            show_progress_bar=False
        )
        return embeddings

    @property
    def backend(self) -> str:
        """'gemini'/'semantic' when real embeddings are available, 'lexical' otherwise."""
        try:
            model = self._load_model()
        except Exception:
            return "unknown"
        return getattr(model, "backend", "semantic")

    def encode_query(self, query: str) -> List[float]:
        return self.encode([query])[0].tolist()

    def get_embedding_dimension(self) -> int:
        """Return the dimension of the vectors this embedder actually produces.

        Measured from a real probe encoding so the vector store is always
        sized to the model's true output (e.g. 768 for text-embedding-004),
        not to an assumed constant. Falls back to the model's declared
        dimension, then to 1024, if probing is not possible.
        """
        try:
            probe = np.asarray(self.encode(["dimension probe"]), dtype=np.float32)
            if probe.size:
                return int(probe.shape[-1])
        except Exception as exc:
            logger.warning(f"Embedding dimension probe failed: {exc}")
        try:
            model = self._load_model()
            declared = getattr(model, "get_sentence_embedding_dimension", None)
            if callable(declared):
                return int(declared())
        except Exception as exc:
            logger.warning(f"Could not read declared embedding dimension: {exc}")
        return 1024
