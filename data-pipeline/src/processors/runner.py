"""CLI xử lý NLP (Chặng 3): clean → hash → embed → dedup/cluster → classify → ChromaDB & PostgreSQL.

Ví dụ:
    cd data-pipeline
    python -m src.processors.runner --limit 50
    python -m src.processors.runner --reprocess --limit 200
"""

import argparse
import logging
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field

from src.config.settings import Settings, get_settings
from src.processors.classifier import TopicClassifier
from src.processors.cleaner import (
    build_embedding_text,
    clean_html_text,
    compute_content_hash,
)
from src.processors.deduplicator import evaluate_article_duplication
from src.processors.embedder import Embedder, create_embedder
from src.schemas.article import ArticleCategory, ProcessingStatus
from src.storage.db_client import PostgresClient
from src.storage.vector_db_client import ChromaVectorClient

logger = logging.getLogger(__name__)


class ProcessingStats(BaseModel):
    total_loaded: int = 0
    processed: int = 0
    unique: int = 0
    duplicates_exact: int = 0
    duplicates_semantic: int = 0
    clustered: int = 0
    clusters_created: int = 0
    failed: int = 0
    categories: dict[str, int] = Field(default_factory=dict)


def process_pending_articles(
    *,
    db_client: PostgresClient,
    vector_client: ChromaVectorClient,
    embedder: Embedder,
    settings: Settings,
    limit: int = 200,
    reprocess: bool = False,
    dry_run: bool = False,
) -> ProcessingStats:
    """Chạy tuần tự các bước NLP cho bài viết chưa xử lý trong PostgreSQL."""
    statuses = (
        [
            ProcessingStatus.RAW,
            ProcessingStatus.CLEANED,
            ProcessingStatus.EMBEDDED,
            ProcessingStatus.PROCESSED,
            ProcessingStatus.FAILED,
        ]
        if reprocess
        else [ProcessingStatus.RAW, ProcessingStatus.CLEANED, ProcessingStatus.EMBEDDED]
    )

    rows = db_client.get_articles_for_processing(statuses, limit=limit)
    stats = ProcessingStats(total_loaded=len(rows))
    if not rows:
        logger.info("Không có bài viết nào cần xử lý NLP.")
        return stats

    hash_map = db_client.get_content_hash_map(exclude_duplicates=True)
    if reprocess:
        processing_ids = {int(row["id"]) for row in rows}
        hash_map = {
            content_hash: aid
            for content_hash, aid in hash_map.items()
            if aid not in processing_ids
        }

    classifier = TopicClassifier(embedder)
    category_counter: Counter[str] = Counter()
    touched_clusters: set[int] = set()

    # Chuẩn bị text sạch & embedding theo batch cho hiệu năng tốt
    prepared: list[dict[str, Any]] = []
    for row in rows:
        raw_text = row.get("raw_summary") or ""
        clean_text = clean_html_text(raw_text)
        content_hash = compute_content_hash(row["title"], clean_text)
        tags = list(row.get("tags") or [])
        embed_text = build_embedding_text(row["title"], clean_text, tags=tags)
        prepared.append(
            {
                "row": row,
                "content_clean": clean_text,
                "content_hash": content_hash,
                "tags": tags,
                "embed_text": embed_text,
            }
        )

    embeddings = embedder.embed_texts([item["embed_text"] for item in prepared])

    for item, embedding in zip(prepared, embeddings, strict=True):
        row = item["row"]
        article_id = int(row["id"])
        title = str(row["title"])
        content_clean = item["content_clean"]
        content_hash = item["content_hash"]
        tags = item["tags"]
        embed_text = item["embed_text"]

        try:
            dedup = evaluate_article_duplication(
                article_id=article_id,
                content_hash=content_hash,
                embedding=embedding,
                existing_hash_map=hash_map,
                vector_client=vector_client,
                dedup_threshold=settings.dedup_similarity_threshold,
                cluster_threshold=settings.cluster_similarity_threshold,
            )

            classification = classifier.classify(embedding, tags=tags)
            category = classification.category
            category_counter[category.value] += 1

            cluster_id = dedup.cluster_id
            if not dry_run:
                if dedup.reason == "cluster_match" and dedup.matched_article_id is not None:
                    if cluster_id is None:
                        matched_row = db_client.get_article_by_id(dedup.matched_article_id)
                        label = (matched_row or {}).get("title") or title
                        raw_cat = (matched_row or {}).get("category") or category.value
                        try:
                            primary_cat = ArticleCategory(raw_cat)
                        except ValueError:
                            primary_cat = category
                        cluster_id = db_client.create_topic_cluster(
                            label=str(label),
                            primary_category=primary_cat,
                        )
                        db_client.assign_articles_to_cluster(
                            cluster_id, [dedup.matched_article_id]
                        )
                        vector_client.update_metadata(
                            str(dedup.matched_article_id),
                            {"cluster_id": cluster_id},
                        )
                        stats.clusters_created += 1
                    touched_clusters.add(cluster_id)

                doc_id = str(article_id)
                published_at = row.get("published_at")
                metadata: dict[str, Any] = {
                    "article_id": article_id,
                    "source": str(row.get("source") or ""),
                    "category": category.value,
                    "is_duplicate": bool(dedup.is_duplicate),
                    "cluster_id": int(cluster_id) if cluster_id is not None else 0,
                    "published_ts": int(published_at.timestamp()) if published_at else 0,
                }
                vector_client.upsert_embeddings(
                    ids=[doc_id],
                    embeddings=[embedding],
                    documents=[embed_text],
                    metadatas=[metadata],
                )

                db_client.update_processed_article(
                    article_id,
                    content_clean=content_clean,
                    content_hash=content_hash,
                    category=category,
                    category_confidence=classification.confidence,
                    cluster_id=cluster_id,
                    is_duplicate=dedup.is_duplicate,
                    duplicate_of_id=dedup.duplicate_of_id,
                    embedding_id=doc_id,
                    processing_status=ProcessingStatus.PROCESSED,
                )

            if not dedup.is_duplicate:
                hash_map[content_hash] = article_id
                stats.unique += 1
                if dedup.reason == "cluster_match":
                    stats.clustered += 1
            elif dedup.reason == "exact_hash":
                stats.duplicates_exact += 1
            else:
                stats.duplicates_semantic += 1

            stats.processed += 1
        except Exception as exc:
            stats.failed += 1
            logger.error("Lỗi xử lý NLP bài id=%s (%s): %s", article_id, title, exc)
            if not dry_run:
                db_client.update_processed_article(
                    article_id,
                    content_clean=content_clean,
                    content_hash=content_hash,
                    category=ArticleCategory.OTHER,
                    category_confidence=0.0,
                    cluster_id=None,
                    is_duplicate=False,
                    duplicate_of_id=None,
                    embedding_id=None,
                    processing_status=ProcessingStatus.FAILED,
                )

    if not dry_run:
        for cid in touched_clusters:
            db_client.refresh_cluster_stats(cid)

    stats.categories = dict(category_counter)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy xử lý NLP & ChromaDB (Chặng 3)")
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Số lượng bài viết tối đa mỗi lần xử lý",
    )
    parser.add_argument(
        "--reprocess",
        action="store_true",
        help="Xử lý lại cả những bài đã ở trạng thái processed/failed",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chạy phân tích nhưng không ghi vào PostgreSQL/ChromaDB",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )

    settings = get_settings()
    db_client = PostgresClient(settings)
    vector_client = ChromaVectorClient(settings)
    embedder = create_embedder(settings.embedding_model)

    stats = process_pending_articles(
        db_client=db_client,
        vector_client=vector_client,
        embedder=embedder,
        settings=settings,
        limit=args.limit,
        reprocess=args.reprocess,
        dry_run=args.dry_run,
    )
    logger.info("Hoàn tất Chặng 3 | %s", stats.model_dump())


if __name__ == "__main__":
    main()
