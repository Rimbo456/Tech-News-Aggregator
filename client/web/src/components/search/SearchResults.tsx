import Link from "next/link";
import { SearchX } from "lucide-react";
import { ArticleCard } from "@/components/article/ArticleCard";
import { SearchForm } from "./SearchForm";
import { searchArticles } from "@/services/search.service";
import { cn } from "@/lib/utils";
import {
  CATEGORY_LABELS,
  type ArticleCategory,
} from "@/types/article";

type SearchParams = Promise<{
  [key: string]: string | string[] | undefined;
}>;

const FILTERABLE: ArticleCategory[] = ["android", "data", "ai", "web"];

const SUGGESTIONS = [
  "GPT-6",
  "PostgreSQL",
  "Jetpack Compose",
  "React Server Components",
];

function firstValue(v: string | string[] | undefined): string {
  if (Array.isArray(v)) return v[0] ?? "";
  return v ?? "";
}

function isCategory(v: string): v is ArticleCategory {
  return (
    v === "android" || v === "data" || v === "ai" || v === "web" || v === "other"
  );
}

function hrefFor(query: string, category?: ArticleCategory): string {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (category) params.set("category", category);
  const qs = params.toString();
  return `/search${qs ? `?${qs}` : ""}`;
}

function pillClass(active: boolean): string {
  return cn(
    "rounded-full border px-3 py-1 text-sm transition-colors",
    active
      ? "border-foreground bg-foreground text-background"
      : "border-border text-muted-foreground hover:border-foreground/30 hover:text-foreground",
  );
}

/**
 * Toàn bộ phần động của trang search đọc từ URL (?q=&category=) — server-side
 * hoàn toàn, không cần client state. Chạy trong <Suspense> của page.tsx
 * (searchParams là data access → bắt buộc theo pattern PPR).
 */
export async function SearchResults({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const sp = await searchParams;
  const rawQuery = firstValue(sp.q);
  const query = rawQuery.trim();
  const categoryParam = firstValue(sp.category);
  const category = isCategory(categoryParam) ? categoryParam : undefined;

  const results = query
    ? await searchArticles({ query, category, limit: 20 })
    : [];

  return (
    <div className="flex flex-col gap-6">
      <SearchForm defaultQuery={rawQuery} category={category} />

      <div className="flex flex-wrap gap-2" aria-label="Lọc theo chủ đề">
        <Link href={hrefFor(query)} className={pillClass(!category)}>
          Tất cả
        </Link>
        {FILTERABLE.map((c) => (
          <Link
            key={c}
            href={hrefFor(query, c)}
            className={pillClass(category === c)}
          >
            {CATEGORY_LABELS[c]}
          </Link>
        ))}
      </div>

      {!query ? (
        /* Trạng thái ban đầu — chưa có từ khóa */
        <section className="rounded-xl border border-dashed p-8 text-center">
          <p className="text-sm text-muted-foreground">
            Nhập từ khóa để tìm trong kho bài viết đã tổng hợp — tìm theo tiêu
            đề, tag hoặc tên nguồn.
          </p>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {SUGGESTIONS.map((s) => (
              <Link
                key={s}
                href={hrefFor(s)}
                className="rounded-full border px-3 py-1 text-sm text-muted-foreground transition-colors hover:border-foreground/30 hover:text-foreground"
              >
                {s}
              </Link>
            ))}
          </div>
        </section>
      ) : results.length === 0 ? (
        /* Trạng thái không có kết quả */
        <section className="py-16 text-center">
          <SearchX
            className="mx-auto size-8 text-muted-foreground/50"
            aria-hidden
          />
          <p className="mt-3 text-sm">
            Không có kết quả cho{" "}
            <span className="font-medium">“{query}”</span>
            {category && <> trong {CATEGORY_LABELS[category]}</>}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Thử từ khóa khác, hoặc{" "}
            <Link href={hrefFor(query)} className="underline">
              bỏ bộ lọc chủ đề
            </Link>
            .
          </p>
        </section>
      ) : (
        /* Danh sách kết quả — tái sử dụng ArticleCard của feed */
        <section>
          <p className="mb-4 text-sm text-muted-foreground">
            {results.length} kết quả cho{" "}
            <span className="font-medium text-foreground">“{query}”</span>
            {category && <> · {CATEGORY_LABELS[category]}</>}
          </p>
          <div className="flex flex-col gap-3">
            {results.map((article) => (
              <ArticleCard key={article.id} article={article} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}