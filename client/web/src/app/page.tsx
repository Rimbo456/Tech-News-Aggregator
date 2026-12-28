import { Suspense } from "react";
import { FeedSkeleton } from "@/components/article/FeedSkeleton";
import { FeedView } from "@/components/article/FeedView";
import { getFeed } from "@/services/feed.service";

/**
 * Trang chủ — Feed tin tức tổng hợp.
 *
 * Pattern PPR (Cache Components): shell tĩnh (heading + skeleton) prerender
 * lúc build, phần feed nằm trong <Suspense> và stream vào lúc request.
 *
 * - Mock data hiện tại: FeedList chạy thuần, không IO — vẫn giữ nguyên pattern
 *   này để khi thay bằng `fetch()` backend thật thì không phải sửa cấu trúc
 *   (nếu không có Suspense, `next build` sẽ fail vì blocking prerender).
 * - Khi nối backend thật: cân nhắc thêm `'use cache'` + `cacheLife('minutes')`
 *   cho getFeed() nếu muốn cache phía server thay vì stream mỗi request.
 */
export default function HomePage() {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">
          Tin công nghệ mới
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Tổng hợp từ Dev.to, Hacker News, Reddit và RSS — đã tự động lọc trùng
          lặp và gom cụm chủ đề.
        </p>
      </div>
      <Suspense fallback={<FeedSkeleton />}>
        <FeedList />
      </Suspense>
    </main>
  );
}

async function FeedList() {
  const articles = await getFeed();
  return <FeedView articles={articles} />;
}