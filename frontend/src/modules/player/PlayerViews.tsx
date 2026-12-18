import { ChevronDown, Heart, ListMusic, LoaderCircle, MoreHorizontal, Pause, Play, Repeat, Repeat1, Shuffle, SkipBack, SkipForward, Volume2, X } from 'lucide-react';
import { usePlayer } from './PlayerProvider';
import { useLibrary } from '../../app/LibraryProvider';
import { Artwork, Dialog, EmptyState, IconButton, useToast } from '../../shared/ui';
import { timeLabel } from '../../shared/format';
import type { Track } from '../../shared/types';

function PlayIcon() {
  const player = usePlayer();
  return player.loading ? <LoaderCircle className="spin" /> : player.playing ? <Pause fill="currentColor" /> : <Play fill="currentColor" />;
}

export function MiniPlayer({ onOpen }: { onOpen: () => void }) {
  const player = usePlayer();
  if (!player.track) return null;
  return <section className="mini-player" aria-label="Trình phát thu gọn">
    <div className="mini-player__progress"><span style={{ width: `${player.duration ? Math.min(100, player.position / player.duration * 100) : 0}%` }} /></div>
    <button className="mini-player__main" onClick={onOpen} aria-label="Mở trình phát">
      <Artwork src={player.track.artwork} />
      <span className="mini-player__text"><strong>{player.track.title}</strong><span>{player.error ? 'Chưa phát được · Chạm để xem' : player.loading ? 'Đang lấy bài nhạc…' : player.track.artist}</span></span>
    </button>
    <IconButton label={player.playing ? 'Tạm dừng' : 'Phát'} onClick={player.toggle}><PlayIcon /></IconButton>
    <IconButton className="mini-player__next" label="Bài tiếp theo" onClick={player.next}><SkipForward fill="currentColor" size={20} /></IconButton>
  </section>;
}

export function NowPlaying({ onClose, onQueue, onOptions }: { onClose: () => void; onQueue: () => void; onOptions: (track: Track) => void }) {
  const player = usePlayer();
  const library = useLibrary();
  const notify = useToast();
  if (!player.track) return null;
  const liked = library.data.favorites.some(track => track.id === player.track!.id);
  return <Dialog title="Đang phát" className="now-playing" onClose={onClose}>
    <header className="now-playing__top"><IconButton label="Thu gọn trình phát" onClick={onClose}><ChevronDown /></IconButton><span>ĐANG PHÁT TỪ MÂY</span><IconButton label="Tùy chọn bài hát" onClick={() => onOptions(player.track!)}><MoreHorizontal /></IconButton></header>
    <div className="now-playing__art"><Artwork src={player.track.artwork} title={player.track.title} /></div>
    <div className="now-playing__details"><div><h1>{player.track.title}</h1><p>{player.track.artist}</p></div><IconButton label={liked ? 'Bỏ yêu thích' : 'Thêm vào yêu thích'} active={liked} onClick={() => library.toggleFavorite(player.track!)}><Heart fill={liked ? 'currentColor' : 'none'} /></IconButton></div>
    {player.error && <p className="player-error" role="alert">{player.error}</p>}
    <div className="seek"><input type="range" aria-label="Tua bài hát" min="0" max={player.duration || 1} step="0.1" value={Math.min(player.position, player.duration || 1)} onChange={event => player.seek(Number(event.target.value))} style={{ '--progress': `${player.duration ? player.position / player.duration * 100 : 0}%` } as React.CSSProperties} /><div><span>{timeLabel(player.position)}</span><span>−{timeLabel(player.duration - player.position)}</span></div></div>
    <div className="transport">
      <IconButton label="Phát ngẫu nhiên" active={player.state.shuffle} onClick={player.toggleShuffle}><Shuffle size={21} /></IconButton>
      <IconButton label="Bài trước" onClick={player.previous}><SkipBack fill="currentColor" size={28} /></IconButton>
      <IconButton className="transport__play" label={player.playing ? 'Tạm dừng' : 'Phát'} onClick={player.toggle}><PlayIcon /></IconButton>
      <IconButton label="Bài tiếp theo" onClick={player.next}><SkipForward fill="currentColor" size={28} /></IconButton>
      <IconButton label={`Lặp lại: ${player.state.repeat === 'off' ? 'tắt' : player.state.repeat === 'all' ? 'tất cả' : 'một bài'}`} active={player.state.repeat !== 'off'} onClick={player.cycleRepeat}>{player.state.repeat === 'one' ? <Repeat1 size={21} /> : <Repeat size={21} />}</IconButton>
    </div>
    <footer className="now-playing__footer"><IconButton label="Âm lượng" onClick={() => notify('Điều chỉnh bằng nút âm lượng trên thiết bị nhé.')}><Volume2 size={21} /></IconButton><span>Một chút nhạc, một chút bình yên.</span><IconButton label="Mở hàng chờ" onClick={onQueue}><ListMusic size={22} /></IconButton></footer>
  </Dialog>;
}

export function QueueDialog({ onClose }: { onClose: () => void }) {
  const player = usePlayer();
  return <Dialog title="Hàng chờ" onClose={onClose}>
    {!player.state.queue.length ? <EmptyState title="Hàng chờ còn trống" /> : <ul className="queue-list">{player.state.queue.map((track, index) => <li key={`${track.id}-${index}`} className={index === player.state.index ? 'is-active' : ''}>
      <button className="queue-list__track" onClick={() => player.select(index)}><Artwork src={track.artwork} /><span><strong>{track.title}</strong><small>{index === player.state.index ? 'Đang chọn' : track.artist}</small></span></button>
      {index !== player.state.index && <IconButton label={`Bỏ ${track.title} khỏi hàng chờ`} onClick={() => player.removeFromQueue(index)}><X size={18} /></IconButton>}
    </li>)}</ul>}
  </Dialog>;
}
