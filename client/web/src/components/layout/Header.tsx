import Link from "next/link";
import { Newspaper, Search } from "lucide-react";
import { ThemeToggle } from "./ThemeToggle";

export function Header() {
  return (
    <header className="sticky top-0 z-10 border-b bg-background/80 backdrop-blur">
      <div className="mx-auto flex h-14 w-full max-w-5xl items-center gap-4 px-6 sm:gap-8">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <Newspaper className="size-4 shrink-0" aria-hidden />
          Tech News Aggregator
        </Link>
        <div className="ml-auto flex items-center gap-1">
          <Link
            href="/search"
            className="inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
          >
            <Search className="size-4" aria-hidden />
            <span className="hidden sm:inline">Tìm kiếm</span>
          </Link>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}