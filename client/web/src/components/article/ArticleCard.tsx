import Link from "next/link";
import { ArrowUpRight, MessageSquare, Star } from "lucide-react";
import {
  Card,
  CardAction,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { RelativeTime } from "@/components/RelativeTime";
import { formatNumber } from "@/lib/format";
import { CATEGORY_LABELS, type Article } from "@/types/article";

export function ArticleCard({ article }: { article: Article }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <Link
            href={`/article/${article.id}`}
            className="transition-colors hover:underline"
          >
            {article.title}
          </Link>
        </CardTitle>
        <CardAction>
          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-muted-foreground transition-colors hover:text-foreground"
            aria-label="Mở bản gốc ở tab mới"
          >
            <ArrowUpRight className="size-4" aria-hidden />
          </a>
        </CardAction>
      </CardHeader>

      <CardContent className="flex flex-col gap-2">
        {article.raw_summary && (
          <p className="line-clamp-2 text-sm text-muted-foreground">
            {article.raw_summary}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <Badge variant="secondary">
            {CATEGORY_LABELS[article.category] ?? article.category}
          </Badge>
          <span>{article.source_name}</span>
          <RelativeTime iso={article.published_at} />
          {article.score > 0 && (
            <span className="inline-flex items-center gap-1">
              <Star className="size-3" aria-hidden />
              {formatNumber(article.score)}
            </span>
          )}
          {article.comments_count > 0 && (
            <span className="inline-flex items-center gap-1">
              <MessageSquare className="size-3" aria-hidden />
              {formatNumber(article.comments_count)}
            </span>
          )}
        </div>

        {article.tags.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {article.tags.slice(0, 4).map((tag) => (
              <span
                key={tag}
                className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}