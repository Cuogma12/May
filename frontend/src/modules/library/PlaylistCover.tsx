import { Heart, Music2 } from 'lucide-react';
import type { Playlist } from '../../shared/types';
import { Artwork } from '../../shared/ui';

export function PlaylistCover({ playlist, favorite = false }: { playlist?: Playlist; favorite?: boolean }) {
  if (favorite) return <div className="playlist-cover playlist-cover--favorites"><Heart fill="currentColor" size={36} strokeWidth={1.4} /></div>;
  const tracks = playlist?.tracks || [];
  const cover = playlist?.cover || 0;
  return <div className={`playlist-cover playlist-cover--${cover}`}>
    {tracks.length >= 4 ? <div className="playlist-cover__collage">{tracks.slice(0, 4).map(track => <Artwork key={track.id} src={track.artwork} />)}</div>
      : tracks.length ? <Artwork src={tracks[0].artwork} />
      : <><img src={`/artwork/cover-${cover}.jpg`} alt="" loading="lazy" onError={event => { event.currentTarget.style.display = 'none'; }} /><span className="playlist-cover__symbol"><Music2 size={34} strokeWidth={1.4} /></span></>}
  </div>;
}
