from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from src.config.settings import Settings
from src.schemas.article import (
    ArticleCategory,
    PipelineRunRecord,
    PipelineRunStatus,
    ProcessedArticle,
    ProcessingStatus,
    RawArticle,
    SourceType,
)
from src.storage.db_client import PostgresClient
from src.storage.vector_db_client import ChromaVectorClient


def _make_settings() -> Settings:
    return Settings(
        POSTGRES_DB="tech_news",
        POSTGRES_USER="postgres",
        POSTGRES_PASSWORD="secret",
        POSTGRES_HOST="db",
        POSTGRES_PORT=5432,
        CHROMA_HOST="chromadb",
        CHROMA_PORT=8000,
        _env_file=None,
    )


class TestSettings:
    def test_postgres_conninfo_uses_env_host(self) -> None:
        settings = _make_settings()
        assert settings.postgres_conninfo == {
            "host": "db",
            "port": 5432,
            "dbname": "tech_news",
            "user": "postgres",
            "password": "secret",
        }

    def test_schema_sql_exists_with_core_tables(self) -> None:
        settings = _make_settings()
        sql_path: Path = settings.schema_sql_path
        assert sql_path.is_file()
        sql = sql_path.read_text(encoding="utf-8")
        for table_name in (
            "topic_clusters",
            "articles",
            "article_metrics_snapshots",
            "pipeline_runs",
        ):
            assert f"CREATE TABLE IF NOT EXISTS {table_name}" in sql


class TestArticleSchemas:
    def test_raw_article_normalizes_defaults_tags_and_tz(self) -> None:
        article = RawArticle(
            source="  devto ",
            source_type=SourceType.API,
            title="  Intro to ChromaDB ",
            url="https://dev.to/example/intro-chromadb",
            tags=["AI", " data ", "ai", ""],
            published_at=datetime(2026, 12, 25, 8, 0, 0),
        )
        assert article.source == "devto"
        assert article.source_name == "devto"
        assert article.title == "Intro to ChromaDB"
        assert article.canonical_url == "https://dev.to/example/intro-chromadb"
        assert article.tags == ["ai", "data"]
        assert article.published_at is not None
        assert article.published_at.tzinfo == timezone.utc

    def test_raw_article_rejects_non_http_url(self) -> None:
        with pytest.raises(ValidationError):
            RawArticle(
                source="rss",
                title="Bad URL",
                url="ftp://example.com/item",
            )

    def test_processed_article_validates_category_and_confidence(self) -> None:
        article = ProcessedArticle(
            source="hackernews",
            title="New Postgres Release",
            url="https://news.ycombinator.com/item?id=123",
            category=ArticleCategory.DATA,
            category_confidence=0.87,
            hot_score=42.5,
        )
        assert article.category == ArticleCategory.DATA
        assert article.category_confidence == 0.87

        with pytest.raises(ValidationError):
            ProcessedArticle(
                source="hackernews",
                title="Invalid confidence",
                url="https://news.ycombinator.com/item?id=124",
                category_confidence=1.5,
            )

    def test_processing_status_keeps_only_active_states(self) -> None:
        assert [status.value for status in ProcessingStatus] == [
            "raw",
            "processed",
            "failed",
        ]


class TestChromaVectorClient:
    def test_upsert_validates_length_mismatch(self) -> None:
        fake_client = MagicMock()
        vector_client = ChromaVectorClient(settings=_make_settings(), client=fake_client)

        with pytest.raises(ValueError):
            vector_client.upsert_embeddings(
                ids=["1", "2"],
                embeddings=[[0.1, 0.2]],
                documents=["a", "b"],
            )

    def test_query_similar_converts_cosine_distance_to_similarity(self) -> None:
        fake_collection = MagicMock()
        fake_collection.query.return_value = {
            "ids": [["10", "20"]],
            "documents": [["doc a", "doc b"]],
            "metadatas": [[{"source": "devto"}, {"source": "reddit"}]],
            "distances": [[0.08, 0.25]],
        }
        fake_client = MagicMock()
        fake_client.get_or_create_collection.return_value = fake_collection

        vector_client = ChromaVectorClient(settings=_make_settings(), client=fake_client)
        results = vector_client.query_similar([0.1, 0.2], n_results=2)

        assert len(results) == 2
        assert results[0]["id"] == "10"
        assert results[0]["similarity"] == pytest.approx(0.92)
        assert results[1]["similarity"] == pytest.approx(0.75)

    def test_healthcheck_uses_heartbeat(self) -> None:
        fake_client = MagicMock()
        fake_client.heartbeat.return_value = 123456789
        vector_client = ChromaVectorClient(settings=_make_settings(), client=fake_client)

        assert vector_client.healthcheck() is True
        fake_client.heartbeat.assert_called_once()


class TestPostgresClient:
    def test_upsert_raw_articles_empty_returns_zero(self) -> None:
        client = PostgresClient(settings=_make_settings())
        assert client.upsert_raw_articles([]) == (0, 0)

    def test_pipeline_run_record_defaults(self) -> None:
        record = PipelineRunRecord()
        assert record.status == PipelineRunStatus.RUNNING
        assert record.articles_inserted == 0
