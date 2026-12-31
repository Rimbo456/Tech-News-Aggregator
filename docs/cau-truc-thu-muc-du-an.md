# Cấu Trúc Thư Mục Dự Án: Tech News Aggregator

Tài liệu này mô tả cấu trúc thư mục từ **tổng quát** (toàn bộ repository) đến **chi tiết** (từng module: Data Pipeline, Backend, Web, Mobile).

---

## 1. Cấu Trúc Tổng Quát (Root Repository)

```
tech-news-aggregator/
├── .github/
│   └── workflows/
│       ├── de-pipeline-ci.yml
│       └── mobile-ci.yml
├── docs/
│   ├── architecture-diagram.png
│   └── api-spec.yaml
├── data-pipeline/
├── backend/
├── web/
├── mobile/
├── docker-compose.yml
├── .gitignore
└── README.md
```

| Thư mục/File | Vai trò |
|---|---|
| `.github/workflows/` | Chứa các pipeline CI/CD (test, build, lint) chạy tự động trên GitHub Actions |
| `docs/` | Tài liệu chung: sơ đồ kiến trúc, đặc tả API |
| `data-pipeline/` | Module thu thập & xử lý dữ liệu tin tức (Python) |
| `backend/` | Module cung cấp REST API cho Web & Mobile |
| `web/` | Ứng dụng web (Next.js) |
| `mobile/` | Ứng dụng di động (Kotlin/Jetpack Compose) |
| `docker-compose.yml` | Dựng toàn bộ hạ tầng local (DB, Backend...) bằng 1 lệnh |
| `README.md` | Giới thiệu, hướng dẫn cài đặt, kiến trúc tổng thể |

---

## 2. Chi Tiết Module `data-pipeline/` (Data Engineering — Python)

```
data-pipeline/
├── .env.example                    # Mẫu biến môi trường (API key, DB URL...)
├── Dockerfile                      # Đóng gói pipeline thành container
├── requirements.txt                # Danh sách thư viện Python (hoặc pyproject.toml)
├── pyproject.toml                  # (Tuỳ chọn) Cấu hình Poetry / build system
├── README.md                       # Hướng dẫn riêng cho module Data Pipeline
│
├── src/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py             # Load & validate biến môi trường (Pydantic Settings)
│   │
│   ├── scrapers/                   # Module cào tin từ các nguồn khác nhau
│   │   ├── __init__.py
│   │   ├── base_scraper.py         # Abstract class định nghĩa interface chung
│   │   ├── rss_scraper.py          # Cào tin qua RSS Feed (feedparser)
│   │   ├── http_scraper.py         # Cào tin qua HTTP request + BeautifulSoup
│   │   └── sources/                # Cấu hình danh sách nguồn tin (TechCrunch, VnExpress...)
│   │       └── sources.yaml
│   │
│   ├── processors/                 # Xử lý dữ liệu sau khi cào
│   │   ├── __init__.py
│   │   ├── cleaner.py              # Làm sạch HTML, ký tự thừa, chuẩn hoá text
│   │   ├── deduplicator.py         # Loại bài trùng lặp (hash, similarity check)
│   │   ├── summarizer.py           # Tóm tắt nội dung bằng LLM (OpenAI/Gemini API)
│   │   └── embedder.py             # Tạo vector embedding cho tìm kiếm ngữ nghĩa
│   │
│   ├── storage/                    # Lớp giao tiếp với nơi lưu trữ dữ liệu
│   │   ├── __init__.py
│   │   ├── db_client.py            # Kết nối PostgreSQL
│   │   └── vector_db_client.py     # Kết nối Vector DB (Qdrant/Pinecone/PGVector)
│   │
│   ├── schemas/                    # Định nghĩa cấu trúc dữ liệu (Pydantic models)
│   │   ├── __init__.py
│   │   └── article.py
│   │
│   └── pipeline.py                 # Entrypoint: định nghĩa flow (Prefect/Airflow) & lịch chạy
│
└── tests/
    ├── __init__.py
    ├── test_scrapers.py
    ├── test_processors.py
    └── test_pipeline.py
```

**Ghi chú thiết kế:**
- `scrapers/` tách theo nguồn/loại crawl để dễ mở rộng khi thêm nguồn tin mới.
- `processors/` xử lý theo pipeline tuần tự: `cleaner → deduplicator → summarizer → embedder`.
- `storage/` cô lập logic kết nối DB để dễ thay đổi (VD: đổi từ PGVector sang Qdrant) mà không ảnh hưởng logic xử lý.

