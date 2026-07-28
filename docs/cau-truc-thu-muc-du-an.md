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

## 3. Chi Tiết Module `backend/` (FastAPI / Node.js - NestJS)

### 3.1. Phiên bản FastAPI (Python)

```
backend/
├── Dockerfile
├── requirements.txt
├── .env.example
├── alembic.ini                     # Cấu hình migration DB
│
├── src/
│   ├── __init__.py
│   ├── config.py                   # Cấu hình app, load .env
│   ├── dependencies.py             # Dependency Injection (get_db, get_current_user...)
│   │
│   ├── api/                        # REST API Endpoints
│   │   ├── __init__.py
│   │   ├── v1/
│   │   │   ├── __init__.py
│   │   │   ├── router.py           # Gộp toàn bộ router v1
│   │   │   ├── feed.py             # Endpoint /feed - danh sách bài viết
│   │   │   ├── search.py           # Endpoint /search - tìm kiếm (full-text/semantic)
│   │   │   ├── bookmarks.py        # Endpoint /bookmarks - lưu bài yêu thích
│   │   │   └── auth.py             # Endpoint /auth - đăng nhập/đăng ký
│   │
│   ├── db/                         # Database models & migrations
│   │   ├── __init__.py
│   │   ├── base.py                 # Base class cho SQLAlchemy models
│   │   ├── session.py              # Khởi tạo DB session/connection pool
│   │   ├── models/
│   │   │   ├── article.py
│   │   │   ├── user.py
│   │   │   └── bookmark.py
│   │   └── migrations/             # Alembic migration scripts
│   │       └── versions/
│   │
│   ├── services/                   # Logic xử lý nghiệp vụ (tách khỏi API layer)
│   │   ├── __init__.py
│   │   ├── feed_service.py
│   │   ├── search_service.py       # Gọi Vector DB để search ngữ nghĩa
│   │   ├── bookmark_service.py
│   │   └── auth_service.py         # JWT, hash password
│   │
│   ├── schemas/                    # Pydantic request/response models
│   │   ├── article.py
│   │   ├── user.py
│   │   └── bookmark.py
│   │
│   └── core/
│       ├── security.py             # JWT, OAuth2, password hashing
│       └── exceptions.py           # Custom exception handlers
│
├── main.py                         # Khởi tạo FastAPI app, mount router
└── tests/
    ├── test_feed.py
    ├── test_search.py
    └── test_auth.py
```

### 3.2. Phiên bản NestJS (Node.js) — nếu chọn thay thế

```
backend/
├── Dockerfile
├── package.json
├── tsconfig.json
├── .env.example
│
├── src/
│   ├── main.ts                     # Entrypoint bootstrap NestJS app
│   ├── app.module.ts
│   │
│   ├── api/                        # Modules theo tính năng (mỗi module = 1 domain)
│   │   ├── feed/
│   │   │   ├── feed.controller.ts
│   │   │   ├── feed.module.ts
│   │   │   └── feed.service.ts
│   │   ├── search/
│   │   │   ├── search.controller.ts
│   │   │   └── search.service.ts
│   │   ├── bookmarks/
│   │   │   ├── bookmarks.controller.ts
│   │   │   └── bookmarks.service.ts
│   │   └── auth/
│   │       ├── auth.controller.ts
│   │       ├── auth.service.ts
│   │       └── strategies/
│   │           └── jwt.strategy.ts
│   │
│   ├── db/                         # Entity & migration (TypeORM/Prisma)
│   │   ├── entities/
│   │   │   ├── article.entity.ts
│   │   │   ├── user.entity.ts
│   │   │   └── bookmark.entity.ts
│   │   └── migrations/
│   │
│   ├── common/
│   │   ├── guards/                 # AuthGuard, RolesGuard
│   │   ├── interceptors/
│   │   ├── filters/                 # Exception filters
│   │   └── dto/                    # Data Transfer Objects (validate input)
│   │
│   └── config/
│       └── configuration.ts
│
└── test/
    ├── feed.e2e-spec.ts
    └── auth.e2e-spec.ts
```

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
