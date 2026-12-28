// Types khớp với schema PostgreSQL (data-pipeline/sql/init.sql) và contract
// API tương lai (docs/api-spec.yaml). Dùng snake_case để đồng nhất với backend.

export type ArticleCategory = "android" | "data" | "ai" | "web" | "other";

export type SourceType = "api" | "rss";

export type ProcessingStatus =
  | "raw"
  | "cleaned"
  | "embedded"
  | "processed"
  | "failed";

export interface Article {
  id: number;
  external_id: string | null;
  /** khoá nguồn: "devto" | "hackernews" | "reddit" | "rss" */
  source: string;
  source_name: string;
  source_type: SourceType;
  title: string;
  url: string;
  canonical_url: string | null;
  author: string | null;
  tags: string[];
  raw_summary: string;
  content_clean: string;
  category: ArticleCategory;
  category_confidence: number | null;
  cluster_id: number | null;
  is_duplicate: boolean;
  duplicate_of_id: number | null;
  embedding_id: string | null;
  score: number;
  comments_count: number;
  /** ISO 8601, ví dụ "2026-12-28T08:00:00Z" */
  published_at: string | null;
  ingested_at: string;
  hot_score: number;
  quality_score: number;
  llm_summary: string | null;
  is_featured: boolean;
  processing_status: ProcessingStatus;
}

export interface TopicCluster {
  id: number;
  label: string;
  summary: string;
  primary_category: ArticleCategory;
  article_count: number;
  source_count: number;
  hot_score: number;
  first_published_at: string | null;
  last_published_at: string | null;
}

export const CATEGORY_LABELS: Record<ArticleCategory, string> = {
  android: "Android",
  data: "Data",
  ai: "AI",
  web: "Web",
  other: "Khác",
};