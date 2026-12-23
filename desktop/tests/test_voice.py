import numpy as np
import pytest
import soundfile as sf

from may_cinema.core.voice import DEFAULT_VOICE, SingleVoiceNarrator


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
            return np.sin(np.arange(4800) * .04).astype(np.float32) * .3

    monkeypatch.setattr(vieneu, "Vieneu", lambda **_: FakeModel())
    narrator = SingleVoiceNarrator(lambda *_: None)
    assert DEFAULT_VOICE == "Ngọc Huyền" and not hasattr(narrator, "pitch_for")
    for i, text in enumerate(["Lời thoại nam", "Lời thoại nữ"]):
        path = tmp_path / f"{i}.wav"
        narrator.speak(text, path)
        assert sf.info(path).samplerate == 48000 and sf.info(path).frames > 0
    assert [voice for _, voice in calls] == [DEFAULT_VOICE, DEFAULT_VOICE]


@pytest.mark.parametrize('samples', [[], [0., 0.], [float('nan')], [[.1, .2]]])
def test_invalid_voice_output_is_rejected(tmp_path, samples):
    class BrokenModel:
        def infer(self, *_args, **_kwargs):
            return samples

    narrator = object.__new__(SingleVoiceNarrator)
    narrator.voice_name = DEFAULT_VOICE
    narrator.model = BrokenModel()
    with pytest.raises(RuntimeError):
        narrator.speak('Xin chào', tmp_path / 'invalid.wav')
    assert not (tmp_path / 'invalid.wav').exists()
