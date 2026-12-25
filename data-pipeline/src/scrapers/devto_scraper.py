import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from src.schemas.article import ArticleSource, RawArticle, SourceType
from src.scrapers.base_scraper import BaseScraper
from src.utils.url import normalize_url

logger = logging.getLogger(__name__)

DEVTO_API_URL = "https://dev.to/api/articles"


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_tags(raw_tags: Any, fallback_tag: str) -> list[str]:
    tags: list[str] = []
    if isinstance(raw_tags, list):
        tags.extend(str(item) for item in raw_tags)
    elif isinstance(raw_tags, str):
        tags.extend(part.strip() for part in raw_tags.split(","))
    tags.append(fallback_tag)
    return tags


class DevToScraper(BaseScraper):
    """Crawler thu thập bài viết từ Dev.to REST API theo danh sách tags."""

    source_key = ArticleSource.DEVTO.value

    def __init__(
        self,
        tags: list[str],
        *,
        per_page: int = 20,
        top_days: int | None = 7,
        http_client: httpx.Client | None = None,
        rate_limit_delay: float = 0.4,
    ) -> None:
        super().__init__(http_client=http_client, rate_limit_delay=rate_limit_delay)
        self.tags = tags
        self.per_page = per_page
        self.top_days = top_days

    def fetch_articles(self) -> list[RawArticle]:
        by_id: dict[str, RawArticle] = {}
        failures: list[str] = []

        for idx, tag in enumerate(self.tags):
            if idx > 0:
                self._sleep_rate_limit()
            params: dict[str, Any] = {"tag": tag, "per_page": self.per_page}
            if self.top_days is not None:
                params["top"] = self.top_days

            try:
                items = self.fetch_json(DEVTO_API_URL, params=params)
            except Exception as exc:
                logger.warning("Dev.to lỗi khi lấy tag '%s': %s", tag, exc)
                failures.append(f"{tag}: {exc}")
                continue

            if not isinstance(items, list):
                logger.warning("Dev.to trả dữ liệu không phải list cho tag '%s'", tag)
                continue

            for item in items:
                article = self._to_raw_article(item, tag)
                if article is None:
                    continue
                key = article.external_id or article.canonical_url or article.url
                existing = by_id.get(key)
                if existing is None:
                    by_id[key] = article
                else:
                    merged_tags = list(dict.fromkeys([*existing.tags, *article.tags]))
                    existing.tags = merged_tags
                    existing.score = max(existing.score, article.score)
                    existing.comments_count = max(
                        existing.comments_count, article.comments_count
                    )

        if failures and len(failures) == len(self.tags):
            raise RuntimeError(f"Tất cả tag Dev.to đều lỗi: {'; '.join(failures)}")

        return list(by_id.values())

    def _to_raw_article(self, item: dict[str, Any], tag: str) -> RawArticle | None:
        title = (item.get("title") or "").strip()
        url = (item.get("url") or "").strip()
        if not title or not url:
            return None

        user = item.get("user") or {}
        canonical_raw = (item.get("canonical_url") or url).strip()
        score = max(0, int(item.get("positive_reactions_count") or 0))
        comments_count = max(0, int(item.get("comments_count") or 0))

        return RawArticle(
            external_id=str(item["id"]) if item.get("id") is not None else None,
            source=self.source_key,
            source_name=f"devto:{tag}",
            source_type=SourceType.API,
            title=title,
            url=url,
            canonical_url=normalize_url(canonical_raw),
            author=user.get("name") or user.get("username"),
            tags=_parse_tags(item.get("tag_list"), tag),
            raw_summary=item.get("description") or "",
            published_at=_parse_iso_datetime(
                item.get("published_timestamp") or item.get("published_at")
            ),
            score=score,
            comments_count=comments_count,
            engagement_raw={
                "positive_reactions_count": score,
                "public_reactions_count": int(item.get("public_reactions_count") or 0),
                "comments_count": comments_count,
                "reading_time_minutes": int(item.get("reading_time_minutes") or 0),
            },
        )
