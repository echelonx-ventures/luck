import axios from 'axios';

const baseURL = process.env.NEXT_PUBLIC_API_URL || '/api';
const TOKEN_KEY = 'luck_token';

export interface User {
  id: string;
  email: string;
  name: string;
  role: string;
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
  return { token: access_token, user };
}

export function logout(): void {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(TOKEN_KEY);
  }
}
