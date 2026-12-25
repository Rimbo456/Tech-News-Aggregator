from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from src.config.settings import Settings, get_settings
from src.schemas.article import (
    ArticleCategory,
    ArticleMetricsSnapshot,
    PipelineRunRecord,
    PipelineRunStatus,
    ProcessingStatus,
    RawArticle,
)


class PostgresClient:
    """Lớp giao tiếp PostgreSQL cô lập cho data-pipeline (sử dụng psycopg v3)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @contextmanager
    def connect(self) -> Iterator[psycopg.Connection[dict[str, Any]]]:
        with psycopg.connect(
            **self._settings.postgres_conninfo, row_factory=dict_row
        ) as conn:
            yield conn

    def healthcheck(self) -> bool:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1 AS ok")
                row = cursor.fetchone()
                return bool(row and row["ok"] == 1)

    def apply_schema(self, sql_path: Path | None = None) -> None:
        path = sql_path or self._settings.schema_sql_path
        sql = path.read_text(encoding="utf-8")
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)

    def upsert_raw_articles(self, articles: list[RawArticle]) -> tuple[int, int]:
        """Upsert danh sách bài viết thô theo `canonical_url`.

        Trả về `(inserted_count, updated_count)` — trong đó update chỉ cập nhật
        metric tương tác/metadata mới nhất mà không ghi đè kết quả NLP đã xử lý.
        """
        if not articles:
            return (0, 0)

        query = """
            INSERT INTO articles (
                external_id,
                source,
                source_name,
                source_type,
                title,
                url,
                canonical_url,
                author,
                tags,
                raw_summary,
                published_at,
                score,
                comments_count,
                engagement_raw
            )
            VALUES (
                %(external_id)s,
                %(source)s,
                %(source_name)s,
                %(source_type)s,
                %(title)s,
                %(url)s,
                %(canonical_url)s,
                %(author)s,
                %(tags)s,
                %(raw_summary)s,
                %(published_at)s,
                %(score)s,
                %(comments_count)s,
                %(engagement_raw)s
            )
            ON CONFLICT (canonical_url) WHERE canonical_url IS NOT NULL
            DO UPDATE SET
                external_id = COALESCE(EXCLUDED.external_id, articles.external_id),
                source_name = EXCLUDED.source_name,
                author = COALESCE(EXCLUDED.author, articles.author),
                tags = CASE
                    WHEN cardinality(EXCLUDED.tags) > 0 THEN EXCLUDED.tags
                    ELSE articles.tags
                END,
                published_at = COALESCE(articles.published_at, EXCLUDED.published_at),
                score = GREATEST(articles.score, EXCLUDED.score),
                comments_count = GREATEST(articles.comments_count, EXCLUDED.comments_count),
                engagement_raw = EXCLUDED.engagement_raw
            RETURNING (xmax = 0) AS inserted
        """

        inserted = 0
        updated = 0
        with self.connect() as conn:
            with conn.cursor() as cursor:
                for article in articles:
                    params = {
                        "external_id": article.external_id,
                        "source": article.source,
                        "source_name": article.source_name,
                        "source_type": article.source_type.value,
                        "title": article.title,
                        "url": article.url,
                        "canonical_url": article.canonical_url,
                        "author": article.author,
                        "tags": article.tags,
                        "raw_summary": article.raw_summary,
                        "published_at": article.published_at,
                        "score": article.score,
                        "comments_count": article.comments_count,
                        "engagement_raw": Jsonb(article.engagement_raw),
                    }
                    cursor.execute(query, params)
                    row = cursor.fetchone()
                    if row and row["inserted"]:
                        inserted += 1
                    else:
                        updated += 1
        return (inserted, updated)

    def get_articles_by_status(
        self, status: ProcessingStatus, limit: int = 100
    ) -> list[dict[str, Any]]:
        return self.get_articles_for_processing([status], limit=limit)

    def get_articles_for_processing(
        self,
        statuses: list[ProcessingStatus],
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        if not statuses:
            return []
        status_values = [status.value for status in statuses]
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT *
                    FROM articles
                    WHERE processing_status = ANY(%s)
                    ORDER BY published_at ASC NULLS FIRST, id ASC
                    LIMIT %s
                    """,
                    (status_values, limit),
                )
                return list(cursor.fetchall())

    def get_article_by_id(self, article_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM articles WHERE id = %s", (article_id,))
                return cursor.fetchone()

    def get_content_hash_map(self, *, exclude_duplicates: bool = True) -> dict[str, int]:
        where_clause = (
            "WHERE content_hash IS NOT NULL AND is_duplicate = FALSE"
            if exclude_duplicates
            else "WHERE content_hash IS NOT NULL"
        )
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT content_hash, MIN(id) AS article_id
                    FROM articles
                    {where_clause}
                    GROUP BY content_hash
                    """
                )
                return {
                    str(row["content_hash"]): int(row["article_id"])
                    for row in cursor.fetchall()
                }

    def create_topic_cluster(
        self,
        label: str,
        primary_category: ArticleCategory = ArticleCategory.OTHER,
    ) -> int:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO topic_clusters (label, primary_category)
                    VALUES (%s, %s)
                    RETURNING id
                    """,
                    (label[:200], primary_category.value),
                )
                row = cursor.fetchone()
                return int(row["id"])

    def assign_articles_to_cluster(
        self, cluster_id: int, article_ids: list[int]
    ) -> None:
        if not article_ids:
            return
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE articles
                    SET cluster_id = %s
                    WHERE id = ANY(%s)
                    """,
                    (cluster_id, article_ids),
                )

    def refresh_cluster_stats(self, cluster_id: int) -> None:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE topic_clusters tc
                    SET article_count = stats.article_count,
                        source_count = stats.source_count,
                        first_published_at = stats.first_published_at,
                        last_published_at = stats.last_published_at
                    FROM (
                        SELECT
                            COUNT(*) FILTER (WHERE is_duplicate = FALSE) AS article_count,
                            COUNT(DISTINCT source) FILTER (WHERE is_duplicate = FALSE) AS source_count,
                            MIN(published_at) FILTER (WHERE is_duplicate = FALSE) AS first_published_at,
                            MAX(published_at) FILTER (WHERE is_duplicate = FALSE) AS last_published_at
                        FROM articles
                        WHERE cluster_id = %s
                    ) stats
                    WHERE tc.id = %s
                    """,
                    (cluster_id, cluster_id),
                )

    def update_processed_article(
        self,
        article_id: int,
        *,
        content_clean: str,
        content_hash: str,
        category: ArticleCategory,
        category_confidence: float,
        cluster_id: int | None,
        is_duplicate: bool,
        duplicate_of_id: int | None,
        embedding_id: str | None,
        processing_status: ProcessingStatus = ProcessingStatus.PROCESSED,
    ) -> None:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE articles
                    SET content_clean = %s,
                        content_hash = %s,
                        category = %s,
                        category_confidence = %s,
                        cluster_id = %s,
                        is_duplicate = %s,
                        duplicate_of_id = %s,
                        embedding_id = %s,
                        processing_status = %s
                    WHERE id = %s
                    """,
                    (
                        content_clean,
                        content_hash,
                        category.value,
                        category_confidence,
                        cluster_id,
                        is_duplicate,
                        duplicate_of_id,
                        embedding_id,
                        processing_status.value,
                        article_id,
                    ),
                )

    def insert_metrics_snapshot(self, snapshot: ArticleMetricsSnapshot) -> int:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO article_metrics_snapshots (
                        article_id, score, comments_count, hot_score, captured_at
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        snapshot.article_id,
                        snapshot.score,
                        snapshot.comments_count,
                        snapshot.hot_score,
                        snapshot.captured_at,
                    ),
                )
                row = cursor.fetchone()
                return int(row["id"])

    def start_pipeline_run(self, run_name: str = "daily_ingest") -> int:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO pipeline_runs (run_name, status)
                    VALUES (%s, %s)
                    RETURNING id
                    """,
                    (run_name, PipelineRunStatus.RUNNING.value),
                )
                row = cursor.fetchone()
                return int(row["id"])

    def finish_pipeline_run(self, run_id: int, record: PipelineRunRecord) -> None:
        with self.connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE pipeline_runs
                    SET status = %s,
                        finished_at = NOW(),
                        articles_fetched = %s,
                        articles_inserted = %s,
                        articles_updated = %s,
                        articles_duplicated = %s,
                        articles_failed = %s,
                        source_stats = %s,
                        error_message = %s
                    WHERE id = %s
                    """,
                    (
                        record.status.value,
                        record.articles_fetched,
                        record.articles_inserted,
                        record.articles_updated,
                        record.articles_duplicated,
                        record.articles_failed,
                        Jsonb(record.source_stats),
                        record.error_message,
                        run_id,
                    ),
                )