---

## 3. Chi Tiết Module `backend/` (FastAPI — Python)

REST API **read-only**, phục vụ dữ liệu bài viết từ PostgreSQL + ChromaDB dùng chung cho Web & Mobile. Backend **không** chứa background job (đó là domain của data-pipeline) và **không** sở hữu `docker-compose.yml` riêng (compose ở root repo là hạ tầng chung của cả team).

Mục này chia **hai cây thư mục**:

- **3.1 — MVP**: dạng đang xây ngay hôm nay (psycopg3 thuần, không ORM, không Alembic).
- **3.2 — Final**: dạng đích khi backend bắt đầu GHI dữ liệu (auth, bookmarks → SQLAlchemy + Alembic).
- **3.5 — lộ trình chuyển A → B**: khi nào và những file nào thay đổi.

### 3.1. Cây MVP

```
backend/
├── .env.example                # POSTGRES_*, CHROMA_* — cp thành .env là chạy
├── .gitignore                  # .venv/, __pycache__/, .env — độc lập với root gitignore
├── README.md                   # quickstart module: venv, cài deps, uvicorn :8001, lệnh test/lint
├── Dockerfile                  # stage cuối khi cần deploy
├── pyproject.toml              # MỘT chỗ duy nhất cho [tool.ruff] + [tool.pytest.ini_options]
├── requirements.txt            # runtime: fastapi, uvicorn[standard], psycopg[binary], pydantic-settings
├── requirements-dev.txt        # pytest, ruff, httpx — tách riêng khỏi runtime
│
├── src/
│   ├── __init__.py
│   ├── main.py                 # create_app() factory: lifespan, CORS, mount v1_router, exception handlers
│   ├── config.py               # Settings(BaseSettings): POSTGRES_*, CHROMA_* — get_settings() lru_cache
│   ├── dependencies.py         # get_db() — điểm vào DI; sau này get_current_user cắm vào đây
│   │
│   ├── api/                    # TẦNG 1 — HTTP thuần: parse request, gọi service, trả response
│   │   ├── __init__.py
│   │   └── v1/                 # versioning API từ ngày đầu
│   │       ├── __init__.py
│   │       ├── router.py       # v1_router = APIRouter(); include lần lượt từng endpoint module
│   │       └── endpoints/          # Định tuyến & điều phối request/response
│   │           ├── health.py       # GET /health — PG (SELECT 1) + ChromaDB (heartbeat)
│   │           ├── feed.py         # GET /feed?category=&limit=&offset= — chỉ bài processed, không trùng
│   │           ├── articles.py     # GET /articles/{id} — 404 qua NotFoundException
│   │           ├── search.py       # GET /search?q=&category=&limit= — full-text PG (semantic thêm sau)
│   │           └── clusters.py     # GET /clusters/{id} + GET /clusters/{id}/articles
│   │
│   ├── services/               # TẦNG 2 — nghiệp vụ: KHÔNG SQL, không biết HTTP → test được bằng mock repo
│   │   ├── __init__.py
│   │   ├── feed.py             # quy tắc lọc (is_duplicate=FALSE, status=processed), sắp xếp
│   │   ├── article.py          # get bài viết + gộp related cùng cluster
│   │   ├── search.py           # build truy vấn full-text; điểm nối ChromaDB semantic sau này
│   │   └── cluster.py          # cluster + bài trong cụm (phục vụ "cùng chủ đề" của web)
│   │
│   ├── db/                     # TẦNG 3 — duy nhất được chạm SQL (psycopg3, không ORM ở MVP)
│   │   ├── __init__.py
│   │   └── connection.py       # connect()/context manager psycopg3; pool khi cần
│   │   
│   ├── repositories/       # nơi DUY NHẤT viết SQL — tách folder riêng cho rõ vai trò
│   │   ├── __init__.py
│   │   ├── article.py      # SQL bảng articles (+ snapshots khi job hot_score được làm)
│   │   └── cluster.py      # SQL bảng topic_clusters
│   │
│   ├── schemas/                # CONTRACTS — Pydantic models = response_model MỌI endpoint
│   │   ├── __init__.py
│   │   ├── common.py           # HealthOut, meta phân trang
│   │   └── article.py          # ArticleOut, ArticleDetailOut, ClusterOut — khớp types/article.ts của web
│   │
│   └── core/                   # cross-cutting
│       ├── __init__.py
│       ├── exceptions.py       # NotFoundException... + handler trả lỗi JSON đồng nhất
│       └── logging.py          # log chuẩn hóa (format, level theo env)
│
├── scripts/
│   ├── export_openapi.py       # /openapi.json → docs/api-spec.yaml (contract chính thức)
│   └── seed_data.py            # INSERT bài viết mẫu — dev backend không cần chờ pipeline
│
└── tests/
    ├── conftest.py             # fixtures: TestClient, DB test/skip-if-no-db
    ├── api/
    │   ├── test_health.py
    │   ├── test_feed.py
    │   ├── test_articles.py
    │   ├── test_search.py
    │   └── test_clusters.py
    └── services/
        └── test_feed_service.py  # logic lọc/sắp xếp test không cần DB thật
```

