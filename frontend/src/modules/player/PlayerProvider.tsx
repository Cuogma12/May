import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { api } from '../../shared/api';
import { loadPlayback, savePlayback } from '../../shared/storage';
import type { Playback, Track } from '../../shared/types';
import { useToast } from '../../shared/ui';
import { useLibrary } from '../../app/LibraryProvider';
import { nextIndex, removeQueueTrack } from './queue';

interface PlayerValue {
  ready: boolean;
  state: Playback;
  track: Track | undefined;
  playing: boolean;
  loading: boolean;
  error: string;
  position: number;
  duration: number;
  play: (tracks: Track[], index?: number) => void;
  toggle: () => void;
  next: () => void;
  previous: () => void;
  seek: (position: number) => void;
  addToQueue: (track: Track) => void;
  removeFromQueue: (index: number) => void;
  select: (index: number) => void;
  toggleShuffle: () => void;
  cycleRepeat: () => void;
}
const Context = createContext<PlayerValue | null>(null);
export const usePlayer = () => useContext(Context)!;
const initial: Playback = { queue: [], index: 0, position: 0, shuffle: false, repeat: 'off' };
// A 50 ms silent WAV, used once within the user's tap to activate this audio element.
const unlockAudio = 'data:audio/wav;base64,UklGRrQBAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YZABAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICA';

