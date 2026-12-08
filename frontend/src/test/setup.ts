import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import React from "react";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

export const router = { replace: vi.fn(), push: vi.fn(), refresh: vi.fn() };
export const nav = { path: "/dashboard", params: {} as Record<string, string> };

vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => nav.path,
  useParams: () => nav.params,
}));
vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) =>
    React.createElement("a", { href, ...rest }, children),
}));
