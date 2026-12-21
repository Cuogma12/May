import { isTrack, type Track } from './types';

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 60000): Promise<T> {
  const controller = new AbortController();
  let timedOut = false;
  const abort = () => controller.abort();
  if (init?.signal?.aborted) controller.abort();
  init?.signal?.addEventListener('abort', abort, { once: true });
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  try {
    const response = await fetch(`/api${path}`, {
      credentials: 'same-origin',
      ...init,
      signal: controller.signal,
      headers: { ...init?.headers, ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
    });
    const data = await response.json().catch(cause => { if (controller.signal.aborted) throw cause; return null; });
    if (!response.ok) {
      if (response.status === 401) window.dispatchEvent(new Event('may:unauthorized'));
      throw new ApiError(data?.error?.message || 'Chưa kết nối được máy chủ. Thử lại sau nhé.', response.status);
    }
    return data as T;
  } catch (cause) {
    if (timedOut) throw new ApiError('Máy chủ phản hồi quá lâu. Chạm thử lại nhé.', 504);
    throw cause;
  } finally {
    clearTimeout(timer);
    init?.signal?.removeEventListener('abort', abort);
  }
}

function delay(milliseconds: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const abort = () => { clearTimeout(timer); signal.removeEventListener('abort', abort); reject(new DOMException('Aborted', 'AbortError')); };
    const timer = setTimeout(() => { signal.removeEventListener('abort', abort); resolve(); }, milliseconds);
    signal.addEventListener('abort', abort, { once: true });
    if (signal.aborted) abort();
  });
}

export const api = {
  session: () => request<{ authenticated: boolean; protected: boolean }>('/session'),
  login: (password: string) => request('/session', { method: 'POST', body: JSON.stringify({ password }) }),
  async search(query: string, signal: AbortSignal): Promise<Track[]> {
    const data = await request<unknown>(`/search?q=${encodeURIComponent(query)}`, { signal }, 50000);
    if (!Array.isArray(data) || !data.every(isTrack)) throw new Error('Dữ liệu bài hát chưa hợp lệ. Thử tìm lại nhé.');
    return data;
  },
  async prepare(id: string, signal: AbortSignal): Promise<void> {
    const path = `/tracks/${encodeURIComponent(id)}`;
    let status = await request<{ ready: boolean }>(`${path}/prepare`, { method: 'POST', signal }, 20000);
    const deadline = Date.now() + 195000;
    while (!status.ready) {
      if (Date.now() > deadline) throw new ApiError('Chuẩn bị bài quá lâu. Chạm phát để thử lại nhé.', 504);
      await delay(2000, signal);
      status = await request<{ ready: boolean }>(`${path}/status`, { signal }, 15000);
    }
  },
  stream: (id: string) => `/api/stream/${encodeURIComponent(id)}`,
};
