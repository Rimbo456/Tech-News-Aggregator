from typing import Literal

import numpy as np
from pydantic import BaseModel

from src.storage.vector_db_client import ChromaVectorClient


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Tính cosine similarity trong khoảng [0.0, 1.0] (cắt âm về 0.0)."""
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    score = float(np.dot(a, b) / denom)
    return max(0.0, min(1.0, score))


class DeduplicationResult(BaseModel):
    """Kết quả kiểm tra trùng lặp & gom cụm cho một bài viết."""

    is_duplicate: bool = False
    duplicate_of_id: int | None = None
    matched_article_id: int | None = None
    cluster_id: int | None = None
    similarity: float = 0.0
    reason: Literal["exact_hash", "semantic", "cluster_match", "unique"] = "unique"


def evaluate_article_duplication(
    *,
    article_id: int,
    content_hash: str,
    embedding: list[float],
    existing_hash_map: dict[str, int],
    vector_client: ChromaVectorClient,
    dedup_threshold: float = 0.90,
    cluster_threshold: float = 0.72,
    n_results: int = 5,
) -> DeduplicationResult:
    """Lọc trùng 2 tầng (exact SHA-256 + semantic ChromaDB) và xác định bài cùng cụm."""
    # Tầng 1: Exact hash match
    existing_id = existing_hash_map.get(content_hash)
    if existing_id is not None and existing_id != article_id:
        return DeduplicationResult(
            is_duplicate=True,
            duplicate_of_id=existing_id,
            matched_article_id=existing_id,
            similarity=1.0,
            reason="exact_hash",
        )

    # Tầng 2: Semantic similarity trên tập bài gốc (không trùng lặp) trong ChromaDB
    candidates = vector_client.query_similar(
        embedding,
        n_results=n_results,
        where={"is_duplicate": False},
    )

    best_match: dict | None = None
    for candidate in candidates:
        candidate_id_raw = candidate.get("metadata", {}).get("article_id") or candidate.get("id")
        try:
            candidate_id = int(candidate_id_raw)
        except (TypeError, ValueError):
            continue
        if candidate_id == article_id:
            continue
        if best_match is None or candidate["similarity"] > best_match["similarity"]:
            best_match = {**candidate, "parsed_id": candidate_id}

    if best_match is None:
        return DeduplicationResult(reason="unique")

    similarity = float(best_match["similarity"])
    matched_id = int(best_match["parsed_id"])
    raw_cluster_id = best_match.get("metadata", {}).get("cluster_id")
    cluster_id = int(raw_cluster_id) if raw_cluster_id not in (None, "", 0) else None

    if similarity >= dedup_threshold:
        return DeduplicationResult(
            is_duplicate=True,
            duplicate_of_id=matched_id,
            matched_article_id=matched_id,
            cluster_id=cluster_id,
            similarity=similarity,
            reason="semantic",
        )

    if similarity >= cluster_threshold:
        return DeduplicationResult(
            is_duplicate=False,
            matched_article_id=matched_id,
            cluster_id=cluster_id,
            similarity=similarity,
            reason="cluster_match",
        )

    return DeduplicationResult(
        is_duplicate=False,
        similarity=similarity,
        reason="unique",
    )
