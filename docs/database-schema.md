# Tài Liệu Database Schema — Tech News Aggregator

Tài liệu mô tả cấu trúc lưu trữ dữ liệu chính thức cho module **`data-pipeline/`** và làm hợp đồng dữ liệu (data contract) cho **`backend/`**.

Nguồn sự thật (source of truth): [init.sql](../data-pipeline/sql/init.sql)

---

## 1. Tổng quan kiến trúc lưu trữ

| Hệ thống | Phiên bản | Vai trò |
|---|---|---|
| **PostgreSQL** | `16` | Lưu trữ quan hệ chính: bài viết, cụm chủ đề, snapshot tương tác, log chạy pipeline |
| **ChromaDB** | `1.5.x` (HTTP server) | Lưu trữ vector embedding (`cosine`) phục vụ lọc trùng ngữ nghĩa, phân cụm và tìm kiếm ngữ nghĩa |

---

## 2. Sơ đồ quan hệ (ER Diagram)

```mermaid
erDiagram
    topic_clusters ||--o{ articles : "groups (cluster_id)"
    articles ||--o{ articles : "duplicate_of (duplicate_of_id)"
    articles ||--o{ article_metrics_snapshots : "tracks (article_id)"

    topic_clusters {
        bigserial id PK
        text label
        text summary
        text primary_category
        integer article_count
        integer source_count
        real hot_score
        timestamptz first_published_at
        timestamptz last_published_at
        timestamptz created_at
        timestamptz updated_at
    }

    articles {
        bigserial id PK
        text external_id
        text source
        text source_name
        text source_type
        text title
        text url UK
        text canonical_url UK
        text author
        text[] tags
        text raw_summary
        text content_clean
        text content_hash
        timestamptz published_at
        timestamptz ingested_at
        timestamptz updated_at
        integer score
        integer comments_count
        jsonb engagement_raw
        text category
        real category_confidence
        bigint cluster_id FK
        boolean is_duplicate
        bigint duplicate_of_id FK
        text embedding_id
        real hot_score
        real quality_score
        text llm_summary
        boolean is_featured
        text processing_status
    }

    article_metrics_snapshots {
        bigserial id PK
        bigint article_id FK
        integer score
        integer comments_count
        real hot_score
        timestamptz captured_at
    }

    pipeline_runs {
        bigserial id PK
        text run_name
        text status
        timestamptz started_at
        timestamptz finished_at
        integer articles_fetched
        integer articles_inserted
        integer articles_updated
        integer articles_duplicated
        integer articles_failed
        jsonb source_stats
        text error_message
    }
```

---

## 3. Chi tiết từng bảng

### 3.1. `topic_clusters`
Đại diện cho một cụm gồm nhiều bài viết cùng nói về một sự kiện/chủ đề (được gom dựa trên cosine similarity từ ChromaDB).

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Mô tả |
|---|---|---|---|
| `id` | `BIGSERIAL` | `PRIMARY KEY` | Khóa chính |
| `label` | `TEXT` | `NOT NULL` | Tiêu đề đại diện của cụm (tối đa 200 ký tự khi tạo từ runner) |
| `summary` | `TEXT` | `NOT NULL DEFAULT ''` | Tóm tắt tổng hợp cho cả cụm (Chặng 4 — LLM) |
| `primary_category` | `TEXT` | `NOT NULL DEFAULT 'other'`, `CHECK IN ('android','data','ai','web','other')` | Chủ đề chính của cụm |
| `article_count` | `INTEGER` | `NOT NULL DEFAULT 0`, `CHECK >= 0` | Số bài **không trùng lặp** trong cụm |
| `source_count` | `INTEGER` | `NOT NULL DEFAULT 0`, `CHECK >= 0` | Số nguồn (`source`) khác nhau trong cụm |
| `hot_score` | `REAL` | `NOT NULL DEFAULT 0.0` | Điểm nóng cấp cụm |
| `first_published_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm đăng sớm nhất trong cụm |
| `last_published_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm đăng mới nhất trong cụm |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm tạo bản ghi |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Tự cập nhật qua trigger `trg_topic_clusters_updated_at` |

### 3.2. `articles`
Bảng trung tâm lưu dữ liệu bài viết qua toàn bộ vòng đời (crawl → clean/NLP → rank/summarize → API).

