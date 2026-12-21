import { useState } from 'react';
import { Heart, Home as HomeIcon, Library, Plus, Search as SearchIcon, Settings2 } from 'lucide-react';
import { Brand, IconButton, Spinner } from '../shared/ui';
import { navigate, useRoute } from '../shared/useRoute';
import { useLibrary } from './LibraryProvider';
import { Home } from '../modules/home/Home';
import { Search } from '../modules/search/Search';
import { LibraryView, PlaylistView } from '../modules/library/Library';
import { MiniPlayer, NowPlaying, QueueDialog } from '../modules/player/PlayerViews';
import { usePlayer } from '../modules/player/PlayerProvider';
import { PlaylistForm, SettingsDialog, TrackOptions } from './Dialogs';
import type { Playlist, Track } from '../shared/types';
import { InstallHelp } from '../shared/InstallHelp';

export function App() {
  const route = useRoute();
  const library = useLibrary();
  const player = usePlayer();
  const [fullPlayer, setFullPlayer] = useState(false);
  const [queue, setQueue] = useState(false);
  const [options, setOptions] = useState<Track | null>(null);
  const [form, setForm] = useState<Playlist | 'create' | null>(null);
  const [settings, setSettings] = useState(false);
  if (!library.ready || !player.ready) return <div className="app-loading"><Brand /><Spinner label="Đang mở góc nhạc của bạn…" /></div>;
  const playlistId = route.startsWith('playlist/') ? route.slice(9) : undefined;
  const tabs = [
    { id: 'home', label: 'Trang chủ', icon: HomeIcon },
    { id: 'search', label: 'Tìm kiếm', icon: SearchIcon },
    { id: 'library', label: 'Thư viện', icon: Library },
  ];
  const create = () => setForm('create');
  return <div className={`app-shell ${player.track ? 'has-player' : ''}`}>
    <aside className="sidebar"><Brand /><nav aria-label="Điều hướng bên"><ul>{tabs.map(tab => <li key={tab.id}><a href={`#${tab.id}`} className={(tab.id === 'library' ? route === 'library' || playlistId || route === 'favorites' : route === tab.id) ? 'is-active' : ''}><tab.icon size={21} />{tab.label}</a></li>)}</ul></nav>
      <div className="sidebar__playlists"><div><span>PLAYLIST CỦA BẠN</span><IconButton label="Tạo playlist" onClick={create}><Plus size={18} /></IconButton></div><a href="#favorites"><Heart size={17} />Bài hát yêu thích</a>{library.data.playlists.map(playlist => <a key={playlist.id} className={playlistId === playlist.id ? 'is-active' : ''} href={`#playlist/${playlist.id}`}>{playlist.name}</a>)}</div>
      <button className="sidebar__settings" onClick={() => setSettings(true)}><Settings2 size={18} />Thư viện trên thiết bị</button>
    </aside>
    <div className="workspace"><header className="topbar"><Brand compact /><span className="topbar__tagline">Âm nhạc, theo cách của bạn.</span><IconButton label="Cài đặt thư viện" onClick={() => setSettings(true)}><Settings2 size={20} /></IconButton></header>
      <main id="main-content"><InstallHelp /><div hidden={route !== 'home'}><Home onCreate={create} /></div><div hidden={route !== 'search'}><Search onOptions={setOptions} /></div>{route === 'library' && <LibraryView onCreate={create} />}{(playlistId || route === 'favorites') && <PlaylistView playlist={library.data.playlists.find(p => p.id === playlistId)} favorite={route === 'favorites'} onOptions={setOptions} onManage={setForm} />}{!['home', 'search', 'library', 'favorites'].includes(route) && !playlistId && <div className="page"><h1>Không tìm thấy trang</h1><button className="button button--secondary" onClick={() => navigate('home')}>Về trang chủ</button></div>}</main>
    </div>
    <div className="bottom-dock"><MiniPlayer onOpen={() => setFullPlayer(true)} /><nav className="bottom-nav" aria-label="Điều hướng chính">{tabs.map(tab => {
      const active = tab.id === 'library' ? route === 'library' || !!playlistId || route === 'favorites' : route === tab.id;
      return <a key={tab.id} href={`#${tab.id}`} aria-current={active ? 'page' : undefined} className={active ? 'is-active' : ''}><tab.icon size={22} fill={active && tab.id === 'home' ? 'currentColor' : 'none'} strokeWidth={1.7} /><span>{tab.label}</span></a>;
    })}</nav></div>
    {fullPlayer && <NowPlaying onClose={() => setFullPlayer(false)} onQueue={() => setQueue(true)} onOptions={setOptions} />}
    {queue && <QueueDialog onClose={() => setQueue(false)} />}
    {settings && <SettingsDialog onClose={() => setSettings(false)} />}
    {options && <TrackOptions track={options} playlistId={playlistId} onClose={() => setOptions(null)} onCreate={() => { setOptions(null); create(); }} />}
    {form && <PlaylistForm playlist={form === 'create' ? undefined : form} onClose={() => setForm(null)} />}
  </div>;
}
