import type { Article, ArticleCategory } from "@/types/article";
import { apiRequest, USE_MOCK_API } from "./api-client";
import { MOCK_ARTICLES } from "./mock-data";

export interface FeedOptions {
  category?: ArticleCategory;
  limit?: number;
}

/**
 * Danh sách bài viết cho trang chủ — gọi `GET /api/v1/feed`.
 * Khi chưa có backend sẽ trả mock data (USE_MOCK_API trong api-client.ts).
 */
export async function getFeed(options: FeedOptions = {}): Promise<Article[]> {
  if (USE_MOCK_API) {
    // Giả lập độ trễ mạng để test skeleton/loading state.
    await new Promise((resolve) => setTimeout(resolve, 150));
    const { category, limit = 50 } = options;
    return MOCK_ARTICLES.filter((a) => !a.is_duplicate)
      .filter((a) => !category || a.category === category)
      .sort((a, b) => (b.published_at ?? "").localeCompare(a.published_at ?? ""))
      .slice(0, limit);
  }

  const params = new URLSearchParams();
  if (options.category) params.set("category", options.category);
  if (options.limit) params.set("limit", String(options.limit));
  const query = params.toString();
  return apiRequest<Article[]>(`/api/v1/feed${query ? `?${query}` : ""}`);
}