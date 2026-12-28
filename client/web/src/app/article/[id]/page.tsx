import { Suspense } from "react";
import { ArticleDetail } from "@/components/article/ArticleDetail";
import { ArticleDetailSkeleton } from "@/components/article/ArticleDetailSkeleton";

/**
 * Trang chi tiết bài viết.
 *
 * Pattern PPR (Cache Components): page同步 giữ vai shell, toàn bộ data access
 * (params + getArticle + cluster) nằm trong <Suspense> qua ArticleDetail —
 * nếu không, `next build` fail vì blocking prerender.
 *
 * `notFound()` (id sai/không tồn tại) gọi bên trong ArticleDetail sẽ render
 * app/not-found.tsx.
 */
export default function ArticlePage({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  return (
    <Suspense fallback={<ArticleDetailSkeleton />}>
      <ArticleDetail params={params} />
    </Suspense>
  );
}