### 3.2. Cây Final (đích đến khi backend bắt đầu GHI: auth, bookmarks)

Ký hiệu: 🎯 = file MỚI được thêm · ✏️ = file có THAY ĐỔI nội dung · còn lại **giữ nguyên như MVP, không dời chỗ**.

```
backend/
├── alembic.ini                 # 🎯 khi backend tự quản schema thay đổi (migration có version)
├── alembic/                 # 🎯 lịch sử change có đánh số — upgrade/downgrade được
│   ├── env.py
│   └── versions/
│
├── src/
│   ├── main.py                 # ✏️ mount thêm router auth, bookmarks
│   ├── dependencies.py         # ✏️ thêm get_current_user()
│   │
│   ├── api/v1/
│   │   ├── router.py 
│   │   └── endpoints/
│   │       ├── (5 module MVP)      #   giữ nguyên
│   │       ├── auth.py             # 🎯 register/login/refresh token
│   │       └── bookmarks.py        # 🎯 lưu/bỏ lưu bài viết
│   │
│   ├── services/
│   │   ├── (4 service MVP)     #   giữ nguyên
│   │   ├── auth.py             # 🎯 nghiệp vụ xác thực
│   │   └── bookmark.py         # 🎯 nghiệp vụ bookmark
│   │
│   ├── db/
│   │   ├── base.py             # 🎯 DeclarativeBase — lớp cha cho các model ORM
│   │   └── session.py          # 🎯 engine + SessionLocal + get_db() — THAY connection.py
│   │   
│   ├── models/             # 🎯 class Python mirror bảng (SQLAlchemy ORM)
│   │   ├── article.py
│   │   ├── user.py         # 🎯
│   │   └── bookmark.py     # 🎯
│   │   
│   ├── repositories/
│   │   ├── article.py      # ✏️ conn → session; SQL phức tạp giữ lại được (text())
│   │   ├── cluster.py      # ✏️ như trên
│   │   ├── user.py         # 🎯
│   │   └── bookmark.py     # 🎯
│   │
│   ├── schemas/
│   │   ├── (common, article)   #   giữ nguyên
│   │   ├── user.py             # 🎯
│   │   └── bookmark.py         # 🎯
│   │
│   └── core/
│       ├── (exceptions, logging) # giữ nguyên
│       └── security.py         # 🎯 JWT, hash mật khẩu, OAuth2
│
└── tests/
    ├── (test MVP)              #   giữ nguyên
    ├── api/test_auth.py        # 🎯
    ├── api/test_bookmarks.py   # 🎯
    └── services/test_auth_service.py # 🎯
```

### 3.3. Luồng phụ thuộc một chiều (không chéo tầng — giống cả MVP lẫn Final)

```
HTTP → api/v1/ → services/ → db/repositories/ → PostgreSQL
         ↕            ↕
      schemas/  (hợp đồng — dùng xuyên suốt, là nguồn sinh OpenAPI)
```

### 3.4. Nguyên tắc thiết kế

1. **Không code chết**: cây MVP chỉ chứa file phục vụ 6 endpoint web thực sự gọi (`/health`, `/feed`, `/articles/{id}`, `/search`, `/clusters/{id}`, `/clusters/{id}/articles`). File của tính năng chưa tồn tại KHÔNG nằm trong cây — chúng nằm ở bảng slot 3.6.
2. **Không đụng hạ tầng của ai**: hạ tầng = `docker-compose.yml` ở root repo (PostgreSQL + ChromaDB dùng chung); backend không có compose riêng.
3. **`response_model` cho mọi endpoint** → `/openapi.json` sạch → export qua `scripts/export_openapi.py` thành `docs/api-spec.yaml` → sinh TypeScript types cho web (thay bản viết tay).
4. **Chạy port 8001** — port 8000 đã thuộc ChromaDB trong docker-compose.
5. **Sở hữu schema đi theo người ghi**: hiện pipeline ghi → schema thuộc `data-pipeline/sql/init.sql`; backend chỉ đọc. Khi backend bắt đầu ghi (bảng users/bookmarks) → quyền sở hữu chuyển sang Alembic (mục 3.5).
6. **Mở rộng bằng cách THÊM file, không DỜI file**: mọi tính năng mới rơi vào thư mục có sẵn (xem 3.2 — zero file dời chỗ).

