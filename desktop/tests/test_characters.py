import json
from types import SimpleNamespace

import numpy as np
import pytest

from may_cinema.core.characters import FilmMemory, glossary_from_text
from may_cinema.core.context import (
    ContextTranslator,
    apply_glossary,
    context_payload,
    grounded_emotion,
    validate_response,
)
from may_cinema.core.speakers import cluster_by_quality, cluster_speakers
from may_cinema.core.subtitles import Cue, load_memory, load_project, save_project
from may_cinema.pipeline import sentence_parts


def test_speaker_clusters_remember_recurring_voices_without_forcing_unknowns():
    vectors = [
        np.array([1.0, 0, 0]),
        np.array([0.0, 1, 0]),
        np.array([0.97, 0.03, 0]),
        np.array([0.0, 0.97, 0.03]),
        None,
        np.array([0.0, 0, 1.0]),
    ]
    labels = cluster_speakers(vectors, max_speakers=2)
    assert [label for label, _ in labels] == [
        "speaker_1",
        "speaker_2",
        "speaker_1",
        "speaker_2",
        "unknown",
        "unknown",
    ]


def test_invalid_embeddings_are_unknown():
    assert cluster_speakers([np.zeros(3), np.array([np.nan, 0, 0])]) == [("unknown", 0), ("unknown", 0)]


def test_short_interjections_use_long_utterance_profiles_not_new_characters():
    vectors = [np.array([0.70, 0.71]), np.array([1.0, 0]), np.array([0, 1.0]), np.array([0.65, 0.76])]
    vectors = [v / np.linalg.norm(v) for v in vectors]
    labels = cluster_by_quality(vectors, [0.7, 3, 2, 0.8])
    assert [key for key, _ in labels] == ["speaker_1", "speaker_2", "speaker_1", "speaker_1"]
    assert len(set(key for key, _ in labels)) == 2


def test_emotion_is_neutral_without_textual_evidence():
    assert grounded_emotion("I am ready to go.", "angry") == "neutral"
    assert grounded_emotion("Thank you.", "sad") == "neutral"
    assert grounded_emotion("How dare you!", "angry") == "angry"


def test_automatic_voices_use_tone_complete_model_presets():
    memory = FilmMemory()
    a, b = memory.ensure("speaker_1"), memory.ensure("speaker_2")
    assert a.voice.startswith("preset:") and b.voice.startswith("preset:")
    assert a.voice != b.voice


def test_legacy_project_migrates_and_new_profiles_survive_reload(tmp_path):
    path = tmp_path / "project.may.json"
    source = tmp_path / "film.mp4"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "video": str(source),
                "duration": 3,
                "cues": [{"start": 0, "end": 2, "text": "Xin chào", "source": "Hello"}],
            }
        ),
        encoding="utf-8",
    )
    video, duration, cues = load_project(path)
    assert cues[0].speaker == "speaker_1" and cues[0].emotion == "neutral"
    memory = load_memory(path)
    character = memory.ensure("speaker_1")
    character.name, character.voice, character.notes = "Lan", "vivos:22", "Xưng em, gọi Minh là anh"
    memory.scene_memory = "Hai anh em chuẩn bị đi xa."
    cues[0].emotion = "sad"
    save_project(path, video, duration, cues, memory)
    assert load_memory(path).to_dict() == memory.to_dict()
    assert load_project(path)[2][0].emotion == "sad"


def test_glossary_replaces_whole_names_once_and_preserves_literals():
    assert glossary_from_text("John = Giôn\nACME = ACME") == {"John": "Giôn", "ACME": "ACME"}
    assert (
        apply_glossary("John met Johnson and A.", {"John": "Giôn", "A": "B", "B": "C"})
        == "Giôn met Johnson and B."
    )
    with pytest.raises(ValueError):
        glossary_from_text("invalid row")


def test_context_contains_character_memory_history_and_lookahead():
    memory = FilmMemory(relationships="Hai anh em", scene_memory="Đang ở nhà")
    memory.ensure("speaker_1").notes = "Xưng anh"
    cues = [Cue(i, i + 1, f"Việt {i}", f"English {i}") for i in range(6)]
    payload = context_payload(cues, 2, 4, memory)
    assert payload["previous_dialogue"][-1]["vietnamese"] == "Việt 1"
    assert payload["next_dialogue"][0]["source"] == "English 4"
    assert [line["id"] for line in payload["translate"]] == [2, 3]
    assert payload["characters"][0]["notes"] == "Xưng anh"
    assert payload["story_so_far"] == "Đang ở nhà"


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"translations": []},
        {"translations": [{"id": 4, "text": "a"}]},
        {"translations": [{"id": 0, "text": "a"}, {"id": 0, "text": "b"}]},
        {"translations": [{"id": 0, "text": ""}]},
        {"translations": [{"id": 0, "text": "a", "emotion": "invalid"}]},
    ],
)
def test_bad_ai_results_are_rejected_without_changing_timing(value):
    with pytest.raises(ValueError):
        validate_response(value, [0])


def test_context_failure_never_marks_untranslated_dialogue_complete():
    translator = object.__new__(ContextTranslator)
    calls = []

    def batch(payload, ids):
        calls.append(ids)
        if ids[0] == 0:
            raise ValueError("invalid fixture JSON")
        return {index: {"text": "Bản theo ngữ cảnh", "emotion": "sad"} for index in ids}

    translator.batch = batch
    cues = [Cue(i, i + 1, "Bản dự phòng", "Source") for i in range(5)]
    warnings, checkpoints = [], []
    with pytest.raises(ValueError, match="checkpoint"):
        translator.translate(
            cues, FilmMemory(), lambda *_: None, lambda: checkpoints.append(True), warnings, batch_size=4
        )
    assert calls == [[0, 1, 2, 3], [0, 1, 2, 3]]
    assert cues[0].text == "Bản dự phòng" and cues[4].text == "Bản dự phòng"
    assert cues[4].emotion == "neutral" and cues[4].start == 4
    assert translator.completed_cues == 0 and not checkpoints


def test_sentence_splitting_uses_word_timestamps_not_proportional_guessing():
    segment = SimpleNamespace(
        start=0,
        end=5,
        text="Hello. Go now!",
        words=[
            SimpleNamespace(start=0.2, end=1.1, word="Hello."),
            SimpleNamespace(start=2.4, end=2.8, word=" Go"),
            SimpleNamespace(start=2.8, end=3.5, word=" now!"),
        ],
    )
    assert sentence_parts(segment) == [(0.2, 1.1, "Hello."), (2.4, 3.5, " Go now!")]
