import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { emptyLibrary, loadLibrary, saveLibrary } from '../shared/storage';
import type { Library, Track } from '../shared/types';
import { useToast } from '../shared/ui';

interface LibraryContextValue {
  data: Library;
  ready: boolean;
  toggleFavorite: (track: Track) => void;
  addRecent: (track: Track) => void;
  createPlaylist: (name: string) => string;
  renamePlaylist: (id: string, name: string) => void;
  deletePlaylist: (id: string) => void;
  addToPlaylist: (id: string, track: Track) => void;
  removeFromPlaylist: (id: string, trackId: string) => void;
  restore: (data: Library) => void;
}

const Context = createContext<LibraryContextValue | null>(null);
export const useLibrary = () => useContext(Context)!;

export function LibraryProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState(emptyLibrary);
  const [ready, setReady] = useState(false);
  const latest = useRef(data);
  const notify = useToast();
  useEffect(() => {
    let active = true;
    loadLibrary().then(saved => {
      if (active) { latest.current = saved; setData(saved); }
    }).catch(() => { if (active) notify('Không đọc được thư viện đã lưu. Bạn vẫn có thể nghe nhạc trong phiên này.'); })
      .finally(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, []);

  function update(transform: (value: Library) => Library) {
    if (!ready) return;
    const value = transform(latest.current);
    latest.current = value;
    setData(value);
    saveLibrary(value).catch(() => notify('Chưa lưu được thư viện trên thiết bị. Hãy kiểm tra dung lượng trình duyệt.'));
  }
  const value: LibraryContextValue = {
    data, ready,
    toggleFavorite: track => update(old => ({ ...old, favorites: old.favorites.some(item => item.id === track.id)
      ? old.favorites.filter(item => item.id !== track.id) : [track, ...old.favorites].slice(0, 2000) })),
    addRecent: track => update(old => ({ ...old, recent: [track, ...old.recent.filter(item => item.id !== track.id)].slice(0, 30) })),
    createPlaylist: name => {
      const id = globalThis.crypto?.randomUUID?.() ?? `playlist-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      update(old => ({ ...old, playlists: [...old.playlists, { id, name: name.trim(), tracks: [], cover: old.playlists.length % 4 }].slice(0, 100) }));
      return id;
    },
    renamePlaylist: (id, name) => update(old => ({ ...old, playlists: old.playlists.map(p => p.id === id ? { ...p, name: name.trim() } : p) })),
    deletePlaylist: id => update(old => ({ ...old, playlists: old.playlists.filter(p => p.id !== id) })),
    addToPlaylist: (id, track) => update(old => ({ ...old, playlists: old.playlists.map(p => p.id === id && !p.tracks.some(t => t.id === track.id)
      ? { ...p, tracks: [...p.tracks, track].slice(0, 1000) } : p) })),
    removeFromPlaylist: (id, trackId) => update(old => ({ ...old, playlists: old.playlists.map(p => p.id === id ? { ...p, tracks: p.tracks.filter(t => t.id !== trackId) } : p) })),
    restore: restored => update(() => restored),
  };
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