### 3.5. Lộ trình chuyển MVP → Final (psycopg3 → SQLAlchemy + Alembic)

**Điều kiện kích hoạt**: backend bắt đầu GHI dữ liệu qua API (tính năng auth/bookmarks được duyệt). Trước đó: KHÔNG làm — ORM/Alembic lúc read-only là overhead thuần.

| Bước | Việc | Chi tiết |
|---|---|---|
| 1 | Baseline schema hiện có | `alembic stamp head` — DB đang chạy (do `init.sql` dựng) trở thành version 0 của Alembic, không mất dữ liệu |
| 2 | Thêm `base.py` + `models/` | Class ORM cho các bảng backend sở hữu (users, bookmarks); bảng articles/cluster giữ model nếu cần đọc bằng ORM |
| 3 | `session.py` thay `connection.py` | engine + SessionLocal; `dependencies.get_db()` yield Session. `connection.py` giải nghệ |
| 4 | Sửa `repositories/` | tham số `conn` → `session`; **query SQL phức tạp giữ nguyên được** dưới dạng `text()` (feed dùng partial index, JSONB, ARRAY — ORM không phải thay mọi thứ) |
| 5 | Chuyển quyền sở hữu schema | `init.sql` dừng quản DDL (chỉ còn là tài liệu tham khảo); mọi thay đổi bảng đi qua `alembic revision --autogenerate` + `upgrade`. Pipeline vẫn GHI dữ liệu nhưng không sửa cấu trúc |

> Ghi chú: Final **không bắt buộc bỏ hết SQL thô** — hybrid ORM + `text()` là điểm đến thực tế của đa số dự án FastAPI production.

### 3.6. Slot mở rộng (không cần refactor)

| Tính năng tương lai | Cắm vào đâu |
|---|---|
| Auth (JWT) | `core/security.py` + `api/v1/auth.py` + `services/auth.py` + `dependencies.get_current_user` + `schemas/user.py` (chi tiết ở cây 3.2) |
| Bookmarks (+ bảng users) | `api/v1/bookmarks.py` + `services/bookmark.py` + `db/repositories/bookmark.py` + `schemas/bookmark.py` — kèm theo, lúc này mới bổ sung Alembic (mục 3.5) |
| Semantic search ChromaDB | `services/search.py` gọi `chromadb` client (thêm dependency) — không đụng tầng khác |
| Background jobs | Không thuộc backend — pipeline + orchestrator (Prefect/Airflow) đảm nhận |

---
## 4. Chi Tiết Module `web/` (Next.js)

```
web/
├── package.json
├── next.config.js
├── tailwind.config.ts
├── tsconfig.json
├── .env.local.example
│
├── public/                         # Static assets (favicon, logo, images)
│   ├── favicon.ico
│   └── logo.svg
│
├── src/
│   ├── app/                        # Next.js App Router
│   │   ├── layout.tsx              # Layout gốc (Header, Footer, Providers)
│   │   ├── page.tsx                # Trang chủ / Dashboard
│   │   ├── globals.css
│   │   │
│   │   ├── (dashboard)/            # Route group: Dashboard tổng quan
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx
│   │   │
│   │   ├── article/
│   │   │   └── [id]/
│   │   │       └── page.tsx        # Trang chi tiết bài viết
│   │   │
│   │   ├── search/
│   │   │   └── page.tsx            # Trang kết quả tìm kiếm
│   │   │
│   │   ├── bookmarks/
│   │   │   └── page.tsx            # Trang danh sách bài đã lưu
│   │   │
│   │   └── login/
│   │       └── page.tsx
│   │
│   ├── components/                 # UI Components tái sử dụng
│   │   ├── ui/                     # Component nguyên tử (Button, Card, Input...)
│   │   │   ├── Button.tsx
│   │   │   ├── Card.tsx
│   │   │   └── Input.tsx
│   │   ├── layout/
│   │   │   ├── Header.tsx
│   │   │   ├── Sidebar.tsx
│   │   │   └── Footer.tsx
│   │   ├── article/
│   │   │   ├── ArticleCard.tsx
│   │   │   └── ArticleList.tsx
│   │   └── charts/
│   │       └── TrendChart.tsx      # Biểu đồ xu hướng (Recharts)
│   │
│   ├── services/                   # Gọi API tới Backend
│   │   ├── api-client.ts           # Cấu hình axios/fetch instance chung
│   │   ├── feed.service.ts
│   │   ├── search.service.ts
│   │   └── auth.service.ts
│   │
│   ├── hooks/                      # Custom React Hooks
│   │   ├── useFeed.ts
│   │   └── useAuth.ts
│   │
│   ├── store/                      # State management (Zustand/Redux)
│   │   └── useAppStore.ts
│   │
│   ├── types/                      # TypeScript type definitions
│   │   ├── article.ts
│   │   └── user.ts
│   │
│   └── lib/
│       └── utils.ts                # Hàm tiện ích dùng chung
│
└── tests/
    ├── ArticleCard.test.tsx
    └── feed.service.test.ts
```

