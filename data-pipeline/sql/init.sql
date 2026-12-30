-- Schema khởi tạo cho Tech News Aggregator (PostgreSQL 16+)
-- Idempotent: có thể chạy lại an toàn nhiều lần qua init_db.py

-- Trigger function tự động cập nhật cột updated_at
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. Cụm chủ đề (nhóm các bài viết cùng nói về một sự kiện/chủ đề)
CREATE TABLE IF NOT EXISTS topic_clusters (
    id                  BIGSERIAL PRIMARY KEY,
    label               TEXT NOT NULL,
    summary             TEXT NOT NULL DEFAULT '',
    primary_category    TEXT NOT NULL DEFAULT 'other'
                        CHECK (primary_category IN ('android', 'data', 'ai', 'web', 'other')),
    article_count       INTEGER NOT NULL DEFAULT 0 CHECK (article_count >= 0),
    source_count        INTEGER NOT NULL DEFAULT 0 CHECK (source_count >= 0),
    hot_score           REAL NOT NULL DEFAULT 0.0,
    first_published_at  TIMESTAMPTZ,
    last_published_at   TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Bảng bài viết chính (tương thích ngược với prototype cũ và mở rộng cho DE pipeline)
CREATE TABLE IF NOT EXISTS articles (
    id                  BIGSERIAL PRIMARY KEY,
    external_id         TEXT,
    source              TEXT NOT NULL,
    source_name         TEXT NOT NULL DEFAULT '',
    source_type         TEXT NOT NULL DEFAULT 'rss'
                        CHECK (source_type IN ('api', 'rss')),
    title               TEXT NOT NULL,
    url                 TEXT NOT NULL UNIQUE,
    canonical_url       TEXT,
    author              TEXT,
    tags                TEXT[] NOT NULL DEFAULT '{}',
    raw_summary         TEXT NOT NULL DEFAULT '',
    content_clean       TEXT NOT NULL DEFAULT '',
    content_hash        TEXT,
    published_at        TIMESTAMPTZ,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Tương tác gốc từ nguồn (dùng tính hot_score)
    score               INTEGER NOT NULL DEFAULT 0,
    comments_count      INTEGER NOT NULL DEFAULT 0,
    engagement_raw      JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- Kết quả NLP / Vector DB / Dedup / Clustering
    category            TEXT NOT NULL DEFAULT 'other'
                        CHECK (category IN ('android', 'data', 'ai', 'web', 'other')),
    category_confidence REAL CHECK (category_confidence IS NULL OR (category_confidence >= 0.0 AND category_confidence <= 1.0)),
    cluster_id          BIGINT REFERENCES topic_clusters(id) ON DELETE SET NULL,
    is_duplicate        BOOLEAN NOT NULL DEFAULT FALSE,
    duplicate_of_id     BIGINT REFERENCES articles(id) ON DELETE SET NULL,
    embedding_id        TEXT,

    -- Xếp hạng & Tóm tắt chọn lọc
    hot_score           REAL NOT NULL DEFAULT 0.0,
    quality_score       REAL NOT NULL DEFAULT 0.0,
    llm_summary         TEXT,
    is_featured         BOOLEAN NOT NULL DEFAULT FALSE,

    -- Trạng thái pipeline
    processing_status   TEXT NOT NULL DEFAULT 'raw'
                        CHECK (processing_status IN ('raw', 'processed', 'failed'))
);

-- Migration nhẹ nếu bảng articles cũ đã tồn tại từ prototype ingest_rss.py
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'articles' AND column_name = 'summary'
    ) AND NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'articles' AND column_name = 'raw_summary'
    ) THEN
        ALTER TABLE articles RENAME COLUMN summary TO raw_summary;
    END IF;
END $$;

ALTER TABLE articles ADD COLUMN IF NOT EXISTS external_id TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_name TEXT NOT NULL DEFAULT '';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'rss';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS canonical_url TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS author TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS tags TEXT[] NOT NULL DEFAULT '{}';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS raw_summary TEXT NOT NULL DEFAULT '';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS content_clean TEXT NOT NULL DEFAULT '';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS content_hash TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
ALTER TABLE articles ADD COLUMN IF NOT EXISTS score INTEGER NOT NULL DEFAULT 0;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS comments_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS engagement_raw JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'other';
ALTER TABLE articles ADD COLUMN IF NOT EXISTS category_confidence REAL;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS cluster_id BIGINT REFERENCES topic_clusters(id) ON DELETE SET NULL;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS is_duplicate BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS duplicate_of_id BIGINT REFERENCES articles(id) ON DELETE SET NULL;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS embedding_id TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS hot_score REAL NOT NULL DEFAULT 0.0;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS quality_score REAL NOT NULL DEFAULT 0.0;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS llm_summary TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS is_featured BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS processing_status TEXT NOT NULL DEFAULT 'raw';

