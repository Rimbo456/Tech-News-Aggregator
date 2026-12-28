"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { ArticleCard } from "./ArticleCard";
import { CATEGORY_LABELS, type Article, type ArticleCategory } from "@/types/article";

type CategoryFilter = ArticleCategory | "all";

const FILTERS: { value: CategoryFilter; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "android", label: CATEGORY_LABELS.android },
  { value: "data", label: CATEGORY_LABELS.data },
  { value: "ai", label: CATEGORY_LABELS.ai },
  { value: "web", label: CATEGORY_LABELS.web },
];

/**
 * Danh sách feed + lọc theo chủ đề (client-side với mock data).
 *
 * Khi nối backend thật + phân trang server-side: chuyển filter sang
 * searchParams (`?category=android`) và gọi lại getFeed({category}) —
 * nhớ bọc phần fetch trong <Suspense> vì lý do Cache Components (xem page.tsx).
 */
export function FeedView({ articles }: { articles: Article[] }) {
  const [active, setActive] = useState<CategoryFilter>("all");

  const filtered =
    active === "all"
      ? articles
      : articles.filter((a) => a.category === active);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Lọc theo chủ đề">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            role="tab"
            aria-selected={active === f.value}
            onClick={() => setActive(f.value)}
            className={cn(
              "rounded-full border px-3 py-1 text-sm transition-colors",
              active === f.value
                ? "border-foreground bg-foreground text-background"
                : "border-border text-muted-foreground hover:border-foreground/30 hover:text-foreground",
            )}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <p className="py-12 text-center text-sm text-muted-foreground">
          Chưa có bài viết nào ở chủ đề này.
        </p>
      ) : (
        <div className="flex flex-col gap-3">
          {filtered.map((article) => (
            <ArticleCard key={article.id} article={article} />
          ))}
        </div>
      )}
    </div>
  );
}