| Nhóm | Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Mô tả |
|---|---|---|---|---|
| Định danh & Nguồn | `id` | `BIGSERIAL` | `PRIMARY KEY` | Khóa chính (cũng dùng làm `doc_id` dạng chuỗi bên ChromaDB) |
| | `external_id` | `TEXT` | `NULL` | ID gốc từ nguồn (Dev.to `id`, HN `objectID`, Reddit `id`, RSS `guid`) |
| | `source` | `TEXT` | `NOT NULL` | Mã nguồn (`devto`, `hackernews`, `reddit`, `rss`) |
| | `source_name` | `TEXT` | `NOT NULL DEFAULT ''` | Tên hiển thị nguồn (vd: `devto:ai`, `VnExpress Khoa học & Công nghệ`) |
| | `source_type` | `TEXT` | `NOT NULL DEFAULT 'rss'`, `CHECK IN ('api','rss')` | Phương thức thu thập |
| Nội dung & URL | `title` | `TEXT` | `NOT NULL` | Tiêu đề bài viết |
| | `url` | `TEXT` | `NOT NULL UNIQUE` | URL gốc |
| | `canonical_url` | `TEXT` | `NULL` (unique partial index khi `NOT NULL`) | URL đã chuẩn hóa (bỏ `utm_*`, fragment, trailing slash) để dedup |
| | `author` | `TEXT` | `NULL` | Tác giả |
| | `tags` | `TEXT[]` | `NOT NULL DEFAULT '{}'` | Danh sách tag chuẩn hóa chữ thường |
| | `raw_summary` | `TEXT` | `NOT NULL DEFAULT ''` | Mô tả/summary gốc từ nguồn (có thể chứa HTML) |
| | `content_clean` | `TEXT` | `NOT NULL DEFAULT ''` | Text sạch sau khi bóc HTML, chuẩn hóa Unicode/whitespace |
| | `content_hash` | `TEXT` | `NULL` | SHA-256 của `title + content_clean[:300]` phục vụ dedup tầng 1 |
| Thời gian | `published_at` | `TIMESTAMPTZ` | `NULL` | Thời gian đăng bài (UTC) |
| | `ingested_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm thu thập lần đầu |
| | `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Tự cập nhật qua trigger `trg_articles_updated_at` |
| Tương tác | `score` | `INTEGER` | `NOT NULL DEFAULT 0` | Điểm gốc (reactions Dev.to / points HN / upvotes Reddit) |
| | `comments_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Số lượng bình luận |
| | `engagement_raw` | `JSONB` | `NOT NULL DEFAULT '{}'` | Metadata tương tác thô theo từng nguồn |
| NLP & Clustering | `category` | `TEXT` | `NOT NULL DEFAULT 'other'`, `CHECK IN ('android','data','ai','web','other')` | Chủ đề phân loại |
| | `category_confidence` | `REAL` | `NULL`, `CHECK 0.0..1.0` | Độ tin cậy phân loại |
| | `cluster_id` | `BIGINT` | `NULL`, `FK → topic_clusters(id) ON DELETE SET NULL` | Cụm chủ đề liên quan |
| | `is_duplicate` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Đánh dấu bài trùng lặp |
| | `duplicate_of_id` | `BIGINT` | `NULL`, `FK → articles(id) ON DELETE SET NULL` | Trỏ về bài gốc nếu bị đánh dấu trùng |
| | `embedding_id` | `TEXT` | `NULL` | ID vector bên ChromaDB (mặc định bằng `id::text`) |
| Ranking & Summary | `hot_score` | `REAL` | `NOT NULL DEFAULT 0.0` | Điểm nóng xếp hạng bài viết |
| | `quality_score` | `REAL` | `NOT NULL DEFAULT 0.0` | Điểm chất lượng ("bài hay") |
| | `llm_summary` | `TEXT` | `NULL` | Bản tóm tắt tạo bởi LLM cho bài nổi bật |
| | `is_featured` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Cờ đánh dấu bài nổi bật |
| Vận hành | `processing_status` | `TEXT` | `NOT NULL DEFAULT 'raw'`, `CHECK IN ('raw','processed','failed')` | Trạng thái xử lý NLP (xem mục 4) |

### 3.3. `article_metrics_snapshots`
Lưu ảnh chụp tương tác theo từng mốc thời gian để tính **tốc độ tăng nhiệt (velocity)** và vẽ biểu đồ xu hướng.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Mô tả |
|---|---|---|---|
| `id` | `BIGSERIAL` | `PRIMARY KEY` | Khóa chính |
| `article_id` | `BIGINT` | `NOT NULL`, `FK → articles(id) ON DELETE CASCADE` | Bài viết được theo dõi |
| `score` | `INTEGER` | `NOT NULL DEFAULT 0` | Điểm tại thời điểm chụp |
| `comments_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Số bình luận tại thời điểm chụp |
| `hot_score` | `REAL` | `NOT NULL DEFAULT 0.0` | `hot_score` tại thời điểm chụp |
| `captured_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm ghi snapshot |

### 3.4. `pipeline_runs`
Log vận hành cho từng lần chạy ingestion để theo dõi sức khỏe nguồn tin và audit.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Mô tả |
|---|---|---|---|
| `id` | `BIGSERIAL` | `PRIMARY KEY` | Khóa chính |
| `run_name` | `TEXT` | `NOT NULL DEFAULT 'daily_ingest'` | Tên job/pipeline |
| `status` | `TEXT` | `NOT NULL DEFAULT 'running'`, `CHECK IN ('running','success','partial_failure','failed')` | Trạng thái kết thúc |
| `started_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | Thời điểm bắt đầu |
| `finished_at` | `TIMESTAMPTZ` | `NULL` | Thời điểm kết thúc |
| `articles_fetched` | `INTEGER` | `NOT NULL DEFAULT 0` | Tổng số bài crawl được |
| `articles_inserted` | `INTEGER` | `NOT NULL DEFAULT 0` | Số bài thêm mới vào `articles` |
| `articles_updated` | `INTEGER` | `NOT NULL DEFAULT 0` | Số bài đã tồn tại được cập nhật metric |
| `articles_duplicated` | `INTEGER` | `NOT NULL DEFAULT 0` | Số bài trùng lặp ghi nhận |
| `articles_failed` | `INTEGER` | `NOT NULL DEFAULT 0` | Số nguồn/lỗi phát sinh |
| `source_stats` | `JSONB` | `NOT NULL DEFAULT '{}'` | Thống kê chi tiết theo từng nguồn (`status`, `fetched`, `error`) |
| `error_message` | `TEXT` | `NULL` | Tổng hợp thông báo lỗi (nếu có) |

