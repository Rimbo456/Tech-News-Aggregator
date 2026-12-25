import importlib.util
from pathlib import Path
from typing import Any, Protocol

import numpy as np


class Embedder(Protocol):
    """Interface chung cho mọi backend tạo vector embedding."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    def embed_text(self, text: str) -> list[float]: ...


def _to_float_matrix(vectors: Any) -> list[list[float]]:
    return [[float(x) for x in row] for row in vectors]


class _OnnxMiniLMV1Compat:
    """Chạy trực tiếp model ONNX `all-MiniLM-L6-v2` đã cache của ChromaDB.

    Dùng làm fallback khi môi trường cài `tokenizers>=1.0` (API đổi sang
    `tokenizer.compile().encode_batch(...)`), vốn không tương thích với
    `ONNXMiniLM_L6_V2` đi kèm `chromadb 1.5.x`.
    """

    def __init__(self, model_dir: Path | None = None) -> None:
        import onnxruntime as ort
        import tokenizers

        self._model_dir = model_dir or (
            Path.home() / ".cache" / "chroma" / "onnx_models" / "all-MiniLM-L6-v2" / "onnx"
        )
        tokenizer = tokenizers.Tokenizer.from_file(str(self._model_dir / "tokenizer.json"))
        self._tokenizer = tokenizer.compile()
        self._session = ort.InferenceSession(str(self._model_dir / "model.onnx"))

    def __call__(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.asarray([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.asarray([e.attention_mask for e in encodings], dtype=np.int64)
        token_type_ids = np.asarray([e.type_ids for e in encodings], dtype=np.int64)

        outputs = self._session.run(
            None,
            {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
                "token_type_ids": token_type_ids,
            },
        )
        token_embeddings = outputs[0]
        mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts
        norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-12, a_max=None)
        normalized = pooled / norms
        return _to_float_matrix(normalized)


class ChromaDefaultEmbedder:
    """Dùng embedding ONNX `all-MiniLM-L6-v2` tích hợp sẵn trong `chromadb`."""

    def __init__(self) -> None:
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        self._fn: Any = DefaultEmbeddingFunction()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            return _to_float_matrix(self._fn(texts))
        except AttributeError as exc:
            if "enable_truncation" not in str(exc):
                raise
            # Tự chuyển sang adapter tương thích tokenizers 1.x sau khi model đã được cache.
            self._fn = _OnnxMiniLMV1Compat()
            return _to_float_matrix(self._fn(texts))

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


class SentenceTransformerEmbedder:
    """Dùng thư viện `sentence-transformers` (hỗ trợ model đa ngữ hoặc bge)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return _to_float_matrix(vectors)

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


def create_embedder(model_name: str = "all-MiniLM-L6-v2") -> Embedder:
    """Chọn backend embedding phù hợp với môi trường hiện tại.

    - Nếu đã cài `sentence-transformers`: dùng đúng `model_name`.
    - Nếu chưa cài nhưng `model_name` là `all-MiniLM-L6-v2`: dùng bản ONNX mặc định
      đi kèm `chromadb` để chạy ngay không cần cài thêm package nặng.
    """
    if importlib.util.find_spec("sentence_transformers") is not None:
        return SentenceTransformerEmbedder(model_name=model_name)
    if model_name == "all-MiniLM-L6-v2":
        return ChromaDefaultEmbedder()
    raise ImportError(
        f"Model '{model_name}' cần gói 'sentence-transformers'. "
        "Hãy chạy: pip install sentence-transformers"
    )
