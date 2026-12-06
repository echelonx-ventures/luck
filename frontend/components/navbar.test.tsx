import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { vi, beforeEach, describe, it, expect } from "vitest";
import { ThemeProvider } from "next-themes";
import Navbar from "./navbar";

// Mock next/navigation
vi.mock("next/navigation", () => ({
  usePathname: vi.fn(() => "/"),
}));

// Mock lucide-react icons
vi.mock("lucide-react", () => ({
  Menu: () => <svg data-testid="menu-icon" />,
  X: () => <svg data-testid="x-icon" />,
  Sun: () => <svg data-testid="sun-icon" />,
  Moon: () => <svg data-testid="moon-icon" />,
  ChevronRight: () => <svg data-testid="chevron-icon" />,
  LogOut: () => <svg data-testid="logout-icon" />,
  User: () => <svg data-testid="user-icon" />,
}));

// Mock auth provider
const { mockUseAuth } = vi.hoisted(() => ({
  mockUseAuth: vi.fn(() => ({
    user: null,
    isAuthenticated: false,
    logout: vi.fn(),
  })),
}));

vi.mock("@/components/auth-provider", () => ({
  useAuth: mockUseAuth,
}));

const renderNavbar = (overrides = {}) => {
  const { user = null, isAuthenticated = false } = overrides;
  mockUseAuth.mockReturnValue({
    user,
    isAuthenticated,
    logout: vi.fn(),
  });

  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem>
      <Navbar />
    </ThemeProvider>
  );
};

describe("Navbar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders logo and brand name", () => {
    renderNavbar();
    expect(screen.getByText("Luck")).toBeInTheDocument();
    expect(screen.getByText("🪐")).toBeInTheDocument();
  });

  it("renders all navigation items", () => {
    renderNavbar();
    const navItems = [
      "Home",
      "Charts",
      "Dashboard",
      "Chat",
      "Matching",
      "Predictions",
      "Marketplace",
      "Billing",
      "Settings",
    ];
    navItems.forEach((item) => {
      expect(screen.getByText(item)).toBeInTheDocument();
    });
  });

  it("shows Login and Get Started when not authenticated", () => {
    renderNavbar({ isAuthenticated: false });
    expect(screen.getByText("Login")).toBeInTheDocument();
    expect(screen.getByText("Get Started")).toBeInTheDocument();
  });

  it("shows user menu when authenticated", () => {
    renderNavbar({
      isAuthenticated: true,
      user: { name: "Test User", email: "test@example.com" },
    });
    expect(screen.getByText("Test User")).toBeInTheDocument();
    expect(screen.getByTestId("user-icon")).toBeInTheDocument();
  });

  it("toggles theme button when mounted", () => {
    renderNavbar();
    expect(screen.getByTestId("moon-icon")).toBeInTheDocument();
  });

  it("opens mobile menu when hamburger clicked", () => {
    renderNavbar();
    fireEvent.click(screen.getByTestId("menu-icon"));
    expect(screen.getByTestId("x-icon")).toBeInTheDocument();
    // Mobile menu should have Home link (desktop also has it)
    const homeLinks = screen.getAllByText("Home");
    expect(homeLinks.length).toBe(2); // Desktop + mobile
  });

  it("closes mobile menu when X clicked", () => {
    renderNavbar();
    fireEvent.click(screen.getByTestId("menu-icon"));
    fireEvent.click(screen.getByTestId("x-icon"));
    expect(screen.getByTestId("menu-icon")).toBeInTheDocument();
  });

  it("shows logout button in user menu when authenticated", () => {
    renderNavbar({
      isAuthenticated: true,
      user: { name: "Test User", email: "test@example.com" },
    });
    fireEvent.click(screen.getByTestId("user-icon"));
    expect(screen.getByText("Logout")).toBeInTheDocument();
  });
});

// Note: Pathname-specific tests require separate test file or vi.mock at top level