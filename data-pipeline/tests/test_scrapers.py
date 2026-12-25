from unittest.mock import MagicMock

import httpx
import pytest

from src.schemas.article import PipelineRunStatus, RawArticle
from src.scrapers.base_scraper import BaseScraper, _is_retryable_error
from src.scrapers.devto_scraper import DevToScraper
from src.scrapers.hackernews_scraper import HackerNewsScraper
from src.scrapers.reddit_scraper import RedditScraper
from src.scrapers.rss_scraper import RssFeedConfig, RssScraper
from src.scrapers.runner import load_sources_config, run_ingestion
from src.utils.url import normalize_url


def _mock_http_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


class TestUrlNormalizer:
    def test_strips_tracking_params_fragment_port_and_trailing_slash(self) -> None:
        raw = "HTTPS://Example.COM:443/blog/post/?utm_source=hn&b=2&fbclid=xyz&a=1#comments"
        assert normalize_url(raw) == "https://example.com/blog/post?a=1&b=2"

    def test_keeps_root_slash_and_non_default_port(self) -> None:
        assert normalize_url("http://example.com:8080/") == "http://example.com:8080/"
        assert normalize_url("http://example.com:80/news/") == "http://example.com/news"

    def test_returns_non_http_unchanged(self) -> None:
        assert normalize_url("  not-a-url  ") == "not-a-url"


class TestRetryClassification:
    def test_retries_only_transient_errors(self) -> None:
        req = httpx.Request("GET", "https://example.com")
        assert _is_retryable_error(httpx.ConnectTimeout("timeout")) is True
        assert (
            _is_retryable_error(
                httpx.HTTPStatusError("err", request=req, response=httpx.Response(429, request=req))
            )
            is True
        )
        assert (
            _is_retryable_error(
                httpx.HTTPStatusError("err", request=req, response=httpx.Response(503, request=req))
            )
            is True
        )
        assert (
            _is_retryable_error(
                httpx.HTTPStatusError("err", request=req, response=httpx.Response(403, request=req))
            )
            is False
        )
        assert (
            _is_retryable_error(
                httpx.HTTPStatusError("err", request=req, response=httpx.Response(404, request=req))
            )
            is False
        )


class TestDevToScraper:
    def test_parses_and_merges_duplicate_articles_across_tags(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            tag = request.url.params.get("tag")
            if tag == "ai":
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": 101,
                            "title": "Vector DB Guide",
                            "url": "https://dev.to/a/vector-db",
                            "canonical_url": "https://dev.to/a/vector-db?utm_source=devto",
                            "description": "Learn ChromaDB",
                            "published_timestamp": "2026-12-25T07:00:00Z",
                            "tag_list": ["ai", "chromadb"],
                            "positive_reactions_count": 30,
                            "comments_count": 5,
                            "user": {"name": "Alice"},
                        }
                    ],
                )
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 101,
                        "title": "Vector DB Guide",
                        "url": "https://dev.to/a/vector-db",
                        "description": "Learn ChromaDB",
                        "published_timestamp": "2026-12-25T07:00:00Z",
                        "tag_list": ["dataengineering"],
                        "positive_reactions_count": 42,
                        "comments_count": 8,
                        "user": {"username": "alice"},
                    }
                ],
            )

        with DevToScraper(
            tags=["ai", "dataengineering"],
            http_client=_mock_http_client(handler),
            rate_limit_delay=0,
        ) as scraper:
            articles = scraper.fetch_articles()

        assert len(articles) == 1
        article = articles[0]
        assert article.source == "devto"
        assert article.canonical_url == "https://dev.to/a/vector-db"
        assert article.score == 42
        assert article.comments_count == 8
        assert set(article.tags) == {"ai", "chromadb", "dataengineering"}


class TestHackerNewsScraper:
    def test_parses_external_and_ask_hn_items(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "hits": [
                        {
                            "objectID": "9001",
                            "title": "PostgreSQL 18 Features",
                            "url": "https://example.com/pg18/?ref=hn",
                            "author": "pgfan",
                            "points": 150,
                            "num_comments": 45,
                            "created_at_i": 1766640000,
                            "_tags": ["story", "author_pgfan"],
                        },
                        {
                            "objectID": "9002",
                            "title": "Ask HN: Best ETL tool in 2026?",
                            "url": None,
                            "story_text": "Curious what teams use",
                            "author": "deuser",
                            "points": 55,
                            "num_comments": 20,
                            "created_at_i": 1766643600,
                            "_tags": ["story", "ask_hn"],
                        },
                    ]
                },
            )

        with HackerNewsScraper(http_client=_mock_http_client(handler)) as scraper:
            articles = scraper.fetch_articles()

        assert len(articles) == 2
        assert articles[0].canonical_url == "https://example.com/pg18"
        assert articles[0].score == 150
        assert "author_pgfan" not in articles[0].tags
        assert articles[1].url == "https://news.ycombinator.com/item?id=9002"
        assert articles[1].raw_summary == "Curious what teams use"


