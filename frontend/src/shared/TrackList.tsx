import { MoreHorizontal, Pause, Play } from 'lucide-react';
import type { Track } from './types';
import { Artwork, IconButton } from './ui';
import { timeLabel } from './format';

export function TrackList({ tracks, onOptions, onPlay, onToggle, currentId, playing }: {
  tracks: Track[];
  onOptions: (track: Track) => void;
  onPlay: (index: number) => void;
  onToggle: () => void;
  currentId?: string;
  playing: boolean;
}) {
  return <ul className="track-list">{tracks.map((track, index) => {
    const active = currentId === track.id;
    return <li key={`${track.id}-${index}`} className={`track-row ${active ? 'track-row--active' : ''}`}>
      <button className="track-row__main" onClick={() => active ? onToggle() : onPlay(index)} aria-label={`${active && playing ? 'Tạm dừng' : 'Phát'} ${track.title}`}>
        <span className="track-row__art"><Artwork src={track.artwork} /><span className={`track-row__play ${active ? 'track-row__play--active' : ''}`}>{active && playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}</span></span>
        <span className="track-row__text"><span className="track-row__title">{track.title}</span><span className="track-row__artist">{track.artist}</span></span>
        <span className="track-row__duration">{timeLabel(track.duration)}</span>
      </button>
      <IconButton label={`Tùy chọn ${track.title}`} onClick={() => onOptions(track)}><MoreHorizontal size={21} /></IconButton>
    </li>;
  })}</ul>;
}
