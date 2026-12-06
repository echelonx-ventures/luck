import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { vi, beforeEach, describe, it, expect } from "vitest";
import { AuthProvider, useAuth } from "./auth-provider";

// Mock all modules using vi.hoisted to avoid initialization order issues
const { mockLogin, mockLogout, mockGetToken } = vi.hoisted(() => ({
  mockLogin: vi.fn(),
  mockLogout: vi.fn(),
  mockGetToken: vi.fn(),
}));

const { mockRouterPush } = vi.hoisted(() => ({
  mockRouterPush: vi.fn(),
}));

const { mockApiGet, mockInterceptorRequest, mockInterceptorResponse, mockEjectRequest, mockEjectResponse } = vi.hoisted(() => ({
  mockApiGet: vi.fn(),
  mockInterceptorRequest: vi.fn(),
  mockInterceptorResponse: vi.fn(),
  mockEjectRequest: vi.fn(),
  mockEjectResponse: vi.fn(),
}));

vi.mock("@/lib/auth", () => ({
  login: mockLogin,
  logout: mockLogout,
  getToken: mockGetToken,
  User: {} as any,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockRouterPush,
  }),
}));

vi.mock("@/lib/api", () => ({
  default: {
    interceptors: {
      request: {
        use: mockInterceptorRequest,
        eject: mockEjectRequest,
      },
      response: {
        use: mockInterceptorResponse,
        eject: mockEjectResponse,
      },
    },
    get: mockApiGet,
  },
}));

// Test component that uses useAuth
function TestComponent() {
  const { user, loading, login, logout, isAuthenticated } = useAuth();
  return (
    <div>
      <span data-testid="user">{user ? user.name : "null"}</span>
      <span data-testid="loading">{loading ? "true" : "false"}</span>
      <span data-testid="authenticated">{isAuthenticated ? "true" : "false"}</span>
      <button data-testid="login-btn" onClick={() => login("test@example.com", "password")}>
        Login
      </button>
      <button data-testid="logout-btn" onClick={logout}>
        Logout
      </button>
    </div>
  );
}

const renderWithProvider = (children: React.ReactNode) => {
  return render(<AuthProvider>{children}</AuthProvider>);
};

describe("AuthProvider", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetToken.mockReturnValue(null);
    mockApiGet.mockReset();
    mockInterceptorRequest.mockReturnValue(1);
    mockInterceptorResponse.mockReturnValue(1);
  });

  it("provides initial state with no user", async () => {
    renderWithProvider(<TestComponent />);
    expect(screen.getByTestId("user")).toHaveTextContent("null");
    expect(screen.getByTestId("loading")).toHaveTextContent("false");
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
  });

  it("loads user from token on mount", async () => {
    mockGetToken.mockReturnValue("fake-token");
    const mockUser = { id: "1", name: "Test User", email: "test@example.com" };
    mockApiGet.mockResolvedValue({ data: mockUser });

    renderWithProvider(<TestComponent />);

    // Initially loading
    expect(screen.getByTestId("loading")).toHaveTextContent("true");

    // Wait for user to load
    await waitFor(() => {
      expect(screen.getByTestId("user")).toHaveTextContent("Test User");
      expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });
  });

  it("clears user on failed token validation", async () => {
    mockGetToken.mockReturnValue("fake-token");
    mockApiGet.mockRejectedValue(new Error("Unauthorized"));

    renderWithProvider(<TestComponent />);

    await waitFor(() => {
      expect(screen.getByTestId("user")).toHaveTextContent("null");
      expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
      expect(screen.getByTestId("loading")).toHaveTextContent("false");
    });

    expect(mockLogout).toHaveBeenCalled();
  });

  it("calls login API and updates state", async () => {
    const mockUser = { id: "1", name: "Test User", email: "test@example.com" };
    mockLogin.mockResolvedValue({ user: mockUser });

    renderWithProvider(<TestComponent />);

    fireEvent.click(screen.getByTestId("login-btn"));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("test@example.com", "password");
    });
  });

  it("calls logout API and clears user", async () => {
    const mockUser = { id: "1", name: "Test User", email: "test@example.com" };
    mockGetToken.mockReturnValue("fake-token");
    mockApiGet.mockResolvedValue({ data: mockUser });

    renderWithProvider(<TestComponent />);

    await waitFor(() => {
      expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
    });

    fireEvent.click(screen.getByTestId("logout-btn"));

    await waitFor(() => {
      expect(mockLogout).toHaveBeenCalled();
      expect(screen.getByTestId("user")).toHaveTextContent("null");
      expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
    });
  });

  it("sets up axios interceptors on mount", async () => {
    mockGetToken.mockReturnValue("fake-token");
    mockApiGet.mockResolvedValue({ data: { id: "1", name: "Test" } });

    renderWithProvider(<TestComponent />);

    await waitFor(() => {
      expect(mockInterceptorRequest).toHaveBeenCalled();
      expect(mockInterceptorResponse).toHaveBeenCalled();
    });
  });

  it("cleans up interceptors on unmount", async () => {
    mockGetToken.mockReturnValue("fake-token");
    mockApiGet.mockResolvedValue({ data: { id: "1", name: "Test" } });

    const { unmount } = renderWithProvider(<TestComponent />);

    await waitFor(() => {
      expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
    });

    unmount();

    expect(mockEjectRequest).toHaveBeenCalledWith(1);
    expect(mockEjectResponse).toHaveBeenCalledWith(1);
  });

  it("redirects to login on 401 response", async () => {
    mockGetToken.mockReturnValue("fake-token");
    mockApiGet.mockResolvedValue({ data: { id: "1", name: "Test" } });

    renderWithProvider(<TestComponent />);

    await waitFor(() => {
      expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
    });

    // Get the response interceptor handler (the second argument is the error handler)
    const responseInterceptorHandler = mockInterceptorResponse.mock.calls[0][1];
    const error = { response: { status: 401 } };

    // The handler should catch the error and redirect
    await act(async () => {
      try {
        await responseInterceptorHandler(error);
      } catch (e) {
        // Expected to throw after redirect
      }
    });

    expect(mockRouterPush).toHaveBeenCalledWith("/auth/login");
    expect(mockLogout).toHaveBeenCalled();
  });
});