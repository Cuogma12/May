import { isTrack, type Track } from './types';

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    credentials: 'same-origin',
    ...init,
    headers: { ...init?.headers, ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event('may:unauthorized'));
    throw new ApiError(data?.error?.message || 'Chưa kết nối được máy chủ. Thử lại sau nhé.', response.status);
  }
  return data as T;
}

export const api = {
  session: () => request<{ authenticated: boolean; protected: boolean }>('/session'),
  login: (password: string) => request('/session', { method: 'POST', body: JSON.stringify({ password }) }),
  async search(query: string, signal: AbortSignal): Promise<Track[]> {
    const data = await request<unknown>(`/search?q=${encodeURIComponent(query)}`, { signal });
    if (!Array.isArray(data) || !data.every(isTrack)) throw new Error('Dữ liệu bài hát chưa hợp lệ. Thử tìm lại nhé.');
    return data;
  },
  prepare: (id: string, signal: AbortSignal) => request(`/tracks/${encodeURIComponent(id)}/prepare`, { method: 'POST', signal }),
  stream: (id: string) => `/api/stream/${encodeURIComponent(id)}`,
};
