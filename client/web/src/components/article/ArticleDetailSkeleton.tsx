import { Skeleton } from "@/components/ui/skeleton";

export function ArticleDetailSkeleton() {
  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-6 py-10" aria-hidden>
      <Skeleton className="h-4 w-28" />
      <Skeleton className="mt-8 h-5 w-44" />
      <Skeleton className="mt-4 h-9 w-full" />
      <Skeleton className="mt-2 h-9 w-2/3" />
      <Skeleton className="mt-4 h-4 w-64" />

      <div className="mt-8 space-y-2 rounded-xl border border-dashed p-4">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </div>

      <div className="mt-8 space-y-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-1/2" />
      </div>
    </main>
  );
}