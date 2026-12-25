import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from src.schemas.article import ArticleSource, RawArticle, SourceType
from src.scrapers.base_scraper import BaseScraper, DEFAULT_USER_AGENT
from src.utils.url import normalize_url

logger = logging.getLogger(__name__)

REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
REDDIT_PUBLIC_BASE = "https://www.reddit.com"
REDDIT_OAUTH_BASE = "https://oauth.reddit.com"


class RedditScraper(BaseScraper):
    """Crawler thu thập bài viết từ các subreddit (hỗ trợ OAuth2 hoặc public JSON)."""

    source_key = ArticleSource.REDDIT.value

    def __init__(
        self,
        subreddits: list[str],
        *,
        sort: str = "hot",
        time_filter: str = "day",
        limit: int = 25,
        client_id: str | None = None,
        client_secret: str | None = None,
        user_agent: str = DEFAULT_USER_AGENT,
        http_client: httpx.Client | None = None,
        rate_limit_delay: float = 1.0,
    ) -> None:
        super().__init__(
            http_client=http_client,
            user_agent=user_agent,
            rate_limit_delay=rate_limit_delay,
        )
        self.subreddits = subreddits
        self.sort = sort
        self.time_filter = time_filter
        self.limit = limit
        self._client_id = client_id
        self._client_secret = client_secret
        self._user_agent = user_agent
        self._access_token: str | None = None

    def _get_auth_headers(self) -> tuple[str, dict[str, str]]:
        if not (self._client_id and self._client_secret):
            return (REDDIT_PUBLIC_BASE, {"User-Agent": self._user_agent})

        if self._access_token is None:
            response = self._http.post(
                REDDIT_TOKEN_URL,
                auth=(self._client_id, self._client_secret),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": self._user_agent},
            )
            response.raise_for_status()
            token_data = response.json()
            self._access_token = token_data["access_token"]

        return (
            REDDIT_OAUTH_BASE,
            {
                "Authorization": f"bearer {self._access_token}",
                "User-Agent": self._user_agent,
            },
        )

    def fetch_articles(self) -> list[RawArticle]:
        base_url, headers = self._get_auth_headers()
        articles: list[RawArticle] = []
        failures: list[str] = []

        for idx, subreddit in enumerate(self.subreddits):
            if idx > 0:
                self._sleep_rate_limit()

            suffix = "" if base_url == REDDIT_OAUTH_BASE else ".json"
            url = f"{base_url}/r/{subreddit}/{self.sort}{suffix}"
            params: dict[str, Any] = {"limit": self.limit}
            if self.sort == "top":
                params["t"] = self.time_filter

            try:
                payload = self.fetch_json(url, params=params, headers=headers)
            except Exception as exc:
                logger.warning("Reddit lỗi khi lấy r/%s: %s", subreddit, exc)
                failures.append(f"r/{subreddit}: {exc}")
                continue

            children = (
                (payload.get("data") or {}).get("children", [])
                if isinstance(payload, dict)
                else []
            )
            for child in children:
                data = child.get("data") if isinstance(child, dict) else None
                if not isinstance(data, dict):
                    continue
                article = self._to_raw_article(data, subreddit)
                if article is not None:
                    articles.append(article)

        if failures and len(failures) == len(self.subreddits):
            raise RuntimeError(f"Tất cả subreddit đều lỗi: {'; '.join(failures)}")

        return articles

    def _to_raw_article(self, data: dict[str, Any], subreddit: str) -> RawArticle | None:
        if data.get("stickied"):
            return None

        post_id = str(data.get("id") or "").strip()
        title = (data.get("title") or "").strip()
        if not post_id or not title:
            return None

        permalink = (data.get("permalink") or "").strip()
        reddit_url = f"https://www.reddit.com{permalink}" if permalink else ""
        raw_url = (data.get("url") or reddit_url).strip()
        url = raw_url if raw_url.startswith(("http://", "https://")) else reddit_url
        if not url:
            return None

        created_utc = data.get("created_utc")
        published_at = (
            datetime.fromtimestamp(float(created_utc), tz=timezone.utc)
            if created_utc is not None
            else None
        )
        score = max(0, int(data.get("score") or data.get("ups") or 0))
        comments_count = max(0, int(data.get("num_comments") or 0))
        tags = [subreddit.lower()]
        flair = (data.get("link_flair_text") or "").strip()
        if flair:
            tags.append(flair)

        return RawArticle(
            external_id=post_id,
            source=self.source_key,
            source_name=f"r/{subreddit}",
            source_type=SourceType.API,
            title=title,
            url=url,
            canonical_url=normalize_url(url),
            author=data.get("author"),
            tags=tags,
            raw_summary=(data.get("selftext") or "")[:2000],
            published_at=published_at,
            score=score,
            comments_count=comments_count,
            engagement_raw={
                "reddit_url": reddit_url,
                "score": score,
                "upvote_ratio": data.get("upvote_ratio"),
                "num_comments": comments_count,
                "is_self": bool(data.get("is_self")),
            },
        )
