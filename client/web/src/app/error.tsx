"use client";

import { useEffect } from "react";
import Link from "next/link";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

/**
 * Error boundary toàn cục (app/error.tsx bắt lỗi mọi trang con).
 * Bắt buộc là Client Component — Next.js yêu cầu.
 * Nút "Thử lại" gọi reset() để re-render lại segment bị lỗi.
 */
export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // TODO: gửi lên dịch vụ monitoring (Sentry...) khi có
    console.error("[UnhandledError]", error);
  }, [error]);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center gap-4 px-6 py-24 text-center">
      <AlertTriangle className="size-10 text-destructive/70" aria-hidden />
      <h1 className="text-2xl font-semibold tracking-tight">Đã xảy ra lỗi</h1>
      <p className="max-w-md text-sm text-muted-foreground">
        Không thể tải nội dung của trang này.{" "}
        {error.digest && <span className="text-xs">Mã lỗi: {error.digest}</span>}
      </p>
      <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
        <Button onClick={reset}>
          <RotateCcw aria-hidden />
          Thử lại
        </Button>
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-lg border px-4 py-2 text-sm transition-colors hover:border-foreground/30"
        >
          Về trang chủ
        </Link>
      </div>
    </main>
  );
}