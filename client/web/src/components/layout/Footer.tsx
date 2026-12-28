import Link from "next/link";
import { Newspaper } from "lucide-react";

const SOURCES = [
  { label: "Dev.to", href: "https://dev.to" },
  { label: "Hacker News", href: "https://news.ycombinator.com" },
  { label: "Reddit", href: "https://reddit.com" },
];

export function Footer() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 px-6 py-8 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <Newspaper className="size-4 shrink-0" aria-hidden />
          <span>Tech News Aggregator — tin công nghệ đã lọc trùng &amp; gom cụm.</span>
        </div>

        <nav className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
          <Link
            href="/"
            className="transition-colors hover:text-foreground"
          >
            Feed
          </Link>
          <Link
            href="/search"
            className="transition-colors hover:text-foreground"
          >
            Tìm kiếm
          </Link>
          {SOURCES.map((s) => (
            <a
              key={s.label}
              href={s.href}
              target="_blank"
              rel="noopener noreferrer"
              className="transition-colors hover:text-foreground"
            >
              {s.label}
            </a>
          ))}
        </nav>

        <p className="text-xs text-muted-foreground/70">© 2026</p>
      </div>
    </footer>
  );
}