# Tech News Aggregator — Web Client

Giao diện web xem tin công nghệ tổng hợp (Dev.to, Hacker News, Reddit, RSS) — đã lọc trùng lặp, gom cụm chủ đề, phân loại Android / Data / AI / Web.

**Trạng thái hiện tại:** chạy với **mock data** — dùng được độc lập, KHÔNG cần backend, PostgreSQL hay ChromaDB.

## Tech stack

- Next.js 16.5 (App Router + Turbopack) · React 19.3 · TypeScript
- Tailwind CSS v4 · shadcn/ui (preset `base-nova`, Base UI)
- React Compiler (tự memoization) · Cache Components / PPR
- Dark mode: `next-themes` (nút chuyển system → light → dark trên header)

## Yêu cầu

- **Node.js >= 20.9** — kiểm tra `node --version`; khuyên dùng LTS 22 hoặc 24 (`nvm install 22 && nvm use 22`)
- npm >= 10

## Bắt đầu nhanh

```bash
cd client/web
npm ci                            # LUÔN dùng npm ci, không dùng npm install (xem lưu ý bên dưới)
npm run dev                       # → http://localhost:3000
```

Không cần tạo `.env` — mock mode là mặc định.

> **Vì sao `npm ci`?** Lockfile (`package-lock.json`) đã commit — `npm ci` cài đúng từng version
> đã test, mọi người trên máy nhau ra y hệt nhau. Chỉ dùng `npm install` khi thêm/sửa dependency,
> và nhớ commit kèm `package-lock.json` thay đổi.

## Các trang có sẵn

| Route | Nội dung |
|---|---|
| `/` | Feed: tabs lọc chủ đề, card bài viết, skeleton loading |
| `/article/[id]` | Chi tiết + block "Tóm tắt AI" (chỗ chờ) + "Cùng chủ đề từ N nguồn" |
| `/search` | Tìm kiếm URL-driven (`?q=&category=`) — initial / results / no-results |
| URL lạ | Trang 404 custom (`not-found.tsx`) |
| Lỗi render | Error boundary (`error.tsx`) — nút Thử lại / Về trang chủ |

## Lệnh

| Lệnh | Tác dụng |
|---|---|
| `npm run dev` | Dev server, port 3000 (bận port: `npx next dev -p 3001`) |
| `npm run build` | Build production — **phải xanh trước khi merge/PR** |
| `npm run start` | Chạy bản build production |
| `npm run lint` | ESLint (phải sạch) |
| `npx shadcn@latest add <tên>` | Thêm component shadcn (button, card, dialog...) |

Mẹo:
- Test trên **điện thoại thật**: `npx next dev -H 0.0.0.0` → mở `http://<IP-máy-bạn>:3000` (cùng Wi-Fi)
- Filter/phân trang sau này để trên URL (`?q=&category=&page=`), đừng để client state — dễ nối backend

## Nối backend thật (khi xong)

1. Tạo file `client/web/.env.local`:
   ```
   NEXT_PUBLIC_API_URL=http://localhost:<port-backend>
   ```
   ⚠️ **Đừng dùng port 8000** — ChromaDB của docker-compose đang chiếm.
2. **Restart dev server** — biến `NEXT_PUBLIC_*` được thay thẳng vào bundle lúc build, đổi `.env` mà không restart = không có tác dụng.
3. Thêm `'use cache'` + `cacheLife(...)` cho các hàm service khi đã có fetch thật (chú thích sẵn trong `src/services/*.ts`).

Toàn bộ việc chuyển mock ↔ API thật nằm trong `src/services/` (cờ `USE_MOCK_API` trong `api-client.ts`) — **không phải sửa code trang nào cả**.

## Cấu trúc thư mục

```
src/
├── app/                     # App Router
│   ├── page.tsx             # Feed (trang chủ)
│   ├── article/[id]/        # Chi tiết bài viết
│   ├── search/              # Tìm kiếm
│   ├── error.tsx            # Error boundary toàn cục
│   ├── not-found.tsx        # 404
│   └── layout.tsx           # Root layout (Header/Footer/ThemeProvider)
├── components/
│   ├── article/             # ArticleCard, FeedView, ArticleDetail, skeletons
│   ├── search/              # SearchForm, SearchResults, SearchSkeleton
│   ├── layout/              # Header, Footer, ThemeToggle
│   └── ui/                  # shadcn components (đừng sửa tay trừ khi thật sự cần)
├── services/                # api-client + mock-data + feed/article/search service
├── types/article.ts         # Article / TopicCluster — khớp schema DB phía backend
└── lib/                     # cn (shadcn), format (timeAgo, formatNumber)
```

## Lưu ý cho người contribution

1. **Cache Components / PPR**: mọi truy cập dữ liệu động (`params`, `searchParams`, `fetch`) **bắt buộc nằm trong `<Suspense>`** — nếu không `next build` sẽ fail (blocking prerender). Xem mẫu ở cả 3 trang hiện có.
2. **Đừng đặt tên breakpoint `xs:`** — Tailwind default không có `xs`, class sẽ chết im lặng.
3. **Button của Base UI**: render thành `<a>` phải thêm `nativeButton={false}` (xem `ArticleDetail.tsx`). Tutorial shadcn cũ dùng `asChild` — **không áp dụng** cho codebase này.
4. **Types**: `src/types/article.ts` phải khớp contract backend (`docs/api-spec.yaml` — sẽ viết khi chốt contract).
5. Trước khi push: `npm run build && npm run lint` phải xanh.
6. `.env*`, `.next`, `node_modules` đã được ignore sẵn bởi `.gitignore` của app — vẫn nên kiểm tra `git status` trước khi commit.