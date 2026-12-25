from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class SourceType(StrEnum):
    API = "api"
    RSS = "rss"


class ArticleSource(StrEnum):
    DEVTO = "devto"
    HACKERNEWS = "hackernews"
    REDDIT = "reddit"
    RSS = "rss"


class ArticleCategory(StrEnum):
    ANDROID = "android"
    DATA = "data"
    AI = "ai"
    WEB = "web"
    OTHER = "other"


class ProcessingStatus(StrEnum):
    RAW = "raw"
    CLEANED = "cleaned"
    EMBEDDED = "embedded"
    PROCESSED = "processed"
    FAILED = "failed"


class PipelineRunStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL_FAILURE = "partial_failure"
    FAILED = "failed"


class RawArticle(BaseModel):
    """Dữ liệu bài viết chuẩn hóa ngay sau bước crawl (trước NLP)."""

    external_id: str | None = None
    source: str = Field(..., min_length=1)
    source_name: str = ""
    source_type: SourceType = SourceType.RSS
    title: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    canonical_url: str | None = None
    author: str | None = None
    tags: list[str] = Field(default_factory=list)
    raw_summary: str = ""
    published_at: datetime | None = None
    score: int = Field(default=0, ge=0)
    comments_count: int = Field(default=0, ge=0)
    engagement_raw: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source", "title", "url")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Trường này không được để trống")
        return cleaned

    @field_validator("url")
    @classmethod
    def validate_http_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("URL phải bắt đầu bằng http:// hoặc https://")
        return value

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for tag in tags:
            cleaned = tag.strip().lower()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                result.append(cleaned)
        return result

    @model_validator(mode="after")
    def ensure_defaults(self) -> "RawArticle":
        if not self.canonical_url:
            self.canonical_url = self.url
        if not self.source_name:
            self.source_name = self.source
        if self.published_at is not None and self.published_at.tzinfo is None:
            self.published_at = self.published_at.replace(tzinfo=timezone.utc)
        return self


class ProcessedArticle(RawArticle):
    """Dữ liệu bài viết sau khi clean, embed, dedup, phân loại, chấm điểm và tóm tắt."""

    id: int | None = None
    content_clean: str = ""
    content_hash: str | None = None
    category: ArticleCategory = ArticleCategory.OTHER
    category_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    cluster_id: int | None = None
    is_duplicate: bool = False
    duplicate_of_id: int | None = None
    embedding_id: str | None = None
    hot_score: float = 0.0
    quality_score: float = 0.0
    llm_summary: str | None = None
    is_featured: bool = False
    processing_status: ProcessingStatus = ProcessingStatus.RAW


class TopicCluster(BaseModel):
    """Nhóm các bài viết cùng đưa tin về một sự kiện/chủ đề."""

    id: int | None = None
    label: str = Field(..., min_length=1)
    summary: str = ""
    primary_category: ArticleCategory = ArticleCategory.OTHER
    article_count: int = Field(default=0, ge=0)
    source_count: int = Field(default=0, ge=0)
    hot_score: float = 0.0
    first_published_at: datetime | None = None
    last_published_at: datetime | None = None


class ArticleMetricsSnapshot(BaseModel):
    """Snapshot tương tác tại một thời điểm để tính tốc độ tăng nhiệt (velocity)."""

    article_id: int
    score: int = Field(default=0, ge=0)
    comments_count: int = Field(default=0, ge=0)
    hot_score: float = 0.0
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PipelineRunRecord(BaseModel):
    """Bản ghi theo dõi mỗi lần chạy pipeline."""

    id: int | None = None
    run_name: str = "daily_ingest"
    status: PipelineRunStatus = PipelineRunStatus.RUNNING
    articles_fetched: int = Field(default=0, ge=0)
    articles_inserted: int = Field(default=0, ge=0)
    articles_updated: int = Field(default=0, ge=0)
    articles_duplicated: int = Field(default=0, ge=0)
    articles_failed: int = Field(default=0, ge=0)
    source_stats: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
