import { useRef, useState, type FormEvent } from 'react';
import { Download, Heart, ListMusic, ListPlus, Plus, Upload, Trash2 } from 'lucide-react';
import { useLibrary } from './LibraryProvider';
import { usePlayer } from '../modules/player/PlayerProvider';
import { Artwork, Button, Dialog, useToast } from '../shared/ui';
import { parseLibrary } from '../shared/storage';
import { navigate } from '../shared/useRoute';
import type { Playlist, Track } from '../shared/types';

export function PlaylistForm({ playlist, onClose }: { playlist?: Playlist; onClose: () => void }) {
  const library = useLibrary();
  const [name, setName] = useState(playlist?.name || '');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const notify = useToast();
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    if (playlist) library.renamePlaylist(playlist.id, name);
    else {
      if (library.data.playlists.length >= 100) { notify('Bạn đã có 100 playlist.'); return; }
      library.createPlaylist(name);
    }
    notify(playlist ? 'Đã đổi tên playlist.' : 'Đã tạo playlist mới.');
    onClose();
  }
  return <Dialog title={playlist ? 'Quản lý playlist' : 'Tạo playlist'} onClose={onClose}>
    <form className="form" onSubmit={submit}><label htmlFor="playlist-name">Tên playlist</label><input id="playlist-name" className="input" value={name} onChange={event => setName(event.target.value)} placeholder="Đặt tên cho một tâm trạng…" maxLength={60} required autoFocus /><Button type="submit" disabled={!name.trim()}>{playlist ? 'Lưu tên mới' : 'Tạo playlist'}</Button></form>
    {playlist && <div className="delete-playlist">{confirmDelete ? <><p>Xóa “{playlist.name}”? Các bài hát yêu thích vẫn được giữ lại.</p><div><Button variant="secondary" onClick={() => setConfirmDelete(false)}>Giữ lại</Button><Button className="button--danger" onClick={() => { library.deletePlaylist(playlist.id); onClose(); navigate('library'); notify('Đã xóa playlist.'); }}>Xóa playlist</Button></div></>
      : <Button variant="ghost" className="danger" onClick={() => setConfirmDelete(true)}><Trash2 size={17} />Xóa playlist</Button>}</div>}
  </Dialog>;
}

export function TrackOptions({ track, playlistId, onClose, onCreate }: { track: Track; playlistId?: string; onClose: () => void; onCreate: () => void }) {
  const library = useLibrary();
  const player = usePlayer();
  const notify = useToast();
  const [adding, setAdding] = useState(false);
  const liked = library.data.favorites.some(item => item.id === track.id);
  return <Dialog title={adding ? 'Thêm vào playlist' : 'Bài hát'} onClose={onClose}>
    <div className="track-summary"><Artwork src={track.artwork} /><span><strong>{track.title}</strong><small>{track.artist}</small></span></div>
    {adding ? <div className="menu-list">{library.data.playlists.map(playlist => {
      const included = playlist.tracks.some(item => item.id === track.id);
      return <button key={playlist.id} disabled={included} onClick={() => { library.addToPlaylist(playlist.id, track); notify(`Đã thêm vào “${playlist.name}”.`); onClose(); }}><ListMusic size={20} /><span>{playlist.name}<small>{included ? 'Đã có bài này' : `${playlist.tracks.length} bài hát`}</small></span></button>;
    })}<button onClick={onCreate}><Plus size={20} />Tạo playlist mới</button></div>
      : <div className="menu-list"><button onClick={() => { library.toggleFavorite(track); onClose(); }}><Heart size={21} fill={liked ? 'currentColor' : 'none'} />{liked ? 'Bỏ khỏi yêu thích' : 'Thêm vào yêu thích'}</button><button onClick={() => setAdding(true)}><ListPlus size={21} />Thêm vào playlist</button><button onClick={() => { player.addToQueue(track); onClose(); }}><ListMusic size={21} />Thêm vào hàng chờ</button>{playlistId && <button className="danger" onClick={() => { library.removeFromPlaylist(playlistId, track.id); notify('Đã bỏ bài khỏi playlist.'); onClose(); }}><Trash2 size={20} />Bỏ khỏi playlist này</button>}</div>}
  </Dialog>;
}

export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const library = useLibrary();
  const notify = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [backup, setBackup] = useState<ReturnType<typeof parseLibrary> | null>(null);
  function download() {
    const url = URL.createObjectURL(new Blob([JSON.stringify(library.data, null, 2)], { type: 'application/json' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `may-thu-vien-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  return <Dialog title="Thư viện trên thiết bị" onClose={onClose}><p className="settings-description">Playlist và bài yêu thích được lưu trong trình duyệt này. Tải bản sao để giữ lại khi đổi máy hoặc xóa dữ liệu Safari.</p>
    <div className="menu-list"><button onClick={download}><Download size={20} />Tải bản sao thư viện</button><button onClick={() => input.current?.click()}><Upload size={20} />Khôi phục từ bản sao</button></div>
    <input hidden type="file" ref={input} accept="application/json,.json" onChange={async event => {
      const file = event.target.files?.[0];
      event.target.value = '';
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) { notify('Chọn file nhỏ hơn 5 MB nhé.'); return; }
      try { setBackup(parseLibrary(JSON.parse(await file.text()))); } catch (error) { notify(error instanceof Error ? error.message : 'Không đọc được file.'); }
    }} />
    {backup && <div className="restore-confirm"><p>Thay thư viện hiện tại bằng bản sao có {backup.playlists.length} playlist và {backup.favorites.length} bài yêu thích?</p><div><Button variant="secondary" onClick={() => setBackup(null)}>Hủy</Button><Button onClick={() => { library.restore(backup); setBackup(null); notify('Đã khôi phục thư viện.'); }}>Khôi phục</Button></div></div>}
  </Dialog>;
}
