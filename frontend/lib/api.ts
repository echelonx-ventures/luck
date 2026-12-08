import axios from 'axios';
import { getToken } from './auth';

const baseURL = process.env.NEXT_PUBLIC_API_URL || '/api';

export const api = axios.create({
  baseURL,
  withCredentials: true, // Send/receive the httpOnly auth cookie (DEP19)
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach Bearer token from the httpOnly cookie for API requests.
api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;
