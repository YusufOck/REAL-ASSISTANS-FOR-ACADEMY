import axios, { type AxiosRequestConfig, type InternalAxiosRequestConfig } from 'axios';

export function resolveApiBaseURL(configured?: string): string {
  const origin = configured?.trim().replace(/\/+$/, '');
  if (!origin) return '/backend/api';
  return origin.endsWith('/api') ? origin : `${origin}/api`;
}
const baseURL = resolveApiBaseURL(import.meta.env?.VITE_API_URL);
export const api = axios.create({ baseURL, headers: { 'Content-Type': 'application/json' } });
function isPublicRequest(config: AxiosRequestConfig): boolean {
  const path = new URL(config.url || '', window.location.origin).pathname.replace(/^\/(?:backend\/)?api(?=\/)/, '').replace(/\/$/, '');
  if (['/token', '/token/refresh', '/register', '/researchers/onboard'].includes(path)) return true;
  return (config.method || 'get').toLowerCase() === 'get' && /^\/departments(?:\/\d+)?$/.test(path);
}
api.interceptors.request.use((config) => {
  if (isPublicRequest(config)) {
    config.headers.delete('Authorization');
    return config;
  }
  const token = localStorage.getItem('accessToken');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
let refreshPromise: Promise<string> | null = null;
api.interceptors.response.use((response) => response, async (error: unknown) => {
  if (!axios.isAxiosError(error)) return Promise.reject(error);
  const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
  if (error.response?.status !== 401 || !original || original._retry || isPublicRequest(original)) return Promise.reject(error);
  original._retry = true;
  const refresh = localStorage.getItem('refreshToken');
  if (refresh) {
    try {
      refreshPromise ??= axios.post<{ access: string }>(`${baseURL}/token/refresh/`, { refresh })
        .then(({ data }) => { localStorage.setItem('accessToken', data.access); return data.access; })
        .finally(() => { refreshPromise = null; });
      original.headers.Authorization = `Bearer ${await refreshPromise}`;
      return api.request(original);
    } catch { /* Expired refresh token: require a new login. */ }
  }
  localStorage.removeItem('accessToken');
  localStorage.removeItem('refreshToken');
  if (window.location.pathname !== '/login') window.location.href = '/login';
  return Promise.reject(error);
});
export interface Page<T> { results: T[]; count: number; next: string | null; previous: string | null }
export async function getAll<T>(path: string, config: AxiosRequestConfig = {}): Promise<T[]> {
  const rows: T[] = [];
  let query = '';
  do {
    const { data } = await api.get<Page<T> | T[]>(path + query, config);
    if (Array.isArray(data)) return data;
    if (!data || !Array.isArray(data.results)) throw new Error('The server returned an invalid list.');
    rows.push(...data.results);
    query = data.next ? new URL(data.next, window.location.origin).search : '';
  } while (query);
  return rows;
}
export function errorDetail(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) return fallback;
  const data = error.response?.data;
  if (typeof data?.detail === 'string') return data.detail;
  if (data && typeof data === 'object') return Object.entries(data).map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : String(messages)}`).join('; ');
  return fallback;
}
