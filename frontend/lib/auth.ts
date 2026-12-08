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
 * Set the auth token cookie so middleware can read it.
 * Uses a short maxAge (7 days) to limit exposure; the JWT itself
 * expires sooner (15 min access, 7 day refresh).
 */
function setTokenCookie(token: string): void {
  if (typeof document === 'undefined') return;
  const maxAge = 7 * 24 * 60 * 60; // 7 days
  document.cookie = `${TOKEN_KEY}=${token}; path=/; max-age=${maxAge}; SameSite=Lax`;
}

function removeTokenCookie(): void {
  if (typeof document === 'undefined') return;
  document.cookie = `${TOKEN_KEY}=; path=/; max-age=0`;
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

export function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  return { Authorization: `Bearer ${token}` };
}

export async function login(
  email: string,
  password: string
): Promise<{ token: string; user: User }> {
  const response = await axios.post(`${baseURL}/auth/login`, {
    email,
    password,
  });
  const { access_token, user } = response.data;
  localStorage.setItem(TOKEN_KEY, access_token);
  setTokenCookie(access_token);
  return { token: access_token, user };
}

export async function register(
  name: string,
  email: string,
  password: string
): Promise<{ token: string; user: User }> {
  const response = await axios.post(`${baseURL}/auth/register`, {
    name,
    email,
    password,
  });
  const { access_token, user } = response.data;
  localStorage.setItem(TOKEN_KEY, access_token);
  setTokenCookie(access_token);
  return { token: access_token, user };
}

export function logout(): void {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(TOKEN_KEY);
    removeTokenCookie();
  }
}
