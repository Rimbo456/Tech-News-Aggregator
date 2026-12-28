import type { Article, ArticleCategory } from "@/types/article";
import { apiRequest, USE_MOCK_API } from "./api-client";
import { MOCK_ARTICLES } from "./mock-data";

/**
 * Service tìm kiếm — gọi `GET /api/v1/search?q=&category=&limit=`.
 * Backend thật sẽ làm full-text (PostgreSQL tsvector) + semantic (ChromaDB);
 * mock dưới đây chỉ là naive keyword scoring để dựng UI.
 */

export interface SearchOptions {
  query: string;
  category?: ArticleCategory;
  limit?: number;
}

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Độ liên quan thủ công: title > tags > summary > source name. */
function relevance(article: Article, q: string): number {
  let score = 0;
  if (article.title.toLowerCase().includes(q)) score += 3;
  if (article.tags.some((t) => t.toLowerCase().includes(q))) score += 2;
  if (article.raw_summary.toLowerCase().includes(q)) score += 1;
  if (article.source_name.toLowerCase().includes(q)) score += 0.5;
  return score;
}

export async function searchArticles(
  options: SearchOptions,
): Promise<Article[]> {
  const { query, category, limit = 20 } = options;

  if (USE_MOCK_API) {
    await delay(250);
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return MOCK_ARTICLES.filter((a) => !a.is_duplicate)
      .filter((a) => !category || a.category === category)
      .map((article) => ({ article, score: relevance(article, q) }))
      .filter((x) => x.score > 0)
      .sort(
        (x, y) =>
          y.score - x.score ||
          (y.article.published_at ?? "").localeCompare(
            x.article.published_at ?? "",
          ),
      )
      .slice(0, limit)
      .map((x) => x.article);
  }

  const params = new URLSearchParams({ q: query, limit: String(limit) });
  if (category) params.set("category", category);
  return apiRequest<Article[]>(`/api/v1/search?${params.toString()}`);
}