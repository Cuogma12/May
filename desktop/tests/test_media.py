import math
import shutil
import struct
import wave
from pathlib import Path

import pytest

from may_cinema.core.media import export_video, probe, run, tempo_filters
from may_cinema.core.subtitles import Cue, srt_text
from may_cinema.pipeline import assemble_narration, audio_chunks, create_workspace

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")


def tone(path: Path, duration=0.35, rate=22050):
    samples = [int(5000 * math.sin(2 * math.pi * 330 * i / rate)) for i in range(round(rate * duration))]
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        output.writeframes(struct.pack(f"<{len(samples)}h", *samples))


@pytest.fixture
def film(tmp_path):
    path = tmp_path / "Phim có dấu & khoảng trắng.mp4"
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=navy:s=320x180:r=12:d=3",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=200:duration=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        timeout=30,
    )
    return path


@pytest.mark.parametrize("burn", [True, False])
def test_export_real_video_with_narration_and_unicode_paths(tmp_path, film, burn):
    subtitles = tmp_path / "vietsub.srt"
    subtitles.write_text(srt_text([Cue(0.3, 2, "Chào thế giới!")]), encoding="utf-8")
    narration = tmp_path / "voice.wav"
    tone(narration, duration=3)
    target = tmp_path / f"Kết quả {burn}.mp4"
    export_video(film, subtitles, target, narration, 0.18, burn)
    info = probe(target)
    assert info["has_video"] and info["has_audio"]
    assert abs(info["duration"] - 3) < 0.2
    assert not list(tmp_path.glob("*.partial.mp4"))
    assert film.is_file()


def test_export_will_not_overwrite_input_or_existing_file(tmp_path, film):
    subtitles = tmp_path / "vietsub.srt"
    subtitles.write_text(srt_text([Cue(0, 1, "Xin chào")]), encoding="utf-8")
    before = film.read_bytes()
    with pytest.raises(ValueError, match="tồn tại"):
        export_video(film, subtitles, film, None, 1, False)
    assert film.read_bytes() == before


def test_narration_fits_long_speech_preserves_gaps_and_duration(tmp_path):
    class SlowNarrator:
        def speak(self, text, path):
            tone(path, duration=1.5)

    target = tmp_path / "narration.wav"
    assemble_narration([Cue(0.5, 1, "Một"), Cue(2, 2.5, "Hai")], 3, target, SlowNarrator(), lambda *_: None)
    with wave.open(str(target), "rb") as output:
        assert output.getnframes() == 3 * 22050
        frames = output.readframes(output.getnframes())
    data = struct.unpack(f"<{len(frames) // 2}h", frames)
    assert max(abs(x) for x in data[:10000]) == 0
    assert max(abs(x) for x in data[12000:20000]) > 100
    assert max(abs(x) for x in data[25000:40000]) == 0
    assert not target.with_suffix(".partial.wav").exists()


def test_failed_narration_does_not_publish_partial_audio(tmp_path):
    class BrokenNarrator:
        def speak(self, text, path):
            raise RuntimeError("fixture error")

    target = tmp_path / "narration.wav"
    with pytest.raises(RuntimeError, match="fixture error"):
        assemble_narration([Cue(0, 1, "a")], 2, target, BrokenNarrator(), lambda *_: None)
    assert not target.exists()
    assert not target.with_suffix(".partial.wav").exists()


def test_automatic_narration_borrows_silence_without_overlapping_next_cue(tmp_path):
    class Narrator:
        def speak(self, text, path):
            tone(path, duration=1.2)

    target = tmp_path / "voice.wav"
    warnings = []
    assemble_narration(
        [Cue(0.5, 1, "a"), Cue(2, 2.5, "b")],
        3,
        target,
        Narrator(),
        lambda *_: None,
        warnings,
        borrow_gaps=True,
    )
    assert not warnings
    with wave.open(str(target), "rb") as audio:
        frames = audio.readframes(audio.getnframes())
    data = struct.unpack(f"<{len(frames) // 2}h", frames)
    assert max(abs(x) for x in data[int(1.2 * 22050) : int(1.5 * 22050)]) > 100
    assert max(abs(x) for x in data[int(1.81 * 22050) : int(1.99 * 22050)]) == 0


def test_tempo_chain_and_workspace_collision(tmp_path):
    factors = [float(part.split("=")[1]) for part in tempo_filters(8).split(",")]
    assert math.prod(factors) == 8
    assert all(0.5 <= f <= 2 for f in factors)
    a = create_workspace(tmp_path, Path("same.mp4"))
    b = create_workspace(tmp_path, Path("same.mp4"))
    assert a != b and a.is_dir() and b.is_dir()


def test_whisper_audio_decoder_compatible_with_locked_pyav(tmp_path):
    from faster_whisper.audio import decode_audio

    path = tmp_path / "fixture.wav"
    tone(path, duration=0.5)
    decoded = decode_audio(str(path), sampling_rate=16000)
    assert abs(len(decoded) - 8000) < 10


def test_chunked_audio_covers_timeline_with_bounded_memory_and_context(tmp_path):
    source = tmp_path / "source.wav"
    tone(source, duration=7, rate=16000)
    regions = []
    for path, offset, first, last, duration in audio_chunks(source, tmp_path / "chunk.wav", seconds=3):
        with wave.open(str(path), "rb") as chunk:
            assert chunk.getnframes() / chunk.getframerate() <= 5
        assert duration == 7
        regions.append((offset, first, last))
    assert regions == [(0, 0, 3), (2, 3, 6), (5, 6, 7)]
