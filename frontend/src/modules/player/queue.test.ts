import { describe, expect, it } from 'vitest';
import { nextIndex, removeQueueTrack } from './queue';
import { timeLabel } from '../../shared/format';
import { emptyLibrary, parseLibrary } from '../../shared/storage';
import type { Playback, Track } from '../../shared/types';

const tracks: Track[] = ['aaaaaaaaaaa', 'bbbbbbbbbbb', 'ccccccccccc'].map(id => ({ id, title: id, artist: 'Nghệ sĩ', duration: 120, artwork: `https://i.ytimg.com/vi/${id}/hqdefault.jpg` }));
const playback: Playback = { queue: tracks, index: 2, position: 0, repeat: 'off', shuffle: false };

describe('playback queue', () => {
  it('stops at the end unless repeat-all is on', () => {
    expect(nextIndex(playback, true)).toBeNull();
    expect(nextIndex({ ...playback, repeat: 'all' }, true)).toBe(0);
  });
  it('repeat-one applies to automatic transitions, while next skips forward', () => {
    expect(nextIndex({ ...playback, index: 0, repeat: 'one' }, true)).toBe(0);
    expect(nextIndex({ ...playback, index: 0, repeat: 'one' })).toBe(1);
  });
  it('shuffle never immediately repeats the current item when alternatives exist', () => {
    for (const index of [0, 1, 2]) {
      for (const value of [0, .3, .7, .999]) {
        const result = nextIndex({ ...playback, index, shuffle: true }, true, () => value);
        expect(result).not.toBe(index);
        expect(result).toBeGreaterThanOrEqual(0);
        expect(result).toBeLessThan(3);
      }
    }
  });
  it('removing an earlier queued item keeps the same active track', () => {
    const result = removeQueueTrack(playback, 0);
    expect(result.queue[result.index].id).toBe('ccccccccccc');
    expect(removeQueueTrack(playback, 2)).toEqual(playback);
  });
});

describe('library backup', () => {
  it('restores Unicode names and rejects unknown versions or unsafe artwork URLs', () => {
    const data = emptyLibrary();
    data.favorites = [tracks[0]];
    expect(parseLibrary(JSON.parse(JSON.stringify(data)))).toEqual(data);
    expect(() => parseLibrary({ ...data, version: 2 })).toThrow();
    expect(() => parseLibrary({ ...data, favorites: [{ ...tracks[0], artwork: 'javascript:alert(1)' }] })).toThrow();
  });
  it('rejects duplicate playlist identities and malformed collections', () => {
    const data = emptyLibrary();
    expect(() => parseLibrary({ ...data, playlists: [data.playlists[0], data.playlists[0]] })).toThrow();
    expect(() => parseLibrary({ ...data, playlists: [null] })).toThrow();
  });
});

it('formats media times without displaying NaN or negative seconds', () => {
  expect(timeLabel(NaN)).toBe('0:00');
  expect(timeLabel(-4)).toBe('0:00');
  expect(timeLabel(123.9)).toBe('2:03');
});
