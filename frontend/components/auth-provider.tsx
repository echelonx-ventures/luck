'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { login as apiLogin, logout as apiLogout, getToken, User } from '@/lib/auth';
import api from '@/lib/api';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string, remember?: boolean) => Promise<void>;
  logout: () => Promise<void>;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function useAuth(): AuthContextType {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  // Set up axios interceptor to always attach the current token,
  // and to clear the session + redirect to login on 401 (expired/invalid token).
  useEffect(() => {
    const interceptor = api.interceptors.request.use((config) => {
      const token = getToken();
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });
    const responseInterceptor = api.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error?.response?.status === 401 && typeof window !== 'undefined') {
          apiLogout();
          setUser(null);
          router.push('/auth/login');
        }
        return Promise.reject(error);
      }
    );
    return () => {
      api.interceptors.request.eject(interceptor);
      api.interceptors.response.eject(responseInterceptor);
    };
  }, [router]);

  // Check if user is already logged in on mount
  useEffect(() => {
    const token = getToken();
    if (token) {
      // Try to fetch user profile; on failure clear stale token
      api
        .get(`/auth/me`)
        .then((res) => {
          setUser(res.data);
        })
        .catch(() => {
          apiLogout();
          setUser(null);
        })
        .finally(() => {
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  const login = useCallback(
    async (email: string, password: string, remember?: boolean) => {
      try {
        const { user: userData } = await apiLogin(email, password);
        setUser(userData);
        router.push('/dashboard');
      } catch (err: any) {
        throw err.response?.data?.message || err.message || 'Login failed';
      }
    },
    [router]
  );

  const logout = useCallback(async () => {
    apiLogout();
    setUser(null);
    router.push('/auth/login');
  }, [router]);

  return (
    <AuthContext.Provider
      value={{ user, loading, login, logout, isAuthenticated: !!user }}
    >
      {children}
    </AuthContext.Provider>
  );
}