-- Backfill canonical_url cho bản ghi cũ nếu còn null
UPDATE articles SET canonical_url = url WHERE canonical_url IS NULL;

-- Bổ sung CHECK constraints nếu bảng articles được migrate từ prototype cũ
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_articles_source_type') THEN
        ALTER TABLE articles
            ADD CONSTRAINT chk_articles_source_type
            CHECK (source_type IN ('api', 'rss'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_articles_category') THEN
        ALTER TABLE articles
            ADD CONSTRAINT chk_articles_category
            CHECK (category IN ('android', 'data', 'ai', 'web', 'other'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_articles_category_confidence') THEN
        ALTER TABLE articles
            ADD CONSTRAINT chk_articles_category_confidence
            CHECK (category_confidence IS NULL OR (category_confidence >= 0.0 AND category_confidence <= 1.0));
    END IF;
    -- Đảm bảo processing_status chỉ dùng 3 trạng thái: raw, processed, failed
    UPDATE articles
    SET processing_status = 'raw'
    WHERE processing_status NOT IN ('raw', 'processed', 'failed');

    ALTER TABLE articles DROP CONSTRAINT IF EXISTS chk_articles_processing_status;
    ALTER TABLE articles
        ADD CONSTRAINT chk_articles_processing_status
        CHECK (processing_status IN ('raw', 'processed', 'failed'));
END $$;

-- 3. Snapshot metric tương tác theo thời gian (tính velocity & trend chart)
CREATE TABLE IF NOT EXISTS article_metrics_snapshots (
    id              BIGSERIAL PRIMARY KEY,
    article_id      BIGINT NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    score           INTEGER NOT NULL DEFAULT 0,
    comments_count  INTEGER NOT NULL DEFAULT 0,
    hot_score       REAL NOT NULL DEFAULT 0.0,
    captured_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Log vận hành pipeline (observability & audit)
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id                   BIGSERIAL PRIMARY KEY,
    run_name             TEXT NOT NULL DEFAULT 'daily_ingest',
    status               TEXT NOT NULL DEFAULT 'running'
                         CHECK (status IN ('running', 'success', 'partial_failure', 'failed')),
    started_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at          TIMESTAMPTZ,
    articles_fetched     INTEGER NOT NULL DEFAULT 0,
    articles_inserted    INTEGER NOT NULL DEFAULT 0,
    articles_updated     INTEGER NOT NULL DEFAULT 0,
    articles_duplicated  INTEGER NOT NULL DEFAULT 0,
    articles_failed      INTEGER NOT NULL DEFAULT 0,
    source_stats         JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message        TEXT
);

-- Indexes phục vụ dedup, pipeline query và REST API của Backend
CREATE UNIQUE INDEX IF NOT EXISTS uq_articles_canonical_url
    ON articles (canonical_url)
    WHERE canonical_url IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_articles_source_external_id
    ON articles (source, external_id)
    WHERE external_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_articles_category_published
    ON articles (category, published_at DESC)
    WHERE is_duplicate = FALSE;

CREATE INDEX IF NOT EXISTS idx_articles_hot_score
    ON articles (hot_score DESC)
    WHERE is_duplicate = FALSE;

CREATE INDEX IF NOT EXISTS idx_articles_cluster_id
    ON articles (cluster_id)
    WHERE cluster_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_articles_content_hash
    ON articles (content_hash)
    WHERE content_hash IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_articles_processing_status
    ON articles (processing_status);

CREATE INDEX IF NOT EXISTS idx_metrics_snapshots_article_time
    ON article_metrics_snapshots (article_id, captured_at DESC);

CREATE INDEX IF NOT EXISTS idx_topic_clusters_hot_score
    ON topic_clusters (hot_score DESC);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started_at
    ON pipeline_runs (started_at DESC);

-- Triggers tự cập nhật updated_at (idempotent)
DROP TRIGGER IF EXISTS trg_topic_clusters_updated_at ON topic_clusters;
CREATE TRIGGER trg_topic_clusters_updated_at
    BEFORE UPDATE ON topic_clusters
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_articles_updated_at ON articles;
CREATE TRIGGER trg_articles_updated_at
    BEFORE UPDATE ON articles
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
