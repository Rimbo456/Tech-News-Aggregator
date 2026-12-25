import logging
from datetime import datetime, timezone
from typing import Any

import feedparser
import httpx
from pydantic import BaseModel, Field

from src.schemas.article import ArticleSource, RawArticle, SourceType
from src.scrapers.base_scraper import BaseScraper
from src.utils.url import normalize_url

logger = logging.getLogger(__name__)


class RssFeedConfig(BaseModel):
    name: str = Field(..., min_length=1)
    url: str = Field(..., min_length=1)
    default_tag: str = "tech"


def _parse_entry_datetime(entry: dict[str, Any]) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed is None:
        return None
    try:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _extract_entry_summary(entry: dict[str, Any]) -> str:
    summary = entry.get("summary") or ""
    if summary:
        return str(summary)
    content = entry.get("content")
    if isinstance(content, list) and content:
        first = content[0]
        if isinstance(first, dict) and first.get("value"):
            return str(first["value"])
    return ""


class RssScraper(BaseScraper):
    """Crawler đọc nhiều RSS/Atom feed có timeout và retry qua httpx + feedparser."""

    source_key = ArticleSource.RSS.value

    def __init__(
        self,
        feeds: list[RssFeedConfig],
        *,
        http_client: httpx.Client | None = None,
        rate_limit_delay: float = 0.3,
    ) -> None:
        super().__init__(http_client=http_client, rate_limit_delay=rate_limit_delay)
        self.feeds = feeds

    def fetch_articles(self) -> list[RawArticle]:
        articles: list[RawArticle] = []
        failures: list[str] = []

        for idx, feed_cfg in enumerate(self.feeds):
            if idx > 0:
                self._sleep_rate_limit()

            try:
                raw_xml = self.fetch_text(feed_cfg.url)
                parsed = feedparser.parse(raw_xml)
            except Exception as exc:
                logger.warning("RSS lỗi khi đọc '%s' (%s): %s", feed_cfg.name, feed_cfg.url, exc)
                failures.append(f"{feed_cfg.name}: {exc}")
                continue

            if not parsed.entries:
                logger.warning("RSS feed '%s' không có bài viết nào.", feed_cfg.name)
                continue

            feed_title = (parsed.feed.get("title") or feed_cfg.name).strip()
            for entry in parsed.entries:
                article = self._to_raw_article(entry, feed_cfg, feed_title)
                if article is not None:
                    articles.append(article)

        if failures and len(failures) == len(self.feeds):
            raise RuntimeError(f"Tất cả RSS feed đều lỗi: {'; '.join(failures)}")

        return articles

    def _to_raw_article(
        self,
        entry: dict[str, Any],
        feed_cfg: RssFeedConfig,
        feed_title: str,
    ) -> RawArticle | None:
        url = (entry.get("link") or "").strip()
        title = (entry.get("title") or "").strip()
        if not url or not title:
            return None

        tags = [feed_cfg.default_tag]
        for raw_tag in entry.get("tags") or []:
            term = raw_tag.get("term") if isinstance(raw_tag, dict) else None
            if term:
                tags.append(str(term))

        external_id = (entry.get("id") or "").strip() or None
        return RawArticle(
            external_id=external_id,
            source=self.source_key,
            source_name=feed_title,
            source_type=SourceType.RSS,
            title=title,
            url=url,
            canonical_url=normalize_url(url),
            author=entry.get("author"),
            tags=tags,
            raw_summary=_extract_entry_summary(entry),
            published_at=_parse_entry_datetime(entry),
            engagement_raw={"feed_url": feed_cfg.url},
        )
