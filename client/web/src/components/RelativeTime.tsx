"use client";

import { useSyncExternalStore } from "react";
import { timeAgo } from "@/lib/format";

// "Store" ở đây chỉ là câu hỏi: đang chạy trên client hay không.
// Không có subscription thật nên unsubscribe là no-op.
const subscribe = () => () => {};
const getClientSnapshot = () => true;
const getServerSnapshot = () => false;

/**
 * Hiển thị "x giờ trước".
 *
 * Trang chủ là static shell (prerender lúc build) — nếu tính timeAgo trên
 * server thì chuỗi bị "chết" theo thời điểm build và lệch khi hydrate.
 * useSyncExternalStore trả `false` lúc SSR/hydration, `true` ngay sau đó trên
 * client → tránh được pattern setState-trong-effect (bị eslint.react-hooks
 * rule `set-state-in-effect` của React Compiler era flag là lỗi).
 */
export function RelativeTime({ iso }: { iso: string | null }) {
  const mounted = useSyncExternalStore(
    subscribe,
    getClientSnapshot,
    getServerSnapshot,
  );

  if (!iso) return null;
  return <span>{mounted ? timeAgo(iso) : "\u00A0"}</span>;
}