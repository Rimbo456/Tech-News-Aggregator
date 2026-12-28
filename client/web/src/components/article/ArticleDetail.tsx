import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  MessageSquare,
  Network,
  Sparkles,
  Star,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { RelativeTime } from "@/components/RelativeTime";
import { RelatedArticleCard } from "./RelatedArticleCard";
import { formatNumber } from "@/lib/format";
import { CATEGORY_LABELS, type Article, type TopicCluster } from "@/types/article";
import {
  getArticle,
  getCluster,
  getClusterArticles,
} from "@/services/article.service";

function hostnameOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

/**
 * Nội dung trang chi tiết bài viết (async server component, chạy trong
 * <Suspense> của page.tsx theo pattern PPR/Cache Components).
 *
 * TODO khi nối backend thật: bắt `ApiError` 404 từ getArticle → notFound().
 * TODO: generateMetadata(title theo bài) — cần chờ backend để có data thật.
 *
 * LƯU Ý (soft 404): với PPR/streaming, `notFound()` bên trong <Suspense>
 * render đúng UI 404 nhưng HTTP status vẫn là 200 — vì shell tĩnh đã được
 * gửi trước khi phần động resolve. UI người dùng không ảnh hưởng; nếu sau
 * này cần status 404 chuẩn (SEO), xử lý khi nối backend thật (vd: middleware
 * hoặc kiểm tra tồn tại bài trước khi stream).
 */
export async function ArticleDetail({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params;
  const articleId = Number(id);
  if (!Number.isInteger(articleId) || articleId <= 0) notFound();

  const article = await getArticle(articleId);
  if (!article) notFound();

  let related: Article[] = [];
  let cluster: TopicCluster | null = null;
  if (article.cluster_id) {
    [related, cluster] = await Promise.all([
      getClusterArticles(article.cluster_id, article.id),
      getCluster(article.cluster_id),
    ]);
  }

  const sourceCount = new Set([
    article.source,
    ...related.map((r) => r.source),
  ]).size;
  const bodyText =
    article.content_clean ||
    article.raw_summary ||
    "Bài viết này chưa có phần text trích xuất — hãy xem bản gốc ở nguồn.";

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-6 py-10">
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="size-3.5" aria-hidden />
        Về trang chủ
      </Link>

      {/* Tiêu đề + meta */}
      <div className="mt-8 flex flex-wrap items-center gap-2">
        <Badge variant="secondary">
          {CATEGORY_LABELS[article.category] ?? article.category}
        </Badge>
        <span className="text-xs text-muted-foreground">
          {article.source_name}
          {article.author ? ` · ${article.author}` : ""}
        </span>
      </div>

      <h1 className="mt-3 text-3xl leading-tight font-semibold tracking-tight">
        {article.title}
      </h1>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <RelativeTime iso={article.published_at} />
        {article.score > 0 && (
          <span className="inline-flex items-center gap-1">
            <Star className="size-3.5" aria-hidden />
            {formatNumber(article.score)} điểm
          </span>
        )}
        {article.comments_count > 0 && (
          <span className="inline-flex items-center gap-1">
            <MessageSquare className="size-3.5" aria-hidden />
            {formatNumber(article.comments_count)} bình luận
          </span>
        )}
      </div>

      {/* Tóm tắt AI (chỗ chờ của Chặng 4 pipeline) */}
      <section className="mt-8 rounded-xl border border-dashed p-4">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Sparkles className="size-4" aria-hidden />
          Tóm tắt AI
        </div>
        {article.llm_summary ? (
          <p className="mt-2 text-sm leading-relaxed">{article.llm_summary}</p>
        ) : (
          <p className="mt-2 text-sm text-muted-foreground">
            Sẽ có khi summarizer của pipeline (chặng 4) hoàn tất.
          </p>
        )}
      </section>

      {/* Nội dung + nút đọc bản gốc */}
      <section className="mt-8">
        <p className="text-[15px] leading-relaxed whitespace-pre-line">
          {bodyText}
        </p>

        {article.tags.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-1">
            {article.tags.map((tag) => (
              <span
                key={tag}
                className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}

        <Button
          size="lg"
          className="mt-6"
          nativeButton={false}
          render={
            <a
              href={article.url}
              target="_blank"
              rel="noopener noreferrer"
            />
          }
        >
          Đọc bản gốc
          <span className="font-normal opacity-70">
            · {hostnameOf(article.url)}
          </span>
          <ArrowUpRight aria-hidden />
        </Button>
      </section>

      {/* Cùng chủ đề từ nhiều nguồn — điểm nhấn của dedup/clustering */}
      {related.length > 0 && (
        <section className="mt-10 border-t pt-8">
          <h2 className="flex items-center gap-2 text-lg font-semibold tracking-tight">
            <Network className="size-4" aria-hidden />
            Cùng chủ đề từ {sourceCount} nguồn
          </h2>
          {cluster && (
            <p className="mt-1 text-xs text-muted-foreground">
              Cluster: {cluster.label}
            </p>
          )}
          <div className="mt-4 flex flex-col gap-2">
            {related.map((item) => (
              <RelatedArticleCard key={item.id} article={item} />
            ))}
          </div>
        </section>
      )}
    </main>
  );
}