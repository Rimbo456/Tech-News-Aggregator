from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PIPELINE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = PIPELINE_DIR.parent


class Settings(BaseSettings):
    """Cấu hình tập trung cho module data-pipeline.

    Ưu tiên đọc biến môi trường hệ thống, sau đó tới `data-pipeline/.env`
    và fallback về `.env` ở thư mục gốc của repository.
    """

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", PIPELINE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # PostgreSQL
    postgres_db: str = Field(..., alias="POSTGRES_DB")
    postgres_user: str = Field(..., alias="POSTGRES_USER")
    postgres_password: str = Field(..., alias="POSTGRES_PASSWORD")
    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, ge=1, le=65535, alias="POSTGRES_PORT")

    # ChromaDB HTTP Server
    chroma_host: str = Field(default="localhost", alias="CHROMA_HOST")
    chroma_port: int = Field(default=8000, ge=1, le=65535, alias="CHROMA_PORT")
    chroma_ssl: bool = Field(default=False, alias="CHROMA_SSL")
    chroma_collection: str = Field(
        default="tech_news_articles", alias="CHROMA_COLLECTION"
    )

    # NLP / Dedup / Clustering defaults
    embedding_model: str = Field(default="all-MiniLM-L6-v2", alias="EMBEDDING_MODEL")
    dedup_similarity_threshold: float = Field(
        default=0.90, ge=0.0, le=1.0, alias="DEDUP_SIMILARITY_THRESHOLD"
    )
    cluster_similarity_threshold: float = Field(
        default=0.72, ge=0.0, le=1.0, alias="CLUSTER_SIMILARITY_THRESHOLD"
    )

    # External API keys (optional in Phase 1)
    reddit_client_id: str | None = Field(default=None, alias="REDDIT_CLIENT_ID")
    reddit_client_secret: str | None = Field(default=None, alias="REDDIT_CLIENT_SECRET")
    reddit_user_agent: str = Field(
        default="tech-news-aggregator/0.1", alias="REDDIT_USER_AGENT"
    )
    llm_provider: str = Field(default="gemini", alias="LLM_PROVIDER")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")

    @property
    def postgres_conninfo(self) -> dict[str, str | int]:
        """Dict tham số truyền trực tiếp vào `psycopg.connect(**conninfo)`."""
        return {
            "host": self.postgres_host,
            "port": self.postgres_port,
            "dbname": self.postgres_db,
            "user": self.postgres_user,
            "password": self.postgres_password,
        }

    @property
    def schema_sql_path(self) -> Path:
        return PIPELINE_DIR / "sql" / "init.sql"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
