from pydantic import BaseModel

from src.processors.deduplicator import cosine_similarity
from src.processors.embedder import Embedder
from src.schemas.article import ArticleCategory

CATEGORY_DESCRIPTIONS: dict[ArticleCategory, str] = {
    ArticleCategory.ANDROID: (
        "Android mobile app development, Kotlin, Jetpack Compose, Android Studio, "
        "Gradle, Google Play, Android SDK, mobile UI and performance."
    ),
    ArticleCategory.DATA: (
        "Data engineering, ETL/ELT pipelines, PostgreSQL, SQL, data warehouse, "
        "lakehouse, Apache Spark, Kafka, Airflow, Prefect, dbt, analytics, BigQuery."
    ),
    ArticleCategory.AI: (
        "Artificial intelligence, machine learning, deep learning, large language models, "
        "LLM, RAG, vector databases, ChromaDB, PyTorch, OpenAI, Gemini, AI agents, NLP."
    ),
    ArticleCategory.WEB: (
        "Web development, frontend and backend engineering, JavaScript, TypeScript, "
        "React, Next.js, HTML, CSS, browsers, REST API, Node.js, web performance."
    ),
}

CATEGORY_TAG_KEYWORDS: dict[ArticleCategory, set[str]] = {
    ArticleCategory.ANDROID: {
        "android",
        "androiddev",
        "kotlin",
        "jetpack",
        "jetpackcompose",
        "compose",
        "gradle",
        "kmp",
        "mobile",
    },
    ArticleCategory.DATA: {
        "data",
        "dataengineering",
        "database",
        "postgres",
        "postgresql",
        "sql",
        "etl",
        "spark",
        "pyspark",
        "kafka",
        "airflow",
        "prefect",
        "dbt",
        "bigquery",
        "snowflake",
        "analytics",
        "lakehouse",
    },
    ArticleCategory.AI: {
        "ai",
        "ml",
        "machinelearning",
        "deeplearning",
        "llm",
        "llms",
        "nlp",
        "genai",
        "rag",
        "openai",
        "gemini",
        "anthropic",
        "claude",
        "pytorch",
        "transformers",
        "chromadb",
        "vectordb",
        "agents",
        "artificialintelligence",
    },
    ArticleCategory.WEB: {
        "web",
        "webdev",
        "frontend",
        "javascript",
        "typescript",
        "react",
        "nextjs",
        "vue",
        "css",
        "html",
        "tailwind",
        "nodejs",
        "browsers",
        "http",
    },
}


class ClassificationResult(BaseModel):
    category: ArticleCategory
    confidence: float


class TopicClassifier:
    """Phân loại 4 chủ đề (android, data, ai, web) kết hợp tags + semantic prototype."""

    def __init__(
        self,
        embedder: Embedder,
        *,
        min_confidence: float = 0.25,
        tag_boost_per_match: float = 0.12,
        max_tag_boost: float = 0.24,
    ) -> None:
        self._embedder = embedder
        self._min_confidence = min_confidence
        self._tag_boost_per_match = tag_boost_per_match
        self._max_tag_boost = max_tag_boost
        self._prototypes: dict[ArticleCategory, list[float]] | None = None

    @property
    def prototypes(self) -> dict[ArticleCategory, list[float]]:
        if self._prototypes is None:
            categories = list(CATEGORY_DESCRIPTIONS.keys())
            vectors = self._embedder.embed_texts(
                [CATEGORY_DESCRIPTIONS[cat] for cat in categories]
            )
            self._prototypes = dict(zip(categories, vectors, strict=True))
        return self._prototypes

    def classify(
        self,
        embedding: list[float],
        tags: list[str] | None = None,
    ) -> ClassificationResult:
        normalized_tags = {tag.strip().lower().replace(" ", "") for tag in (tags or [])}
        raw_tags = {tag.strip().lower() for tag in (tags or [])}
        all_tags = normalized_tags | raw_tags

        best_category = ArticleCategory.OTHER
        best_score = 0.0

        for category, prototype_vec in self.prototypes.items():
            semantic_score = cosine_similarity(embedding, prototype_vec)
            keyword_matches = len(all_tags & CATEGORY_TAG_KEYWORDS[category])
            tag_boost = min(self._max_tag_boost, keyword_matches * self._tag_boost_per_match)
            combined_score = min(1.0, semantic_score + tag_boost)

            if combined_score > best_score:
                best_score = combined_score
                best_category = category

        if best_score < self._min_confidence:
            return ClassificationResult(
                category=ArticleCategory.OTHER,
                confidence=round(best_score, 4),
            )

        return ClassificationResult(
            category=best_category,
            confidence=round(best_score, 4),
        )
