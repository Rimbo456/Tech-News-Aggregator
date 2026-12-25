from typing import Any

from src.config.settings import Settings, get_settings


class ChromaVectorClient:
    """Lớp giao tiếp ChromaDB (HTTP server mode) cô lập cho data-pipeline.

    Import `chromadb` lazily để module vẫn import/test được ngay cả khi môi trường
    chưa cài package `chromadb`.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        client: Any | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client
        self._collection: Any | None = None

    @property
    def client(self) -> Any:
        if self._client is None:
            import chromadb

            self._client = chromadb.HttpClient(
                host=self._settings.chroma_host,
                port=self._settings.chroma_port,
                ssl=self._settings.chroma_ssl,
            )
        return self._client

    def get_collection(self, name: str | None = None) -> Any:
        collection_name = name or self._settings.chroma_collection
        if self._collection is None or (name is not None and name != self._settings.chroma_collection):
            collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            if name is None or name == self._settings.chroma_collection:
                self._collection = collection
            return collection
        return self._collection

    def healthcheck(self) -> bool:
        heartbeat = self.client.heartbeat()
        return heartbeat is not None

    def upsert_embeddings(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]] | None = None,
    ) -> None:
        if not ids:
            return
        if not (len(ids) == len(embeddings) == len(documents)):
            raise ValueError("ids, embeddings và documents phải có cùng độ dài")
        if metadatas is not None and len(metadatas) != len(ids):
            raise ValueError("metadatas phải có cùng độ dài với ids")

        collection = self.get_collection()
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def query_similar(
        self,
        query_embedding: list[float],
        n_results: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Tìm top-k bài viết tương đồng nhất; trả về list dict có `similarity` (cosine)."""
        collection = self.get_collection()
        kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        raw = collection.query(**kwargs)
        ids = (raw.get("ids") or [[]])[0]
        documents = (raw.get("documents") or [[]])[0]
        metadatas = (raw.get("metadatas") or [[]])[0]
        distances = (raw.get("distances") or [[]])[0]

        results: list[dict[str, Any]] = []
        for idx, doc_id in enumerate(ids):
            distance = float(distances[idx]) if idx < len(distances) else 1.0
            results.append(
                {
                    "id": doc_id,
                    "document": documents[idx] if idx < len(documents) else "",
                    "metadata": metadatas[idx] if idx < len(metadatas) else {},
                    "distance": distance,
                    "similarity": round(max(0.0, min(1.0, 1.0 - distance)), 6),
                }
            )
        return results

    def update_metadata(self, doc_id: str, metadata: dict[str, Any]) -> None:
        """Cập nhật metadata (ví dụ `cluster_id`) cho vector đã lưu trong ChromaDB."""
        collection = self.get_collection()
        existing = collection.get(ids=[doc_id], include=["metadatas"])
        current_meta_list = existing.get("metadatas") or []
        merged: dict[str, Any] = (
            dict(current_meta_list[0]) if current_meta_list and current_meta_list[0] else {}
        )
        merged.update(metadata)
        collection.update(ids=[doc_id], metadatas=[merged])

    def delete_by_ids(self, ids: list[str]) -> None:
        if not ids:
            return
        self.get_collection().delete(ids=ids)

    def count(self) -> int:
        return int(self.get_collection().count())
