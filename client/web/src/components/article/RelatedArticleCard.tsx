import Link from "next/link";
import { ArrowUpRight, Star } from "lucide-react";
import { RelativeTime } from "@/components/RelativeTime";
import { formatNumber } from "@/lib/format";
import type { Article } from "@/types/article";

/** Card gọn cho mục "Cùng chủ đề" ở trang chi tiết — chỉ tiêu đề + meta. */
export function RelatedArticleCard({ article }: { article: Article }) {
  return (
    <Link
      href={`/article/${article.id}`}
      className="group flex items-center justify-between gap-3 rounded-lg border p-3 transition-colors hover:border-foreground/25 hover:bg-muted/40"
    >
      <div className="min-w-0">
        <div className="truncate text-sm font-medium transition-colors group-hover:underline">
          {article.title}
        </div>
        <div className="mt-1 flex items-center gap-2 text-xs text-muted-foreground">
          <span>{article.source_name}</span>
          <RelativeTime iso={article.published_at} />
          {article.score > 0 && (
            <span className="inline-flex items-center gap-1">
              <Star className="size-3" aria-hidden />
              {formatNumber(article.score)}
            </span>
          )}
        </div>
      </div>
      <ArrowUpRight className="size-4 shrink-0 text-muted-foreground" aria-hidden />
    </Link>
  );
}