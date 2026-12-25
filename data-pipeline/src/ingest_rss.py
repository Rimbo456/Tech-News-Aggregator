import os
from datetime import datetime, timezone
from pathlib import Path

import feedparser
import psycopg
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

rss_url = os.environ["RSS_URL"]
feed = feedparser.parse(rss_url)

if not feed.entries:
    raise RuntimeError(f"RSS không có bài viết hoặc không đọc được: {rss_url}")

connection_settings = {
    "host": "localhost",
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.environ["POSTGRES_DB"],
    "user": os.environ["POSTGRES_USER"],
    "password": os.environ["POSTGRES_PASSWORD"],
}

with psycopg.connect(**connection_settings) as connection:
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id BIGSERIAL PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                published_at TIMESTAMPTZ,
                summary TEXT NOT NULL DEFAULT '',
                ingested_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)

        inserted = 0
        source = feed.feed.get("title", rss_url)

        for entry in feed.entries:
            url = entry.get("link")
            title = entry.get("title")
            if not url or not title:
                continue

            published = entry.get("published_parsed")
            published_at = (
                datetime(*published[:6], tzinfo=timezone.utc)
                if published
                else None
            )

            cursor.execute(
                """
                INSERT INTO articles (source, title, url, published_at, summary)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (url) DO NOTHING
                """,
                (source, title, url, published_at, entry.get("summary", "")),
            )
            inserted += cursor.rowcount

print(f"Đọc {len(feed.entries)} bài; thêm mới {inserted} bài.")