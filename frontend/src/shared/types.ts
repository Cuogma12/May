export interface Track {
  id: string;
  title: string;
  artist: string;
  duration: number;
  artwork: string;
}

export interface Playlist {
  id: string;
  name: string;
  tracks: Track[];
  cover: number;
}

export interface Library {
  version: 1;
  playlists: Playlist[];
  favorites: Track[];
  recent: Track[];
}

export type Repeat = 'off' | 'all' | 'one';
export interface Playback {
  queue: Track[];
  index: number;
  position: number;
  shuffle: boolean;
  repeat: Repeat;
}

export const isTrack = (value: unknown): value is Track => {
  if (!value || typeof value !== 'object') return false;
  const track = value as Record<string, unknown>;
  return typeof track.id === 'string' && /^[\w-]{11}$/.test(track.id)
    && typeof track.title === 'string' && track.title.length <= 1000
    && typeof track.artist === 'string' && track.artist.length <= 500
    && typeof track.duration === 'number' && Number.isFinite(track.duration)
    && track.duration > 0 && track.duration <= 1800
    && typeof track.artwork === 'string'
    && track.artwork === `https://i.ytimg.com/vi/${track.id}/hqdefault.jpg`;
};