---

## 5. Chi Tiết Module `mobile/` (Kotlin Multiplatform — Android & iOS)
 
Dùng **Kotlin Multiplatform (KMP)** để dùng chung tầng data/domain giữa Android và iOS, chỉ viết riêng UI cho từng nền tảng (Compose Multiplatform cho Android, hoặc SwiftUI cho iOS nếu muốn UI native 100%).
 
```
mobile/
├── build.gradle.kts                 # Root Gradle config
├── settings.gradle.kts              # Khai báo các modules: shared, androidApp
├── gradle.properties
├── gradle/
│   └── libs.versions.toml           # Version Catalog - quản lý version thư viện tập trung
│
├── shared/                          # [MODULE DÙNG CHUNG - KMP]
│   ├── build.gradle.kts             # Cấu hình targets: android, iosArm64, iosSimulatorArm64...
│   │
│   └── src/
│       ├── commonMain/               # Code Kotlin dùng chung cho cả Android & iOS
│       │   └── kotlin/com/example/technews/
│       │       ├── data/
│       │       │   ├── remote/
│       │       │   │   ├── ApiService.kt          # Ktor Client - gọi API Backend
│       │       │   │   └── dto/
│       │       │   │       └── ArticleDto.kt
│       │       │   ├── local/
│       │       │   │   ├── AppDatabase.kt         # SQLDelight - DB dùng chung đa nền tảng
│       │       │   │   └── ArticleQueries.sq       # File định nghĩa query SQLDelight
│       │       │   └── repository/
│       │       │       ├── ArticleRepository.kt
│       │       │       └── BookmarkRepository.kt
│       │       │
│       │       ├── domain/
│       │       │   ├── model/
│       │       │   │   └── Article.kt
│       │       │   └── usecase/
│       │       │       ├── GetFeedUseCase.kt
│       │       │       └── SearchArticlesUseCase.kt
│       │       │
│       │       ├── di/
│       │       │   └── AppModule.kt                # Koin module (DI đa nền tảng)
│       │       │
│       │       └── util/
│       │           └── DateFormatter.kt
│       │
│       ├── androidMain/              # Implementation riêng cho Android (actual)
│       │   └── kotlin/com/example/technews/
│       │       ├── data/local/
│       │       │   └── DatabaseDriverFactory.android.kt   # SQLDelight driver cho Android
│       │       └── di/
│       │           └── PlatformModule.android.kt
│       │
│       ├── iosMain/                  # Implementation riêng cho iOS (actual)
│       │   └── kotlin/com/example/technews/
│       │       ├── data/local/
│       │       │   └── DatabaseDriverFactory.ios.kt       # SQLDelight driver cho iOS
│       │       └── di/
│       │           └── PlatformModule.ios.kt
│       │
│       └── commonTest/
│           └── kotlin/com/example/technews/
│               └── ArticleRepositoryTest.kt
│
├── androidApp/                       # [ỨNG DỤNG ANDROID - Jetpack Compose]
│   ├── build.gradle.kts
│   ├── proguard-rules.pro
│   │
│   └── src/main/
│       ├── AndroidManifest.xml
│       │
│       ├── kotlin/com/example/technews/android/
│       │   ├── TechNewsApplication.kt      # Application class, khởi tạo Koin
│       │   │
│       │   ├── ui/                         # Jetpack Compose Screens
│       │   │   ├── theme/
│       │   │   │   ├── Color.kt
│       │   │   │   ├── Theme.kt
│       │   │   │   └── Type.kt
│       │   │   ├── navigation/
│       │   │   │   └── AppNavGraph.kt
│       │   │   ├── feed/
│       │   │   │   ├── FeedScreen.kt
│       │   │   │   └── FeedViewModel.kt
│       │   │   ├── detail/
│       │   │   │   ├── ArticleDetailScreen.kt
│       │   │   │   └── ArticleDetailViewModel.kt
│       │   │   ├── search/
│       │   │   │   ├── SearchScreen.kt
│       │   │   │   └── SearchViewModel.kt
│       │   │   ├── bookmarks/
│       │   │   │   ├── BookmarksScreen.kt
│       │   │   │   └── BookmarksViewModel.kt
│       │   │   └── widget/
│       │   │       └── NewsAppWidget.kt    # App Widget hiển thị tin mới trên home screen
│       │   │
│       │   └── worker/
│       │       ├── SyncNewsWorker.kt        # WorkManager - đồng bộ tin tức ngầm
│       │       └── WorkerModule.kt          # Đăng ký Worker qua Koin
│       │
│       └── res/
│           ├── values/
│           │   ├── strings.xml
│           │   └── themes.xml
│           ├── drawable/
│           └── mipmap/
│
└── iosApp/                           # [ỨNG DỤNG iOS - SwiftUI]
    ├── iosApp.xcodeproj/              # Xcode project
    ├── Podfile                        # (Nếu dùng CocoaPods để nhúng module `shared`)
    │
    └── iosApp/
        ├── iOSApp.swift               # Entry point (@main)
        ├── ContentView.swift          # Root view + khởi tạo Koin (initKoin)
        │
        ├── Screens/
        │   ├── Feed/
        │   │   ├── FeedView.swift
        │   │   └── FeedViewModel.swift    # Wrap ViewModel Kotlin bằng Swift (hoặc dùng SKIE/Kotlin-Swift Export)
        │   ├── Detail/
        │   │   └── ArticleDetailView.swift
        │   ├── Search/
        │   │   └── SearchView.swift
        │   └── Bookmarks/
        │       └── BookmarksView.swift
        │
        ├── Components/                # SwiftUI components tái sử dụng
        │   └── ArticleCard.swift
        │
        ├── Widget/                    # WidgetKit - Home Screen Widget cho iOS
        │   └── NewsWidget.swift
        │
        └── Resources/
            ├── Assets.xcassets
            └── Info.plist
```
 