class TestRedditScraper:
    def test_skips_stickied_and_isolates_subreddit_error(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "/r/blocked/" in str(request.url):
                return httpx.Response(403, json={"message": "Forbidden"})
            return httpx.Response(
                200,
                json={
                    "data": {
                        "children": [
                            {
                                "data": {
                                    "id": "pin1",
                                    "title": "Weekly Thread",
                                    "stickied": True,
                                    "permalink": "/r/dataengineering/comments/pin1/weekly/",
                                }
                            },
                            {
                                "data": {
                                    "id": "abc123",
                                    "title": "Open Lakehouse Tips",
                                    "stickied": False,
                                    "url": "https://example.com/lakehouse?utm_medium=social",
                                    "permalink": "/r/dataengineering/comments/abc123/tips/",
                                    "author": "data_dev",
                                    "score": 88,
                                    "num_comments": 19,
                                    "created_utc": 1766640000,
                                    "link_flair_text": "Article",
                                    "upvote_ratio": 0.94,
                                    "is_self": False,
                                }
                            },
                        ]
                    }
                },
            )

        with RedditScraper(
            subreddits=["blocked", "dataengineering"],
            http_client=_mock_http_client(handler),
            rate_limit_delay=0,
        ) as scraper:
            articles = scraper.fetch_articles()

        assert len(articles) == 1
        assert articles[0].source_name == "r/dataengineering"
        assert articles[0].canonical_url == "https://example.com/lakehouse"
        assert articles[0].tags == ["dataengineering", "article"]


class TestRssScraper:
    def test_parses_atom_updated_fallback_and_tags(self) -> None:
        sample_xml = """<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Web Dev Feed</title>
          <entry>
            <id>tag:web.dev,2026:1</id>
            <title>Modern CSS Layouts</title>
            <link href="https://web.dev/articles/css/?utm_source=rss" />
            <updated>2026-12-25T06:30:00Z</updated>
            <category term="CSS" />
            <summary>Clean layout guide</summary>
          </entry>
        </feed>
        """

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=sample_xml)

        with RssScraper(
            feeds=[RssFeedConfig(name="web.dev", url="https://web.dev/feed.xml", default_tag="web")],
            http_client=_mock_http_client(handler),
            rate_limit_delay=0,
        ) as scraper:
            articles = scraper.fetch_articles()

        assert len(articles) == 1
        article = articles[0]
        assert article.source_name == "Web Dev Feed"
        assert article.canonical_url == "https://web.dev/articles/css"
        assert article.published_at is not None
        assert article.tags == ["web", "css"]


class _FakeScraper(BaseScraper):
    def __init__(self, source_key: str, result: list[RawArticle] | Exception) -> None:
        super().__init__(http_client=_mock_http_client(lambda _: httpx.Response(200)))
        self.source_key = source_key
        self._result = result

    def fetch_articles(self) -> list[RawArticle]:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


class TestRunnerAndSourcesYaml:
    def test_default_sources_yaml_is_valid(self) -> None:
        cfg = load_sources_config()
        assert cfg.devto.enabled is True
        assert "android" in cfg.devto.tags
        assert "dataengineering" in cfg.reddit.subreddits
        assert len(cfg.rss.feeds) >= 1

    def test_run_ingestion_isolates_failed_source(self) -> None:
        good_article = RawArticle(
            source="devto",
            title="Async Python Patterns",
            url="https://dev.to/u/async-python",
        )
        fake_db = MagicMock()
        fake_db.start_pipeline_run.return_value = 7
        fake_db.upsert_raw_articles.return_value = (1, 0)

        record = run_ingestion(
            [
                _FakeScraper("devto", [good_article]),
                _FakeScraper("reddit", RuntimeError("HTTP 403")),
            ],
            db_client=fake_db,
        )

        assert record.status == PipelineRunStatus.PARTIAL_FAILURE
        assert record.articles_fetched == 1
        assert record.articles_inserted == 1
        assert record.articles_failed == 1
        assert record.source_stats["devto"]["status"] == "ok"
        assert record.source_stats["reddit"]["status"] == "error"
        fake_db.finish_pipeline_run.assert_called_once()
