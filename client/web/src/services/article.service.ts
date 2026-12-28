import type { Article, TopicCluster } from "@/types/article";
import { apiRequest, USE_MOCK_API } from "./api-client";
import { MOCK_ARTICLES, MOCK_CLUSTERS } from "./mock-data";

/**
 * Service cho trang chi tiết bài viết — gọi các endpoint:
 *   GET /api/v1/articles/{id}
 *   GET /api/v1/clusters/{id}
 *   GET /api/v1/clusters/{id}/articles
 *
 * Lưu ý khi nối backend thật: API trả 404 cho id không tồn tại sẽ làm
 * `apiRequest` ném `ApiError` — xử lý bắt 404 → `notFound()` trong component.
 */

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export async function getArticle(id: number): Promise<Article | null> {
  if (USE_MOCK_API) {
    await delay(120);
    return MOCK_ARTICLES.find((a) => a.id === id && !a.is_duplicate) ?? null;
  }
  return apiRequest<Article>(`/api/v1/articles/${id}`);
}

export async function getCluster(id: number): Promise<TopicCluster | null> {
  if (USE_MOCK_API) {
    await delay(80);
    return MOCK_CLUSTERS.find((c) => c.id === id) ?? null;
  }
  return apiRequest<TopicCluster>(`/api/v1/clusters/${id}`);
}

/** Các bài khác trong cùng cluster (đã loại bài hiện tại và bài duplicate). */
export async function getClusterArticles(
  clusterId: number,
  excludeId?: number,
): Promise<Article[]> {
  if (USE_MOCK_API) {
    await delay(120);
    return MOCK_ARTICLES.filter(
      (a) =>
        a.cluster_id === clusterId &&
        a.id !== excludeId &&
        !a.is_duplicate,
    ).sort((a, b) => (b.published_at ?? "").localeCompare(a.published_at ?? ""));
  }
  return apiRequest<Article[]>(`/api/v1/clusters/${clusterId}/articles`);
}