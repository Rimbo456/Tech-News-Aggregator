import Link from "next/link";
import { ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center gap-4 px-6 py-24 text-center">
      <p className="text-6xl font-bold tracking-tight text-muted-foreground/40">
        404
      </p>
      <h1 className="text-2xl font-semibold tracking-tight">
        Không tìm thấy trang hoặc bài viết
      </h1>
      <p className="max-w-md text-sm text-muted-foreground">
        Bài viết có thể đã bị gỡ, đường dẫn không đúng, hoặc bài vẫn đang trong
        quá trình xử lý của pipeline.
      </p>
      <Link
        href="/"
        className="mt-2 inline-flex items-center gap-1.5 rounded-full border px-4 py-1.5 text-sm transition-colors hover:border-foreground/30"
      >
        <ArrowLeft className="size-3.5" aria-hidden />
        Về feed tin tức
      </Link>
    </main>
  );
}