import json
from pathlib import Path

import pytest

from may_cinema import series
from may_cinema.core import douyin
from may_cinema.core.media import Cancelled


def test_share_text_and_markdown_deduplicate_keep_input_order():
    assert douyin.parse_links(
        '分享 https://v.douyin.com/abc/ 。 [tập](https://www.douyin.com/video/123?foo=x) '
        'https://www.douyin.com/video/123 https://www.douyin.com/user/name?modal_id=456'
    ) == ['https://v.douyin.com/abc/', 'https://www.douyin.com/video/123',
          'https://www.douyin.com/video/456']


@pytest.mark.parametrize('url', ['https://www.douyin.com/user/name', 'https://www.douyin.com/search/a',
                                 'https://douyin.com.evil.test/video/12', 'not a url',
                                 'https://www.douyin.com/'])
def test_reject_channels_and_non_douyin_urls(url):
    with pytest.raises(ValueError):
        douyin.parse_links(url)


def test_discover_preserves_finite_playlist_order_and_refuses_missing_episodes(monkeypatch):
    import yt_dlp

    playlist = {'_type': 'playlist', 'playlist_count': 3, 'entries': [
        {'id': '222', 'title': 'Tập 1'}, {'id': '111', 'title': 'Tập 2'}, {'id': '222', 'title': 'Trùng'}]}

    class FakeYDL:
        def __init__(self, options):
            assert not options.get('ignoreerrors')

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, *args, **kwargs):
            assert kwargs['download'] is False
            return playlist

    monkeypatch.setattr(yt_dlp, 'YoutubeDL', FakeYDL)
    assert [e['id'] for e in douyin.discover(['https://v.douyin.com/example'], '', lambda *_: None)] == [
        '222', '111']
    playlist['playlist_count'] = 4
    with pytest.raises(ValueError, match='Chưa đọc đủ'):
        douyin.discover(['https://v.douyin.com/example'], '', lambda *_: None)


def test_discovery_masks_remote_errors_and_does_not_claim_empty_success(monkeypatch):
    import yt_dlp
    from yt_dlp.utils import DownloadError

    class FakeYDL:
        def __init__(self, *_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, *args, **kwargs):
            raise DownloadError('Fresh cookies needed; private signed URL secret')

    monkeypatch.setattr(yt_dlp, 'YoutubeDL', FakeYDL)
    with pytest.raises(RuntimeError, match='Douyin') as error:
        douyin.discover(['https://www.douyin.com/video/123'], '', lambda *_: None)
    assert 'secret' not in str(error.value)


def fake_pipeline(monkeypatch, fail):
    downloads, processed = [], []

    def download(episode, folder, *_):
        downloads.append(episode['id'])
        folder.mkdir(parents=True)
        source = folder / 'source.mp4'
        source.write_bytes(b'fixture original')
        return source

    def generate(config, report, emit):
        output = Path(config['output'])
        processed.append(output.name)
        assert config['auto_export']
        if output.name in fail:
            raise RuntimeError('fixture translation failure')
        target = output / 'result.mp4'
        target.write_bytes(b'fixture result')
        emit({'event': 'exported', 'path': str(target)})

    monkeypatch.setattr(series, 'download_episode', download)
    monkeypatch.setattr(series, 'generate', generate)
    monkeypatch.setattr(series, 'probe', lambda _: {'has_video': True, 'has_audio': True})
    return downloads, processed


def test_batch_partial_failure_resume_skips_finished_and_reuses_download(tmp_path, monkeypatch):
    downloads, processed = fake_pipeline(monkeypatch, {'Tap-002'})
    events = []
    config = {'output': str(tmp_path), 'settings': {'language': 'zh'},
              'episodes': [{'id': str(i), 'title': str(i), 'url': f'https://www.douyin.com/video/{i}'}
                           for i in (1, 2, 3)]}
    with pytest.raises(RuntimeError, match='2/3'):
        series.run_series(config, lambda *_: None, events.append)
    queue = Path(events[0]['queue'])
    data = json.loads(queue.read_text(encoding='utf-8'))
    assert data['status'] == 'partial'
    assert [ep['status'] for ep in data['episodes']] == ['completed', 'failed', 'completed']
    kept = Path(data['episodes'][0]['result'])
    before = kept.stat().st_mtime_ns
    fake_pipeline(monkeypatch, set())
    series.run_series({'queue': str(queue)}, lambda *_: None, events.append)
    assert json.loads(queue.read_text(encoding='utf-8'))['status'] == 'completed'
    assert kept.stat().st_mtime_ns == before
    assert downloads == ['1', '2', '3'] and processed == ['Tap-001', 'Tap-002', 'Tap-003']


def test_cancel_saves_interrupted_state_and_preserves_download(tmp_path, monkeypatch):
    fake_pipeline(monkeypatch, set())

    def cancel(*_):
        raise Cancelled()

    monkeypatch.setattr(series, 'generate', cancel)
    events = []
    with pytest.raises(Cancelled):
        series.run_series({'output': str(tmp_path), 'settings': {}, 'episodes': [{'id': '1'}]},
                          lambda *_: None, events.append)
    data = json.loads(Path(events[0]['queue']).read_text(encoding='utf-8'))
    assert data['status'] == 'interrupted'
    assert data['episodes'][0]['status'] == 'interrupted'
    assert Path(data['episodes'][0]['source']).is_file()


def test_missing_export_never_marked_complete(tmp_path, monkeypatch):
    fake_pipeline(monkeypatch, set())
    monkeypatch.setattr(series, 'generate', lambda *_: None)
    events = []
    with pytest.raises(RuntimeError, match='0/1'):
        series.run_series({'output': str(tmp_path), 'settings': {}, 'episodes': [{'id': '1'}]},
                          lambda *_: None, events.append)
    assert events[-1]['event'] == 'series_summary' and events[-1]['failed'] == 1
