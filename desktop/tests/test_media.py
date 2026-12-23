import math
import shutil
import struct
import wave
from pathlib import Path

import pytest

from may_cinema.core.media import (
    cleanup_filters,
    default_cleanup,
    export_video,
    probe,
    run,
    tempo_filters,
    video_encoding_args,
)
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


@pytest.mark.parametrize("burn", [True, False])
def test_export_masks_logo_and_draws_vietsub_over_subtitle_band(tmp_path, film, burn):
    import av
    import numpy as np

    source = tmp_path / "logo.mp4"
    run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(film),
        "-vf", "drawbox=x=240:y=0:w=80:h=36:color=white:t=fill",
        "-c:v", "libx264", "-c:a", "copy", str(source),
    ])
    subtitles = tmp_path / "vietsub.srt"
    subtitles.write_text(srt_text([Cue(0, 3, "Xin chào!")]), encoding="utf-8")
    target = tmp_path / "masked.mp4"
    cleanup = {"logos": [{"x": 75, "y": 0, "width": 25, "height": 20}]}
    if burn:
        cleanup["subtitle_band"] = {"height": 30, "bottom": 0}
    export_video(source, subtitles, target, None, 1, burn, cleanup=cleanup)
    with av.open(str(source)) as container:
        original = next(container.decode(video=0)).to_ndarray(format="rgb24")
    with av.open(str(target)) as container:
        result = next(container.decode(video=0)).to_ndarray(format="rgb24")
    assert original[15, 270].min() > 230
    assert result[15, 270].max() < 20
    assert result[50, 20, 2] > 80  # Unmasked scene remains blue.
    if burn:
        assert result[160, 10].max() < 20
        assert np.count_nonzero(result[130:175, 80:240].min(axis=2) > 180) > 10
    assert source.is_file() and not list(tmp_path.glob("*.partial.mp4"))


@pytest.mark.parametrize("cleanup,burn", [
    ({"subtitle_band": {"height": 22, "bottom": 0}}, False),
    ({"subtitle_band": {"height": 40, "bottom": 80}}, True),
    ({"logos": [{"x": 90, "y": 0, "width": 20, "height": 10}]}, True),
    ({"logos": [{"x": float("nan"), "y": 0, "width": 20, "height": 10}]}, True),
])
def test_invalid_cleanup_rejected(cleanup, burn):
    with pytest.raises(ValueError):
        cleanup_filters(cleanup, burn)


@pytest.mark.parametrize("x,y", [(10, 10), (260, 10), (10, 140), (260, 140)])
def test_delogo_restores_flat_background_in_each_corner(tmp_path, film, x, y):
    import av

    source = tmp_path / "corner-logo.mp4"
    run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(film),
        "-vf", f"drawbox=x={x}:y={y}:w=40:h=20:color=white:t=fill",
        "-c:v", "libx264", "-c:a", "copy", str(source),
    ])
    subtitles = tmp_path / "vietsub.srt"
    subtitles.write_text(srt_text([Cue(0, 3, "Xin chào")]), encoding="utf-8")
    cleanup = {
        "logo_mode": "delogo",
        "logos": [{"x": (x - 5) / 320 * 100, "y": (y - 5) / 180 * 100,
                   "width": 50 / 320 * 100, "height": 30 / 180 * 100}],
    }
    target = tmp_path / "removed.mp4"
    export_video(source, subtitles, target, None, 1, False, cleanup=cleanup)
    with av.open(str(target)) as container:
        frame = next(container.decode(video=0)).to_ndarray(format="rgb24")
    pixel = frame[y + 10, x + 20]
    assert pixel[0] < 20 and pixel[1] < 20 and 90 < pixel[2] < 160
    assert frame[70, 150, 2] > 90


def test_delogo_clamps_selection_at_frame_edges():
    filters = cleanup_filters(
        {"logo_mode": "delogo", "logos": [{"x": 0, "y": 0, "width": 100, "height": 100}]},
        False, 320, 180,
    )
    assert filters == ["delogo=x=1:y=1:w=318:h=178:show=0"]


def test_export_blurs_only_subtitle_band_adds_brand_and_preserves_resolution(tmp_path, film):
    import av
    import numpy as np

    source = tmp_path / "detailed.mp4"
    run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(film), "-vf",
         "drawgrid=w=6:h=6:t=2:c=white", "-c:v", "libx264", "-crf", "10", "-c:a", "copy", str(source)])
    subs = tmp_path / "vietsub.srt"
    subs.write_text(srt_text([Cue(0, 3, "Xin chào")]), encoding="utf-8")
    cleanup = default_cleanup()
    cleanup["subtitle_band"] = {"height": 30, "bottom": 0, "mode": "blur"}
    target = tmp_path / "blur-brand.mp4"
    export_video(source, subs, target, None, .18, True, cleanup, video_bitrate_mbps=2)
    with av.open(str(source)) as container:
        before = next(container.decode(video=0)).to_ndarray(format="rgb24")
    with av.open(str(target)) as container:
        after = next(container.decode(video=0)).to_ndarray(format="rgb24")
    assert before.shape == after.shape == (180, 320, 3)
    # Far left of the subtitle band: high frequency grid becomes a blur, not solid black.
    assert after[145:175, 5:55].std() < before[145:175, 5:55].std() * .7
    assert after[145:175, 5:55].mean() > 30
    text_y, _ = np.where(after[130:175, 80:240].min(axis=2) > 220)
    assert len(text_y) > 10 and abs(float(text_y.mean()) + 130 - 153) < 5
    # Main scene outside the band/brand stays close to the original detail.
    assert np.abs(before[30:100, 10:180].astype(float) - after[30:100, 10:180]).mean() < 10
    assert np.abs(before[4:40, 265:310].astype(float) - after[4:40, 265:310]).mean() > 10


@pytest.mark.parametrize("rate", [0, -1, float('nan'), float('inf'), 81, True])
def test_invalid_bitrate_is_rejected(rate):
    with pytest.raises(ValueError, match="Bitrate"):
        video_encoding_args(rate)


def test_bitrate_mode_uses_target_and_buffer_instead_of_crf():
    assert video_encoding_args()[-2:] == ["-crf", "18"]
    args = video_encoding_args(6)
    assert args[args.index("-b:v") + 1] == "6M"
    assert args[args.index("-maxrate") + 1] == "9M"
    assert args[args.index("-bufsize") + 1] == "18M"
    assert "-crf" not in args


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
