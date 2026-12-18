import { useEffect, useRef, useState, type FormEvent } from 'react';
import { AudioLines, Search as SearchIcon, X } from 'lucide-react';
import { api } from '../../shared/api';
import type { Track } from '../../shared/types';
import { Button, EmptyState, IconButton, Spinner } from '../../shared/ui';
import { TrackList } from '../../shared/TrackList';
import { usePlayer } from '../player/PlayerProvider';

export function Search({ onOptions }: { onOptions: (track: Track) => void }) {
  const player = usePlayer();
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(input.trim()), 650);
    return () => clearTimeout(timer);
  }, [input]);
  useEffect(() => {
    setTracks([]);
    setError('');
    if (query.length < 2) { setLoading(false); return; }
    const controller = new AbortController();
    setLoading(true);
    api.search(query, controller.signal).then(setTracks).catch(cause => {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Chưa tìm được nhạc.');
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [query, attempt]);
  function submit(event: FormEvent) { event.preventDefault(); setQuery(input.trim()); inputRef.current?.blur(); }
  return <div className="page search-page"><header className="page-title"><span className="eyebrow">TÌM GIAI ĐIỆU CỦA BẠN</span><h1>Tìm kiếm</h1></header>
    <form className="search-field" onSubmit={submit} role="search"><SearchIcon size={22} /><input ref={inputRef} aria-label="Tìm bài hát, nghệ sĩ" placeholder="Tìm bài hát, nghệ sĩ…" value={input} maxLength={100} onChange={event => setInput(event.target.value)} type="search" enterKeyHint="search" autoComplete="off" />{input && <IconButton label="Xóa từ khóa" onClick={() => { setInput(''); setQuery(''); inputRef.current?.focus(); }}><X size={19} /></IconButton>}</form>
    {query.length >= 2 ? <section className="section"><div className="section-heading"><h2>Bài hát</h2>{!loading && !error && <span className="muted">{tracks.length} kết quả</span>}</div>
      {loading ? <div className="search-loading"><Spinner label="Đang tìm nhạc…" /><div className="skeleton-list" aria-hidden="true">{Array.from({ length: 5 }, (_, i) => <div className="skeleton-row" key={i}><i /><span><i /><i /></span></div>)}</div></div>
        : error ? <EmptyState icon={<AudioLines />} title="Chưa tìm được nhạc" action={<Button variant="secondary" onClick={() => setAttempt(value => value + 1)}>Thử lại</Button>}>{error}</EmptyState>
        : tracks.length ? <TrackList tracks={tracks} onOptions={onOptions} currentId={player.track?.id} playing={player.playing} onPlay={index => player.play(tracks, index)} onToggle={player.toggle} />
        : <EmptyState icon={<SearchIcon />} title="Chưa thấy bài bạn tìm">Thử tên bài hát hoặc nghệ sĩ khác nhé.</EmptyState>}
    </section> : <EmptyState icon={<SearchIcon />} title="Bạn muốn nghe gì?">Nhập ít nhất 2 ký tự để tìm bài hát và nghệ sĩ yêu thích.</EmptyState>}
  </div>;
}