export function PlayerProvider({ children }: { children: ReactNode }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [state, setState] = useState<Playback>(initial);
  const latest = useRef(state);
  const [ready, setReady] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [position, setPosition] = useState(0);
  const [actualDuration, setActualDuration] = useState(0);
  const resumeAt = useRef(0);
  const generation = useRef(0);
  const alive = useRef(true);
  const preparing = useRef(false);
  const preparation = useRef<AbortController | null>(null);
  const notify = useToast();
  const library = useLibrary();
  const track = state.queue[state.index];
  const duration = actualDuration || track?.duration || 0;
  const hasTrackSource = () => !!audio.current?.getAttribute('src')?.startsWith('/api/stream/');

  function commit(change: Partial<Playback>) {
    const value = { ...latest.current, ...change };
    latest.current = value;
    setState(value);
  }
  function persist() {
    if (latest.current.queue.length) {
      const seconds = !preparing.current && audio.current?.getAttribute('src')?.startsWith('/api/stream/') ? audio.current.currentTime : latest.current.position;
      savePlayback({ ...latest.current, position: seconds || 0 }).catch(() => {});
    }
  }

  useEffect(() => {
    alive.current = true;
    loadPlayback().then(saved => {
      if (saved && alive.current) {
        commit(saved);
        setPosition(saved.position);
        resumeAt.current = saved.position;
      }
    }).catch(() => {}).finally(() => { if (alive.current) setReady(true); });
    const timer = window.setInterval(persist, 10000);
    window.addEventListener('pagehide', persist);
    return () => {
      alive.current = false;
      generation.current++;
      preparation.current?.abort();
      clearInterval(timer);
      window.removeEventListener('pagehide', persist);
      persist();
      audio.current?.pause();
    };
  }, []);

  function start(index: number, queue = latest.current.queue, startAt = 0) {
    const selected = queue[index];
    const element = audio.current;
    if (!selected || !element || !ready) return;
    preparation.current?.abort();
    preparing.current = true;
    element.pause();
    setPlaying(false);
    commit({ queue, index, position: startAt });
    setPosition(startAt);
    setActualDuration(0);
    setError('');
    setLoading(true);
    resumeAt.current = startAt;
    const attempt = ++generation.current;
    if (!element.getAttribute('src')) {
      element.src = unlockAudio;
      element.play().catch(() => {});
    }
    const controller = new AbortController();
    preparation.current = controller;
    // Fetch can wait for preparation; the iOS media loader no longer waits for a cold download.
    api.prepare(selected.id, controller.signal).then(async () => {
      if (!alive.current || attempt !== generation.current || controller.signal.aborted) return;
      preparing.current = false;
      element.src = api.stream(selected.id);
      await element.play();
    }).catch((cause: Error) => {
      if (!alive.current || attempt !== generation.current || controller.signal.aborted || cause.name === 'AbortError') return;
      preparing.current = false;
      setLoading(false);
      setPlaying(false);
      const message = cause.name === 'NotAllowedError' ? 'Bài đã sẵn sàng. Chạm nút phát để nghe nhé.' : cause.message || 'Chưa phát được bài này. Thử lại nhé.';
      setError(message);
    });
  }
  function toggle() {
    const element = audio.current;
    if (!element || !latest.current.queue.length) return;
    if (preparing.current) {
      preparation.current?.abort();
      generation.current++;
      preparing.current = false;
      element.pause();
      element.removeAttribute('src');
      element.load();
      setLoading(false);
      setPlaying(false);
      return;
    }
    if (!element.paused) { element.pause(); return; }
    if (!element.getAttribute('src')?.startsWith('/api/stream/') || element.error) {
      start(latest.current.index, latest.current.queue, latest.current.position);
      return;
    }
    element.play().catch(() => setError('Chạm nút phát một lần nữa để tiếp tục.'));
  }
  function advance(automatic = false) {
    const index = nextIndex(latest.current, automatic);
    if (index === null) { setPlaying(false); setLoading(false); persist(); return; }
    start(index);
  }
  function seek(seconds: number) {
    const element = audio.current;
    const value = Math.max(0, Math.min(seconds, duration));
    if (!preparing.current && element?.readyState && element.getAttribute('src')?.startsWith('/api/stream/')) element.currentTime = value;
    else resumeAt.current = value;
    setPosition(value);
    commit({ position: value });
  }
  function previous() {
    if ((audio.current?.currentTime || 0) > 3) { seek(0); return; }
    start(Math.max(0, latest.current.index - 1));
  }

  function syncMediaSession(refreshMetadata = false) {
    if (!('mediaSession' in navigator) || preparing.current) return;
    const selected = latest.current.queue[latest.current.index];
    const element = audio.current;
    if (!selected || !element || !element.getAttribute('src')?.startsWith('/api/stream/')) return;
    const session = navigator.mediaSession;
    try {
      if ('MediaMetadata' in window && (refreshMetadata || session.metadata?.title !== selected.title || session.metadata?.artist !== selected.artist)) session.metadata = new MediaMetadata({
        title: selected.title, artist: selected.artist, album: 'Mây',
        artwork: [{ src: selected.artwork }, { src: new URL('/apple-touch-icon.png', location.origin).href, sizes: '180x180', type: 'image/png' }],
      });
    } catch { /* A browser may reject optional metadata without affecting playback. */ }
    try { session.playbackState = element.paused ? 'paused' : 'playing'; } catch {}
    if (Number.isFinite(element.duration) && element.duration > 0) {
      try { session.setPositionState({ duration: element.duration, position: Math.min(element.currentTime, element.duration), playbackRate: element.playbackRate }); } catch {}
    }
  }

  const handlers = useRef({ toggle, previous, advance, seek });
  handlers.current = { toggle, previous, advance, seek };
  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    const session = navigator.mediaSession;
    const actions: Partial<Record<MediaSessionAction, MediaSessionActionHandler>> = {
      play: () => { if (audio.current?.paused) handlers.current.toggle(); },
      pause: () => audio.current?.pause(),
      previoustrack: () => handlers.current.previous(),
      nexttrack: () => handlers.current.advance(),
      seekto: details => { if (details.seekTime !== undefined) handlers.current.seek(details.seekTime); },
      seekbackward: details => handlers.current.seek((audio.current?.currentTime || 0) - (details.seekOffset || 10)),
      seekforward: details => handlers.current.seek((audio.current?.currentTime || 0) + (details.seekOffset || 10)),
    };
    for (const [action, handler] of Object.entries(actions)) {
      try { session.setActionHandler(action as MediaSessionAction, handler); } catch { /* Safari support varies. */ }
    }
    return () => { for (const action of Object.keys(actions)) { try { session.setActionHandler(action as MediaSessionAction, null); } catch {} } };
  }, []);
  useEffect(() => { syncMediaSession(); }, [track?.id, playing, duration]);
  const syncSession = useRef(syncMediaSession);
  syncSession.current = syncMediaSession;
  useEffect(() => {
    const sync = () => syncSession.current(true);
    document.addEventListener('visibilitychange', sync);
    window.addEventListener('pageshow', sync);
    return () => { document.removeEventListener('visibilitychange', sync); window.removeEventListener('pageshow', sync); };
  }, []);
  useEffect(() => {
    if (!playing) return;
    const next = nextIndex(state, true);
    const nextTrack = next === null ? undefined : state.queue[next];
    if (!nextTrack || nextTrack.id === track?.id) return;
    const controller = new AbortController();
    api.prepare(nextTrack.id, controller.signal).catch(() => {});
    return () => controller.abort();
  }, [track?.id, playing, state.queue, state.index, state.repeat, state.shuffle]);

  const value: PlayerValue = {
    ready, state, track, playing, loading, error, position, duration,
    play: (tracks, index = 0) => start(index, tracks.slice(0, 200)),
    toggle, seek, next: () => advance(), previous,
    select: index => start(index),
    addToQueue: item => {
      if (latest.current.queue.length >= 200) { notify('Hàng chờ đã có 200 bài.'); return; }
      commit({ queue: [...latest.current.queue, item] });
      notify('Đã thêm vào hàng chờ.');
      persist();
    },
    removeFromQueue: index => { commit(removeQueueTrack(latest.current, index)); persist(); },
    toggleShuffle: () => commit({ shuffle: !latest.current.shuffle }),
    cycleRepeat: () => commit({ repeat: latest.current.repeat === 'off' ? 'all' : latest.current.repeat === 'all' ? 'one' : 'off' }),
  };
  return <Context.Provider value={value}>
    <audio ref={audio} preload="none" playsInline crossOrigin="use-credentials"
      onLoadedMetadata={() => {
        if (preparing.current || !hasTrackSource()) return;
        const element = audio.current!;
        if (Number.isFinite(element.duration)) setActualDuration(element.duration);
        if (resumeAt.current) { element.currentTime = Math.min(resumeAt.current, element.duration || resumeAt.current); resumeAt.current = 0; }
      }}
      onPlaying={() => { if (preparing.current || !hasTrackSource()) return; setPlaying(true); setLoading(false); setError(''); syncMediaSession(true); if (latest.current.queue[latest.current.index]) library.addRecent(latest.current.queue[latest.current.index]); }}
      onPause={() => { if (preparing.current || !hasTrackSource()) return; setPlaying(false); setLoading(false); syncMediaSession(); persist(); }}
      onWaiting={() => { if (audio.current?.getAttribute('src')) setLoading(true); }}
      onCanPlay={() => { if (!preparing.current && hasTrackSource()) setLoading(false); }}
      onTimeUpdate={() => { if (!preparing.current && hasTrackSource()) { setPosition(audio.current?.currentTime || 0); syncMediaSession(); } }}
      onEnded={() => { if (!preparing.current && hasTrackSource()) advance(true); }}
      onError={() => { if (preparing.current || !hasTrackSource()) return; setLoading(false); setPlaying(false); setError('Chưa phát được bài này từ nguồn nhạc. Thử lại hoặc chọn bài khác nhé.'); }}
    />
    {children}
  </Context.Provider>;
}