---

## 4. Vòng đời `processing_status`

Hiện tại pipeline xử lý NLP chạy **đồng bộ trong một lần** (`clean → hash → embed → dedup/cluster → classify → lưu Postgres & ChromaDB`), nên `processing_status` được rút gọn chỉ còn **3 trạng thái**:

- `raw`: Bài viết vừa được thu thập vào `articles`, chưa chạy NLP.
- `processed`: Đã hoàn tất xử lý NLP và lưu vector vào ChromaDB.
- `failed`: Gặp lỗi trong quá trình xử lý NLP (có thể chạy lại bằng `--reprocess`).

> **Ghi chú thiết kế:** Hai trạng thái trung gian `cleaned` và `embedded` đã được lược bỏ vì chưa có nhu cầu tách thành worker/queue độc lập. Có thể bổ sung lại sau nếu kiến trúc chuyển sang xử lý bất đồng bộ nhiều bước (vd: Kafka/Celery).

---

## 5. Indexes & Triggers

| Index / Trigger | Bảng | Mục đích |
|---|---|---|
| `uq_articles_canonical_url` | `articles` | Unique partial index (`WHERE canonical_url IS NOT NULL`) chống trùng URL |
| `uq_articles_source_external_id` | `articles` | Unique partial index (`WHERE external_id IS NOT NULL`) chống trùng theo ID nguồn |
| `idx_articles_category_published` | `articles` | Tối ưu API feed lọc theo chủ đề & thời gian (`WHERE is_duplicate = FALSE`) |
| `idx_articles_hot_score` | `articles` | Tối ưu truy vấn bảng xếp hạng tin nóng (`WHERE is_duplicate = FALSE`) |
| `idx_articles_cluster_id` | `articles` | Truy vấn các bài cùng cụm |
| `idx_articles_content_hash` | `articles` | Tra cứu nhanh dedup tầng 1 bằng SHA-256 |
| `idx_articles_processing_status` | `articles` | Lấy batch bài `raw`/`failed` cần xử lý |
| `idx_metrics_snapshots_article_time` | `article_metrics_snapshots` | Lấy lịch sử tương tác mới nhất theo bài |
| `idx_topic_clusters_hot_score` | `topic_clusters` | Sắp xếp cụm chủ đề nổi bật |
| `idx_pipeline_runs_started_at` | `pipeline_runs` | Xem lịch sử chạy pipeline gần nhất |
| `trg_topic_clusters_updated_at` | `topic_clusters` | Gọi `set_updated_at()` trước mỗi `UPDATE` |
| `trg_articles_updated_at` | `articles` | Gọi `set_updated_at()` trước mỗi `UPDATE` |

---

## 6. Đồng bộ dữ liệu với ChromaDB

- **Collection mặc định:** `tech_news_articles` (cấu hình qua `CHROMA_COLLECTION`), distance metric: **`cosine`**.
- **Document ID:** `str(articles.id)` (ánh xạ 1-1 với cột `articles.embedding_id`).
- **Metadata lưu kèm mỗi vector:**
  - `article_id` (`int`)
  - `source` (`str`)
  - `category` (`str`)
  - `is_duplicate` (`bool`) — pipeline chỉ query với `where={"is_duplicate": False}` để tránh chuỗi trùng lặp
  - `cluster_id` (`int`, `0` nếu chưa thuộc cụm)
  - `published_ts` (`int`, Unix epoch seconds)

---

## 7. Cách khởi tạo và cập nhật schema

- **Khởi tạo mới bằng Docker:** `docker-compose.yml` mount sẵn [init.sql](../data-pipeline/sql/init.sql) vào `/docker-entrypoint-initdb.d/01-init.sql`.
- **Áp dụng lại / migrate trên volume PostgreSQL đã tồn tại:**
  ```powershell
  cd data-pipeline
  python -m src.storage.init_db
  ```
  Script `init.sql` được viết **idempotent** (`IF NOT EXISTS`, `DROP ... IF EXISTS`, cập nhật an toàn `CHECK` constraint cho `processing_status`) nên có thể chạy lại nhiều lần không mất dữ liệu.
