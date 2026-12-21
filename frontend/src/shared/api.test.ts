import { afterEach, expect, test, vi } from 'vitest';
import { api } from './api';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

test('search times out a hanging network request instead of loading forever', async () => {
  vi.useFakeTimers();
  vi.stubGlobal('fetch', vi.fn((_url: string, options: RequestInit) => new Promise((_resolve, reject) => {
    options.signal!.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
  })));
  const result = expect(api.search('Vũ', new AbortController().signal)).rejects.toMatchObject({ status: 504 });
  await vi.advanceTimersByTimeAsync(50000);
  await result;
});

test('canceling a preparation aborts its polling timer', async () => {
  vi.useFakeTimers();
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ready: false }), { status: 202 }));
  vi.stubGlobal('fetch', fetcher);
  const controller = new AbortController();
  const result = expect(api.prepare('aaaaaaaaaaa', controller.signal)).rejects.toMatchObject({ name: 'AbortError' });
  await vi.advanceTimersByTimeAsync(0);
  controller.abort();
  await result;
  await vi.advanceTimersByTimeAsync(5000);
  expect(fetcher).toHaveBeenCalledTimes(1);
});
