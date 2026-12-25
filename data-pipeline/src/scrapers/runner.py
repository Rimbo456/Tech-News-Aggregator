"""CLI chạy thu thập đa nguồn (Dev.to, Hacker News, Reddit, RSS) và lưu vào PostgreSQL.

Ví dụ:
    cd data-pipeline
    python -m src.scrapers.runner --dry-run --sources devto,hackernews
    python -m src.scrapers.runner
"""

import argparse
import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from src.config.settings import Settings, get_settings
from src.schemas.article import PipelineRunRecord, PipelineRunStatus, RawArticle
from src.scrapers.base_scraper import BaseScraper
from src.scrapers.devto_scraper import DevToScraper
from src.scrapers.hackernews_scraper import HackerNewsScraper
from src.scrapers.reddit_scraper import RedditScraper
from src.scrapers.rss_scraper import RssFeedConfig, RssScraper
from src.storage.db_client import PostgresClient

logger = logging.getLogger(__name__)

DEFAULT_SOURCES_CONFIG_PATH = (
    Path(__file__).resolve().parent / "sources" / "sources.yaml"
)


class DevToConfig(BaseModel):
    enabled: bool = True
    tags: list[str] = Field(default_factory=list)
    per_page: int = Field(default=20, ge=1, le=100)
    top_days: int | None = Field(default=7, ge=1)


class HackerNewsConfig(BaseModel):
    enabled: bool = True
    lookback_hours: int = Field(default=48, ge=1)
    hits_per_page: int = Field(default=50, ge=1, le=1000)
    min_points: int = Field(default=10, ge=0)


class RedditConfig(BaseModel):
    enabled: bool = True
    sort: str = "hot"
    time_filter: str = "day"
    limit: int = Field(default=25, ge=1, le=100)
    subreddits: list[str] = Field(default_factory=list)


class RssConfig(BaseModel):
    enabled: bool = True
    feeds: list[RssFeedConfig] = Field(default_factory=list)


class SourcesConfig(BaseModel):
    devto: DevToConfig = Field(default_factory=DevToConfig)
    hackernews: HackerNewsConfig = Field(default_factory=HackerNewsConfig)
    reddit: RedditConfig = Field(default_factory=RedditConfig)
    rss: RssConfig = Field(default_factory=RssConfig)


def load_sources_config(config_path: Path = DEFAULT_SOURCES_CONFIG_PATH) -> SourcesConfig:
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    return SourcesConfig.model_validate(data)


def build_scrapers(
    config: SourcesConfig,
    settings: Settings,
    selected_sources: set[str] | None = None,
) -> list[BaseScraper]:
    def _should_run(key: str, enabled: bool) -> bool:
        if not enabled:
            return False
        return selected_sources is None or key in selected_sources

    scrapers: list[BaseScraper] = []
    if _should_run("devto", config.devto.enabled) and config.devto.tags:
        scrapers.append(
            DevToScraper(
                tags=config.devto.tags,
                per_page=config.devto.per_page,
                top_days=config.devto.top_days,
            )
        )
    if _should_run("hackernews", config.hackernews.enabled):
        scrapers.append(
            HackerNewsScraper(
                lookback_hours=config.hackernews.lookback_hours,
                hits_per_page=config.hackernews.hits_per_page,
                min_points=config.hackernews.min_points,
            )
        )
    if _should_run("reddit", config.reddit.enabled) and config.reddit.subreddits:
        scrapers.append(
            RedditScraper(
                subreddits=config.reddit.subreddits,
                sort=config.reddit.sort,
                time_filter=config.reddit.time_filter,
                limit=config.reddit.limit,
                client_id=settings.reddit_client_id,
                client_secret=settings.reddit_client_secret,
                user_agent=settings.reddit_user_agent,
            )
        )
    if _should_run("rss", config.rss.enabled) and config.rss.feeds:
        scrapers.append(RssScraper(feeds=config.rss.feeds))

    return scrapers


def run_ingestion(
    scrapers: list[BaseScraper],
    *,
    db_client: PostgresClient | None = None,
    dry_run: bool = False,
    run_name: str = "multi_source_ingest",
) -> PipelineRunRecord:
    """Chạy lần lượt các scraper với cơ chế cô lập lỗi từng nguồn."""
    run_id: int | None = None
    if not dry_run and db_client is not None:
        run_id = db_client.start_pipeline_run(run_name=run_name)

    all_articles: list[RawArticle] = []
    source_stats: dict[str, Any] = {}
    errors: list[str] = []
    success_count = 0

    for scraper in scrapers:
        key = scraper.source_key
        try:
            with scraper:
                fetched = scraper.fetch_articles()
            all_articles.extend(fetched)
            source_stats[key] = {"status": "ok", "fetched": len(fetched)}
            success_count += 1
            logger.info("Nguồn '%s': lấy được %d bài viết.", key, len(fetched))
        except Exception as exc:
            error_text = str(exc)
            errors.append(f"{key}: {error_text}")
            source_stats[key] = {"status": "error", "fetched": 0, "error": error_text}
            logger.error("Nguồn '%s' thất bại: %s", key, error_text)

    inserted = 0
    updated = 0
    if not dry_run and db_client is not None and all_articles:
        try:
            inserted, updated = db_client.upsert_raw_articles(all_articles)
            logger.info(
                "Đã lưu PostgreSQL: thêm mới %d bài, cập nhật %d bài.",
                inserted,
                updated,
            )
        except Exception as exc:
            errors.append(f"postgres_upsert: {exc}")
            logger.error("Lỗi khi upsert vào PostgreSQL: %s", exc)

    if not scrapers:
        status = PipelineRunStatus.SUCCESS
    elif errors and success_count == 0:
        status = PipelineRunStatus.FAILED
    elif errors:
        status = PipelineRunStatus.PARTIAL_FAILURE
    else:
        status = PipelineRunStatus.SUCCESS

    record = PipelineRunRecord(
        id=run_id,
        run_name=run_name,
        status=status,
        articles_fetched=len(all_articles),
        articles_inserted=inserted,
        articles_updated=updated,
        articles_failed=len(errors),
        source_stats=source_stats,
        error_message="; ".join(errors) if errors else None,
    )

    if run_id is not None and db_client is not None:
        db_client.finish_pipeline_run(run_id, record)

    return record


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy ingestion đa nguồn")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_SOURCES_CONFIG_PATH,
        help="Đường dẫn file sources.yaml",
    )
    parser.add_argument(
        "--sources",
        type=str,
        default=None,
        help="Danh sách nguồn cách nhau bởi dấu phẩy (vd: devto,hackernews,reddit,rss)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chỉ crawl và in thống kê, không ghi vào PostgreSQL",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )

    settings = get_settings()
    config = load_sources_config(args.config)
    selected = (
        {item.strip().lower() for item in args.sources.split(",") if item.strip()}
        if args.sources
        else None
    )
    scrapers = build_scrapers(config, settings, selected_sources=selected)
    db_client = None if args.dry_run else PostgresClient(settings)

    record = run_ingestion(
        scrapers,
        db_client=db_client,
        dry_run=args.dry_run,
    )
    logger.info(
        "Hoàn tất (%s) | fetched=%d | inserted=%d | updated=%d | stats=%s",
        record.status.value,
        record.articles_fetched,
        record.articles_inserted,
        record.articles_updated,
        record.source_stats,
    )


if __name__ == "__main__":
    main()
