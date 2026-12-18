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
  const notify = useToast();
  const library = useLibrary();
  const track = state.queue[state.index];
  const duration = actualDuration || track?.duration || 0;

  function commit(change: Partial<Playback>) {
    const value = { ...latest.current, ...change };
    latest.current = value;
    setState(value);
  }
  function persist() {
    if (latest.current.queue.length) {
      const seconds = audio.current?.getAttribute('src') ? audio.current.currentTime : latest.current.position;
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
    commit({ queue, index, position: startAt });
    setPosition(startAt);
    setActualDuration(0);
    setError('');
    setLoading(true);
    resumeAt.current = startAt;
    const attempt = ++generation.current;
    element.src = api.stream(selected.id);
    // Call play within the tap handler; do not await network work first on iOS.
    const promise = element.play();
    promise?.catch((cause: DOMException) => {
      if (!alive.current || attempt !== generation.current || cause.name === 'AbortError') return;
      setLoading(false);
      setPlaying(false);
      const message = cause.name === 'NotAllowedError' ? 'Chạm nút phát để tiếp tục nghe nhé.' : 'Chưa phát được bài này. Thử lại hoặc chọn bài khác nhé.';
      setError(message);
    });
  }
  function toggle() {
    const element = audio.current;
    if (!element || !latest.current.queue.length) return;
    if (!element.paused) { element.pause(); return; }
    if (!element.getAttribute('src') || error) {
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
    if (element?.readyState && element.getAttribute('src')) element.currentTime = value;
    else resumeAt.current = value;
    setPosition(value);
    commit({ position: value });
  }
  function previous() {
    if ((audio.current?.currentTime || 0) > 3) { seek(0); return; }
    start(Math.max(0, latest.current.index - 1));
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
  useEffect(() => {
    if (!track || !('mediaSession' in navigator) || !('MediaMetadata' in window)) return;
    navigator.mediaSession.metadata = new MediaMetadata({
      title: track.title, artist: track.artist, album: 'Mây', artwork: [{ src: track.artwork }],
    });
  }, [track?.id]);
  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    navigator.mediaSession.playbackState = playing ? 'playing' : 'paused';
    if (duration > 0) {
      try { navigator.mediaSession.setPositionState({ duration, position: Math.min(position, duration), playbackRate: 1 }); } catch {}
    }
  }, [playing, duration, position]);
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
    <audio ref={audio} preload="none" playsInline
      onLoadedMetadata={() => {
        const element = audio.current!;
        if (Number.isFinite(element.duration)) setActualDuration(element.duration);
        if (resumeAt.current) { element.currentTime = Math.min(resumeAt.current, element.duration || resumeAt.current); resumeAt.current = 0; }
      }}
      onPlaying={() => { setPlaying(true); setLoading(false); setError(''); if (latest.current.queue[latest.current.index]) library.addRecent(latest.current.queue[latest.current.index]); }}
      onPause={() => { setPlaying(false); setLoading(false); persist(); }}
      onWaiting={() => setLoading(true)}
      onCanPlay={() => setLoading(false)}
      onTimeUpdate={() => setPosition(audio.current?.currentTime || 0)}
      onEnded={() => advance(true)}
      onError={() => { setLoading(false); setPlaying(false); setError('Chưa phát được bài này từ nguồn nhạc. Thử lại hoặc chọn bài khác nhé.'); }}
    />
    {children}
  </Context.Provider>;
}
