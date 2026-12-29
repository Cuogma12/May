import numpy as np
import pytest
import soundfile as sf

from may_cinema.core.voice import DEFAULT_VOICE, SingleVoiceNarrator


def test_failed_translation_preserves_silence_without_synthesis(tmp_path):
    from may_cinema.core.translation import FAILED_TRANSLATION

    narrator = object.__new__(SingleVoiceNarrator)
    path = tmp_path / 'skipped.wav'
    narrator.speak(FAILED_TRANSLATION, path)
    samples, rate = sf.read(path)
    assert rate == 48000 and len(samples) > 0 and not np.any(samples)


def test_different_characters_share_preset_without_pitch_changes(tmp_path, monkeypatch):
    import vieneu

    calls = []

    class FakeModel:
        sample_rate = 48000

        def get_preset_voice(self, name):
            assert name == "Ngọc Huyền"
            return {}

        def infer(self, text, voice):
            calls.append((text, voice))
            return np.sin(np.arange(4800) * 0.04).astype(np.float32) * 0.3

    monkeypatch.setattr(vieneu, "Vieneu", lambda **_: FakeModel())
    narrator = SingleVoiceNarrator(lambda *_: None)
    assert DEFAULT_VOICE == "Ngọc Huyền" and not hasattr(narrator, "pitch_for")
    for i, text in enumerate(["Lời thoại nam", "Lời thoại nữ"]):
        path = tmp_path / f"{i}.wav"
        narrator.speak(text, path)
        assert sf.info(path).samplerate == 48000 and sf.info(path).frames > 0
    assert [voice for _, voice in calls] == [DEFAULT_VOICE, DEFAULT_VOICE]


@pytest.mark.parametrize("samples", [[], [0.0, 0.0], [float("nan")], [[0.1, 0.2]]])
def test_invalid_voice_output_is_rejected(tmp_path, samples):
    class BrokenModel:
        def infer(self, *_args, **_kwargs):
            return samples

    narrator = object.__new__(SingleVoiceNarrator)
    narrator.voice_name = DEFAULT_VOICE
    narrator.model = BrokenModel()
    with pytest.raises(RuntimeError):
        narrator.speak("Xin chào", tmp_path / "invalid.wav")
    assert not (tmp_path / "invalid.wav").exists()


def test_untranslated_chinese_is_rejected_before_synthesis(tmp_path):
    class Model:
        def infer(self, *_args, **_kwargs):
            pytest.fail("Chinese must be repaired before sending to the Vietnamese voice")

    narrator = object.__new__(SingleVoiceNarrator)
    narrator.voice_name, narrator.model = DEFAULT_VOICE, Model()
    with pytest.raises(ValueError, match="chưa dịch"):
        narrator.speak("李家晓郎昨日就被隔出宗室", tmp_path / "invalid.wav")


def test_transient_empty_audio_retries_same_voice(tmp_path):
    calls = []

    class Model:
        sample_rate = 48000

        def infer(self, text, voice):
            calls.append(voice)
            return [] if len(calls) == 1 else np.ones(4800, dtype=np.float32) * 0.3

    narrator = object.__new__(SingleVoiceNarrator)
    narrator.voice_name, narrator.model = DEFAULT_VOICE, Model()
    path = tmp_path / "retry.wav"
    narrator.speak("Xin chào", path)
    assert calls == [DEFAULT_VOICE, DEFAULT_VOICE] and sf.info(path).frames > 0
