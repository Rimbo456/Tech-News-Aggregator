import { Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { ArticleCategory } from "@/types/article";

/**
 * Ô tìm kiếm — form GET submit thẳng lên /search?q=... (không cần JS client).
 * `category` giữ nguyên qua hidden input khi người dùng submit từ khóa mới.
 */
export function SearchForm({
  defaultQuery,
  category,
}: {
  defaultQuery: string;
  category?: ArticleCategory;
}) {
  return (
    <form action="/search" method="get" className="flex items-center gap-2">
      {category && <input type="hidden" name="category" value={category} />}
      <div className="relative flex-1">
        <Search
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden
        />
        <Input
          type="search"
          name="q"
          defaultValue={defaultQuery}
          autoFocus
          placeholder="Tìm bài viết, tag, nguồn tin…"
          aria-label="Từ khóa tìm kiếm"
          className="h-10 rounded-xl pl-9"
        />
      </div>
      <Button type="submit" size="lg" className="h-10 rounded-xl px-4">
        Tìm
      </Button>
    </form>
  );
}