from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from src.config.settings import Settings
from src.processors.classifier import CATEGORY_DESCRIPTIONS, TopicClassifier
from src.processors.cleaner import (
    build_embedding_text,
    clean_html_text,
    compute_content_hash,
)
from src.processors.deduplicator import (
    cosine_similarity,
    evaluate_article_duplication,
)
from src.processors.runner import process_pending_articles
from src.schemas.article import ArticleCategory


def _make_settings() -> Settings:
    return Settings(
        POSTGRES_DB="tech_news",
        POSTGRES_USER="postgres",
        POSTGRES_PASSWORD="secret",
        DEDUP_SIMILARITY_THRESHOLD=0.90,
        CLUSTER_SIMILARITY_THRESHOLD=0.72,
        _env_file=None,
    )


class _KeywordEmbedder:
    """Embedder giả định tất định 4 chiều (android, data, ai, web) cho unit test."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(text) for text in texts]

    def embed_text(self, text: str) -> list[float]:
        lowered = text.lower()
        scores = [
            float(sum(lowered.count(k) for k in ("android", "kotlin", "compose"))),
            float(sum(lowered.count(k) for k in ("data", "postgres", "sql", "etl", "spark", "airflow"))),
            float(sum(lowered.count(k) for k in ("ai", "llm", "rag", "chromadb", "pytorch", "neural"))),
            float(sum(lowered.count(k) for k in ("web", "react", "nextjs", "css", "typescript", "html"))),
        ]
        if max(scores) == 0.0:
            return [0.0, 0.0, 0.0, 0.0]
        return scores


class TestCleaner:
    def test_clean_html_removes_tags_scripts_and_decodes_entities(self) -> None:
        raw = "<p>Hello &amp; <b>world</b>!</p><script>alert(1)</script>   <style>p{}</style>\n<span>Line 2</span>"
        assert clean_html_text(raw) == "Hello & world ! Line 2"

    def test_content_hash_is_normalized_and_deterministic(self) -> None:
        h1 = compute_content_hash("Intro to ChromaDB!", "Learn vector search.")
        h2 = compute_content_hash("intro to chromadb", "learn vector search")
        assert h1 == h2
        assert len(h1) == 64

    def test_build_embedding_text_includes_title_tags_and_snippet(self) -> None:
        text = build_embedding_text(
            "Building ETL",
            "A" * 600,
            tags=["data", "postgres"],
            max_body_chars=50,
        )
        assert "Building ETL" in text
        assert "Tags: data, postgres" in text
        assert "A" * 50 in text
        assert "A" * 51 not in text


class TestDeduplicator:
    def test_cosine_similarity_handles_zero_and_parallel_vectors(self) -> None:
        assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0
        assert cosine_similarity([1.0, 2.0], [2.0, 4.0]) == pytest.approx(1.0)

    def test_exact_hash_short_circuits_before_chroma(self) -> None:
        vector_client = MagicMock()
        result = evaluate_article_duplication(
            article_id=2,
            content_hash="abc",
            embedding=[1.0, 0.0],
            existing_hash_map={"abc": 1},
            vector_client=vector_client,
        )
        assert result.is_duplicate is True
        assert result.duplicate_of_id == 1
        assert result.reason == "exact_hash"
        vector_client.query_similar.assert_not_called()

    def test_semantic_duplicate_and_cluster_match_and_self_skip(self) -> None:
        vector_client = MagicMock()
        vector_client.query_similar.return_value = [
            {"id": "5", "metadata": {"article_id": 5}, "similarity": 1.0},
            {"id": "3", "metadata": {"article_id": 3, "cluster_id": 9}, "similarity": 0.94},
        ]
        dup = evaluate_article_duplication(
            article_id=5,
            content_hash="new",
            embedding=[1.0, 0.0],
            existing_hash_map={},
            vector_client=vector_client,
        )
        assert dup.is_duplicate is True
        assert dup.duplicate_of_id == 3
        assert dup.cluster_id == 9
        assert dup.reason == "semantic"

        vector_client.query_similar.return_value = [
            {"id": "3", "metadata": {"article_id": 3, "cluster_id": 0}, "similarity": 0.81},
        ]
        clustered = evaluate_article_duplication(
            article_id=6,
            content_hash="other",
            embedding=[1.0, 0.0],
            existing_hash_map={},
            vector_client=vector_client,
        )
        assert clustered.is_duplicate is False
        assert clustered.matched_article_id == 3
        assert clustered.cluster_id is None
        assert clustered.reason == "cluster_match"


class TestClassifier:
    def test_classifies_all_four_categories_and_other(self) -> None:
        embedder = _KeywordEmbedder()
        classifier = TopicClassifier(embedder)

        assert len(classifier.prototypes) == len(CATEGORY_DESCRIPTIONS)
        assert classifier.classify(embedder.embed_text("Kotlin Jetpack Compose UI"), tags=["android"]).category == ArticleCategory.ANDROID
        assert classifier.classify(embedder.embed_text("Apache Spark ETL on Postgres"), tags=["data"]).category == ArticleCategory.DATA
        assert classifier.classify(embedder.embed_text("RAG pipelines with ChromaDB and LLM"), tags=["ai"]).category == ArticleCategory.AI
        assert classifier.classify(embedder.embed_text("React NextJS TypeScript CSS"), tags=["web"]).category == ArticleCategory.WEB
        assert classifier.classify(embedder.embed_text("Completely unrelated cooking recipe")).category == ArticleCategory.OTHER


class TestPhase3Runner:
    def test_runner_creates_cluster_and_updates_postgres_and_chroma(self) -> None:
        now = datetime(2026, 12, 25, 8, 0, tzinfo=timezone.utc)
        rows = [
            {
                "id": 10,
                "source": "devto",
                "title": "PostgreSQL Lakehouse Guide",
                "raw_summary": "<p>Postgres ETL pipeline with Airflow</p>",
                "tags": ["dataengineering"],
                "published_at": now,
            },
            {
                "id": 11,
                "source": "hackernews",
                "title": "Postgres ETL Deep Dive",
                "raw_summary": "Spark and SQL analytics",
                "tags": ["data"],
                "published_at": now,
            },
        ]

        fake_db = MagicMock()
        fake_db.get_articles_for_processing.return_value = rows
        fake_db.get_content_hash_map.return_value = {}
        fake_db.get_article_by_id.return_value = {
            "id": 10,
            "title": "PostgreSQL Lakehouse Guide",
            "category": "data",
        }
        fake_db.create_topic_cluster.return_value = 99

        fake_vector = MagicMock()
        fake_vector.query_similar.side_effect = [
            [],
            [{"id": "10", "metadata": {"article_id": 10, "cluster_id": 0}, "similarity": 0.80}],
        ]

        stats = process_pending_articles(
            db_client=fake_db,
            vector_client=fake_vector,
            embedder=_KeywordEmbedder(),
            settings=_make_settings(),
        )

        assert stats.total_loaded == 2
        assert stats.processed == 2
        assert stats.unique == 2
        assert stats.clustered == 1
        assert stats.clusters_created == 1
        assert stats.categories == {"data": 2}
        fake_db.create_topic_cluster.assert_called_once()
        fake_db.assign_articles_to_cluster.assert_called_once_with(99, [10])
        fake_vector.update_metadata.assert_called_once_with("10", {"cluster_id": 99})
        fake_db.refresh_cluster_stats.assert_called_once_with(99)
        assert fake_vector.upsert_embeddings.call_count == 2
        assert fake_db.update_processed_article.call_count == 2
