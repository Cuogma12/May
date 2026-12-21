import math

import pytest

from may_cinema.core.subtitles import (
    Cue,
    load_project,
    parse_srt,
    save_project,
    srt_text,
    timestamp,
    validate_cues,
)


def test_unicode_bom_crlf_and_multiline_roundtrip():
    cues = [Cue(0.125, 2.8, "Xin chào!\nBạn khỏe không?"), Cue(3600, 3601.001, "Một giờ sau…")]
    encoded = "\ufeff" + srt_text(cues).replace("\n", "\r\n")
    assert parse_srt(encoded) == cues
    assert timestamp(59.9996) == "00:01:00,000"


@pytest.mark.parametrize(
    "cue", [Cue(-1, 2, "a"), Cue(1, 1, "a"), Cue(0, math.nan, "a"), Cue(0, math.inf, "a"), Cue(0, 1, " ")]
)
def test_invalid_cues_rejected(cue):
    with pytest.raises(ValueError):
        validate_cues([cue])


def test_out_of_order_cues_rejected():
    with pytest.raises(ValueError, match="sắp"):
        validate_cues([Cue(3, 4, "a"), Cue(1, 2, "b")])


@pytest.mark.parametrize("text", ["", "hello", "1\n00:90:00,000 --> 00:90:01,000\nhello"])
def test_malformed_import_rejected(text):
    with pytest.raises(ValueError):
        parse_srt(text)


def test_project_preserves_source_and_unicode(tmp_path):
    source = tmp_path / "Phim tiếng Việt.mp4"
    path = tmp_path / "project.may.json"
    cues = [Cue(0, 2, "Chào bạn", "Hello")]
    save_project(path, source, 2, cues)
    loaded_source, duration, loaded_cues = load_project(path)
    assert loaded_source == source.resolve()
    assert duration == 2
    assert loaded_cues == cues
