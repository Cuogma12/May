import { Headphones, Plus, Search } from 'lucide-react';
import { useLibrary } from '../../app/LibraryProvider';
import { usePlayer } from '../player/PlayerProvider';
import { Artwork, Button, EmptyState } from '../../shared/ui';
import { greeting } from '../../shared/format';
import { navigate } from '../../shared/useRoute';
import { PlaylistCover } from '../library/PlaylistCover';

export function Home({ onCreate }: { onCreate: () => void }) {
  const library = useLibrary();
  const player = usePlayer();
  const recent = library.data.recent;
  return <div className="page home-page">
    <header className="page-greeting"><div><p>{greeting()}</p><h1>Hôm nay nghe gì?</h1></div><span className="greeting-avatar"><Headphones size={23} /></span></header>
    <section className="section">
      <div className="section-heading"><h2>Nghe gần đây</h2>{recent.length > 0 && <span className="muted">Dành riêng cho bạn</span>}</div>
      {recent.length ? <div className="recent-grid">{recent.slice(0, 8).map((track, index) => <button className="album-card" key={track.id} onClick={() => player.play(recent, index)}><Artwork src={track.artwork} title={track.title} /><strong>{track.title}</strong><span>{track.artist}</span></button>)}</div>
        : <div className="first-listen"><span className="first-listen__icon"><Headphones size={32} strokeWidth={1.5} /></span><div><span className="eyebrow">GÓC NHẠC CỦA BẠN</span><h3>Bắt đầu bằng một bài bạn thích.</h3><p>Những giai điệu bạn nghe sẽ ở lại đây.</p><Button variant="secondary" onClick={() => navigate('search')}><Search size={17} /> Tìm một bài nhạc</Button></div></div>}
    </section>
    <section className="section"><div className="section-heading"><h2>Playlist của bạn</h2><Button variant="ghost" onClick={onCreate}><Plus size={17} />Tạo mới</Button></div>
      {library.data.playlists.length ? <div className="playlist-grid">{library.data.playlists.map(playlist => <button className="playlist-card" key={playlist.id} onClick={() => navigate(`playlist/${playlist.id}`)}><PlaylistCover playlist={playlist} /><span className="playlist-card__info"><strong>{playlist.name}</strong><span>{playlist.tracks.length} bài hát</span></span></button>)}</div>
        : <EmptyState title="Một playlist cho mỗi tâm trạng" action={<Button onClick={onCreate}><Plus size={18} />Tạo playlist</Button>} />}
    </section>
    <p className="page-footnote">Một chút nhạc, một chút bình yên.</p>
  </div>;
}
