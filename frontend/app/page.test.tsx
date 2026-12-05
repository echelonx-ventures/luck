import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import Page from "../app/page";
import { AuthProvider } from "@/components/auth-provider";

// Mock next/navigation
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));

describe("Home page", () => {
  it("renders without crashing", () => {
    render(
      <AuthProvider>
        <Page />
      </AuthProvider>
    );
    expect(screen.getByRole("heading", { level: 1 })).toBeTruthy();
  });
});