**Ghi chú kiến trúc Mobile (KMP):**
- **`shared/`** chứa toàn bộ logic dùng chung: gọi API (Ktor), lưu trữ local (SQLDelight), domain model, use-case và Dependency Injection (Koin) — giúp Android & iOS không phải viết lại 2 lần.
- **`commonMain`** là code Kotlin thuần chạy trên cả 2 nền tảng; `androidMain`/`iosMain` chỉ chứa phần **platform-specific** (VD: driver DB, cấu hình network riêng theo OS) thông qua cơ chế `expect`/`actual`.
- **`androidApp/`** chỉ tập trung vào UI (Jetpack Compose) và các API riêng của Android (WorkManager, App Widget) — không chứa logic nghiệp vụ, toàn bộ đã nằm ở `shared/`.
- **`iosApp/`** là project Xcode riêng, UI viết bằng SwiftUI, import module `shared` (qua CocoaPods hoặc XCFramework/Swift Package) để tái sử dụng toàn bộ tầng data/domain.
- Có thể cân nhắc dùng **Compose Multiplatform** để dùng chung cả UI cho Android & iOS nếu muốn tối đa hoá code reuse, thay vì viết UI riêng bằng SwiftUI như cấu trúc trên.
---

## 6. Tổng Kết Nguyên Tắc Tổ Chức Thư Mục

1. **Phân tách theo domain/module trước, theo loại file sau** (VD: `article/ArticleCard.tsx` thay vì gom hết vào `components/`).
2. Mỗi module (`data-pipeline`, `backend`, `web`, `mobile`) có `Dockerfile`, file cấu hình môi trường và `tests/` riêng, độc lập triển khai.
3. Tầng **API/UI** không chứa logic nghiệp vụ trực tiếp — luôn đi qua `services/` hoặc `repository/`.
4. Đặt tên thư mục nhất quán số ít/số nhiều xuyên suốt dự án (khuyến nghị số nhiều: `scrapers`, `services`, `components`).
5. File cấu hình nhạy cảm (`.env`) không commit — chỉ commit `.env.example`.
