# Data Pipeline

Module thu thập, làm sạch, embedding, lọc trùng lặp, phân cụm chủ đề, phân loại (`android`, `data`, `ai`, `web`), tính điểm **hot** và tóm tắt bài viết công nghệ.

## Cấu trúc hiện tại (Chặng 1 – Chặng 3)

```text
data-pipeline/
├── .env.example
├── pytest.ini
├── requirements.txt
├── sql/
│   └── init.sql                     # Schema PostgreSQL idempotent (tables, indexes, triggers)
├── src/
│   ├── config/settings.py           # Pydantic Settings (PostgreSQL, ChromaDB, NLP, Reddit/LLM keys)
│   ├── schemas/article.py           # Pydantic models & enums dùng chung toàn pipeline
│   ├── utils/url.py                 # Chuẩn hóa URL (canonical_url)
│   ├── scrapers/                    # Chặng 2: Dev.to, Hacker News, Reddit, RSS + runner.py
│   ├── processors/                  # Chặng 3: cleaner, embedder, deduplicator, classifier, runner
│   ├── storage/
│   │   ├── db_client.py             # PostgreSQL client (psycopg v3)
│   │   ├── vector_db_client.py      # ChromaDB HTTP client wrapper
│   │   └── init_db.py               # CLI áp dụng schema init.sql
│   └── ingest_rss.py                # Prototype RSS cũ (giữ tham khảo)
└── tests/
    ├── test_core.py
    ├── test_scrapers.py
    └── test_processors.py
```

## Thiết lập & Chạy nhanh

1. Tạo file `.env` từ `.env.example` (ở root cho `docker-compose.yml`, và tùy chọn `data-pipeline/.env`).
2. Cài thư viện:
   ```powershell
   pip install -r data-pipeline/requirements.txt
   ```
3. Khởi động PostgreSQL & ChromaDB:
   ```powershell
   docker compose up -d
   ```
4. Áp dụng schema PostgreSQL:
   ```powershell
   cd data-pipeline
   python -m src.storage.init_db
   ```
5. Chạy Chặng 2 (thu thập bài viết vào PostgreSQL):
   ```powershell
   cd data-pipeline
   python -m src.scrapers.runner --sources devto,hackernews,rss
   ```
6. Chạy Chặng 3 (làm sạch, embedding, ChromaDB, dedup, phân cụm & phân loại):
   ```powershell
   cd data-pipeline
   python -m src.processors.runner --limit 200
   ```
7. Chạy toàn bộ unit test:
   ```powershell
   cd data-pipeline
   pytest
   ```
