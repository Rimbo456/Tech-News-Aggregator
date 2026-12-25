import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from src.schemas.article import ArticleSource, RawArticle, SourceType
from src.scrapers.base_scraper import BaseScraper
from src.utils.url import normalize_url

logger = logging.getLogger(__name__)

HN_ALGOLIA_SEARCH_URL = "https://hn.algolia.com/api/v1/search"
HN_ITEM_URL = "https://news.ycombinator.com/item?id={item_id}"


class HackerNewsScraper(BaseScraper):
    """Crawler thu thập bài viết từ Hacker News qua Algolia Search API."""

    source_key = ArticleSource.HACKERNEWS.value

    def __init__(
        self,
        *,
        lookback_hours: int = 48,
        hits_per_page: int = 50,
        min_points: int = 10,
        http_client: httpx.Client | None = None,
        rate_limit_delay: float = 0.2,
    ) -> None:
        super().__init__(http_client=http_client, rate_limit_delay=rate_limit_delay)
        self.lookback_hours = lookback_hours
        self.hits_per_page = hits_per_page
        self.min_points = min_points

    def fetch_articles(self) -> list[RawArticle]:
        since_dt = datetime.now(timezone.utc) - timedelta(hours=self.lookback_hours)
        since_ts = int(since_dt.timestamp())

        params = {
            "tags": "story",
            "numericFilters": f"created_at_i>={since_ts},points>={self.min_points}",
            "hitsPerPage": self.hits_per_page,
        }
        payload = self.fetch_json(HN_ALGOLIA_SEARCH_URL, params=params)
        hits = payload.get("hits", []) if isinstance(payload, dict) else []

        articles: list[RawArticle] = []
        for hit in hits:
            article = self._to_raw_article(hit)
            if article is not None:
                articles.append(article)
        return articles

    def _to_raw_article(self, hit: dict[str, Any]) -> RawArticle | None:
        object_id = str(hit.get("objectID") or "").strip()
        title = (hit.get("title") or "").strip()
        if not object_id or not title:
            return None

        hn_url = HN_ITEM_URL.format(item_id=object_id)
        url = (hit.get("url") or hn_url).strip()
        created_at_i = hit.get("created_at_i")
        published_at = (
            datetime.fromtimestamp(int(created_at_i), tz=timezone.utc)
            if created_at_i is not None
            else None
        )
        points = max(0, int(hit.get("points") or 0))
        num_comments = max(0, int(hit.get("num_comments") or 0))

        tags = [str(tag) for tag in (hit.get("_tags") or []) if not str(tag).startswith("author_")]

        return RawArticle(
            external_id=object_id,
            source=self.source_key,
            source_name="Hacker News",
            source_type=SourceType.API,
            title=title,
            url=url,
            canonical_url=normalize_url(url),
            author=hit.get("author"),
            tags=tags,
            raw_summary=hit.get("story_text") or "",
            published_at=published_at,
            score=points,
            comments_count=num_comments,
            engagement_raw={
                "hn_url": hn_url,
                "points": points,
                "num_comments": num_comments,
            },
        )
