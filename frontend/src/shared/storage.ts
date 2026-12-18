import { get, set } from 'idb-keyval';
import { isTrack, type Library, type Playback } from './types';

const LIBRARY_KEY = 'may.library.v1';
const PLAYER_KEY = 'may.player.v1';

export function emptyLibrary(): Library {
  return {
    version: 1,
    playlists: ['Đi làm', 'Đêm muộn', 'Nhạc Việt', 'Chill một chút'].map((name, cover) => ({
      id: `starter-${cover}`, name, cover, tracks: [],
    })),
    favorites: [], recent: [],
  };
}

export function parseLibrary(value: unknown): Library {
  if (!value || typeof value !== 'object') throw new Error('File sao lưu không hợp lệ.');
  const data = value as Library;
  if (data.version !== 1 || !Array.isArray(data.playlists) || data.playlists.length > 100
    || !Array.isArray(data.favorites) || data.favorites.length > 2000 || !data.favorites.every(isTrack)
    || !Array.isArray(data.recent) || !data.recent.every(isTrack)
    || !data.playlists.every(p => p && typeof p.id === 'string' && p.id.length <= 100
      && typeof p.name === 'string' && p.name.trim().length > 0 && p.name.length <= 60
      && Number.isInteger(p.cover) && p.cover >= 0 && p.cover <= 3
      && Array.isArray(p.tracks) && p.tracks.length <= 1000 && p.tracks.every(isTrack))
    || new Set(data.playlists.map(p => p.id)).size !== data.playlists.length) {
    throw new Error('File sao lưu không đúng định dạng của Mây.');
  }
  return {
    version: 1, favorites: data.favorites, recent: data.recent.slice(0, 30),
    playlists: data.playlists.map(p => ({ id: p.id, name: p.name.trim(), cover: p.cover, tracks: p.tracks })),
  };
}

export async function loadLibrary(): Promise<Library> {
  const data = await get(LIBRARY_KEY);
  return data === undefined ? emptyLibrary() : parseLibrary(data);
}

// Chain writes so a slow IndexedDB transaction cannot replace a newer change.
let saving = Promise.resolve();
export function saveLibrary(data: Library): Promise<void> {
  const next = saving.catch(() => {}).then(() => set(LIBRARY_KEY, data));
  saving = next;
  return next;
}

export async function loadPlayback(): Promise<Playback | null> {
  const data = await get<Playback>(PLAYER_KEY);
  if (!data || !Array.isArray(data.queue) || data.queue.length > 200 || !data.queue.every(isTrack)
    || !Number.isInteger(data.index) || data.index < 0 || data.index >= data.queue.length
    || !Number.isFinite(data.position) || data.position < 0 || data.position > 1800
    || typeof data.shuffle !== 'boolean' || !['off', 'all', 'one'].includes(data.repeat)) return null;
  return data;
}
export const savePlayback = (data: Playback) => set(PLAYER_KEY, data);
