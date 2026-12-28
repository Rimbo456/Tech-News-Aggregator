import { Suspense } from "react";
import { SearchResults } from "@/components/search/SearchResults";
import { SearchSkeleton } from "@/components/search/SearchSkeleton";

export const metadata = {
  title: "Tìm kiếm",
};

/**
 * Trang tìm kiếm — URL-driven (?q=&category=): filter/pagination sau này
 * chuyển hoàn toàn sang server (backend full-text + semantic) mà không
 * phải đổi cấu trúc trang.
 *
 * Pattern PPR (Cache Components): `searchParams` là data access → nằm trong
 * <Suspense>; shell (heading) prerender tĩnh, phần kết quả stream vào.
 */
export default function SearchPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">Tìm kiếm</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Tìm theo tiêu đề, tag hoặc nguồn tin trong kho bài đã tổng hợp.
        </p>
      </div>
      <Suspense fallback={<SearchSkeleton />}>
        <SearchResults searchParams={searchParams} />
      </Suspense>
    </main>
  );
}