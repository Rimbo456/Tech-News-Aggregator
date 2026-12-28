"use client";

import { useSyncExternalStore } from "react";
import { useTheme } from "next-themes";
import { Monitor, Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";

// Store rỗng — chỉ dùng để biết "đã hydrate chưa" (tránh hydration mismatch:
// server không biết theme phía client).
const subscribe = () => () => {};
const getTrue = () => true;
const getFalse = () => false;

const ORDER = ["system", "light", "dark"] as const;
type ThemeMode = (typeof ORDER)[number];

const LABELS: Record<ThemeMode, string> = {
  system: "hệ thống",
  light: "sáng",
  dark: "tối",
};

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(subscribe, getTrue, getFalse);

  const current: ThemeMode =
    mounted && ORDER.includes(theme as ThemeMode) ? (theme as ThemeMode) : "system";
  const next = ORDER[(ORDER.indexOf(current) + 1) % ORDER.length] as ThemeMode;

  const Icon = current === "dark" ? Moon : current === "light" ? Sun : Monitor;

  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => setTheme(next)}
      aria-label={`Đổi giao diện: hiện đang theo ${LABELS[current]}, chuyển sang ${LABELS[next]}`}
      title={`Giao diện: ${LABELS[current]} → ${LABELS[next]}`}
    >
      <Icon />
    </Button>
  );
}