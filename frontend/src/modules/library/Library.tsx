import { ChevronLeft, Heart, MoreHorizontal, Play, Plus, Search } from 'lucide-react';
import { useLibrary } from '../../app/LibraryProvider';
import { usePlayer } from '../player/PlayerProvider';
import { Button, EmptyState, IconButton } from '../../shared/ui';
import { TrackList } from '../../shared/TrackList';
import { navigate } from '../../shared/useRoute';
import type { Playlist, Track } from '../../shared/types';
import { PlaylistCover } from './PlaylistCover';

export function LibraryView({ onCreate }: { onCreate: () => void }) {
  const library = useLibrary();
  return <div className="page"><header className="page-title page-title--actions"><div><span className="eyebrow">ÂM NHẠC CỦA RIÊNG BẠN</span><h1>Thư viện</h1></div><IconButton label="Tạo playlist" onClick={onCreate}><Plus /></IconButton></header>
    <button className="favorites-card" onClick={() => navigate('favorites')}><span><Heart size={28} fill="currentColor" /></span><span><strong>Bài hát yêu thích</strong><small>{library.data.favorites.length} bài hát</small></span><Play size={23} fill="currentColor" /></button>
    <div className="section-heading"><h2>Playlist của bạn</h2><span className="muted">{library.data.playlists.length} playlist</span></div>
    <div className="library-list">{library.data.playlists.map(playlist => <button key={playlist.id} onClick={() => navigate(`playlist/${playlist.id}`)}><PlaylistCover playlist={playlist} /><span><strong>{playlist.name}</strong><small>{playlist.tracks.length} bài hát</small></span></button>)}</div>
    <Button className="create-playlist" variant="secondary" onClick={onCreate}><Plus size={18} /> Tạo playlist mới</Button>
  </div>;
}

export function PlaylistView({ playlist, favorite, onOptions, onManage }: { playlist?: Playlist; favorite?: boolean; onOptions: (track: Track) => void; onManage: (playlist: Playlist) => void }) {
  const library = useLibrary();
  const player = usePlayer();
  const tracks = favorite ? library.data.favorites : playlist?.tracks || [];
  if (!favorite && !playlist) return <div className="page"><EmptyState title="Playlist này không còn tồn tại" action={<Button onClick={() => navigate('library')}>Về thư viện</Button>} /></div>;
  const name = favorite ? 'Bài hát yêu thích' : playlist!.name;
  return <div className="page playlist-page"><header className="playlist-page__top"><IconButton label="Về thư viện" onClick={() => navigate('library')}><ChevronLeft /></IconButton>{playlist && <IconButton label="Quản lý playlist" onClick={() => onManage(playlist)}><MoreHorizontal /></IconButton>}</header>
    <section className="playlist-hero"><PlaylistCover playlist={playlist} favorite={favorite} /><div><span className="eyebrow">{favorite ? 'DÀNH RIÊNG CHO BẠN' : 'PLAYLIST CỦA BẠN'}</span><h1>{name}</h1><p>{tracks.length} bài hát</p><Button onClick={() => player.play(tracks)} disabled={!tracks.length}><Play size={18} fill="currentColor" />Phát nhạc</Button></div></section>
    {tracks.length ? <TrackList tracks={tracks} onOptions={onOptions} currentId={player.track?.id} playing={player.playing} onPlay={index => player.play(tracks, index)} onToggle={player.toggle} /> : <EmptyState icon={favorite ? <Heart /> : <Search />} title={favorite ? 'Giữ lại những bài bạn yêu' : 'Playlist đang đợi bài đầu tiên'} action={<Button variant="secondary" onClick={() => navigate('search')}><Search size={17} />Tìm nhạc</Button>}>{favorite ? 'Chạm trái tim trên bài hát để lưu vào đây.' : 'Tìm bài hát, mở dấu ba chấm rồi thêm vào playlist này.'}</EmptyState>}
  </div>;
}
