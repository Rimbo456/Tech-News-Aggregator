"use client";

import { ThemeProvider as NextThemesProvider } from "next-themes";
import type { ComponentProps } from "react";

/**
 * Wrapper của next-themes — đặt ở root layout với attribute="class"
 * (khớp với @custom-variant dark (&:is(.dark *)); trong globals.css
 * của shadcn preset base-nova).
 */
export function ThemeProvider({
  children,
  ...props
}: ComponentProps<typeof NextThemesProvider>) {
  return <NextThemesProvider {...props}>{children}</NextThemesProvider>;
}