import axios from 'axios';

const baseURL = process.env.NEXT_PUBLIC_API_URL || '/api';
const TOKEN_KEY = 'luck_token';

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
}

/**
 * Read the auth token from the httpOnly cookie.
 * The backend sets this cookie on login/register/refresh (DEP19).
 * Used for the Bearer header fallback in API requests.
 */
export function getToken(): string | null {
  if (typeof document === 'undefined') return null;
  const match = document.cookie.match(new RegExp(`(^| )${TOKEN_KEY}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

export function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Call the backend logout endpoint to clear the httpOnly cookie,
 * then clear any local state.
 */
export async function logout(): Promise<void> {
  try {
    await axios.post(`${baseURL}/auth/logout`, null, { withCredentials: true });
  } catch {
    // Ignore errors — the cookie will expire naturally
  }
}

export async function login(
  email: string,
  password: string
): Promise<{ token: string; user: User }> {
  const response = await axios.post(
    `${baseURL}/auth/login`,
    { email, password },
    { withCredentials: true }
  );
  const { access_token, user } = response.data;
  return { token: access_token, user };
}

export async function register(
  name: string,
  email: string,
  password: string
): Promise<{ token: string; user: User }> {
  const response = await axios.post(
    `${baseURL}/auth/register`,
    { name, email, password },
    { withCredentials: true }
  );
  const { access_token, user } = response.data;
  return { token: access_token, user };
}