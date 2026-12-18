import type { Playback } from '../../shared/types';

export function nextIndex(playback: Playback, automatic = false, random = Math.random): number | null {
  const count = playback.queue.length;
  if (!count) return null;
  if (automatic && playback.repeat === 'one') return playback.index;
  if (playback.shuffle && count > 1) {
    const other = Math.floor(random() * (count - 1));
    return other >= playback.index ? other + 1 : other;
  }
  if (playback.index + 1 < count) return playback.index + 1;
  return playback.repeat === 'all' ? 0 : null;
}

export function removeQueueTrack(playback: Playback, index: number): Playback {
  // The active item is removed by changing tracks explicitly, never implicitly.
  if (index === playback.index) return playback;
  return { ...playback, queue: playback.queue.filter((_, i) => i !== index), index: index < playback.index ? playback.index - 1 : playback.index };
}
