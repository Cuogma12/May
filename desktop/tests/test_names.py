import re

import pytest

from may_cinema.core.characters import FilmMemory
from may_cinema.core.context import ContextTranslator
from may_cinema.core.mt import HunyuanTranslationModel
from may_cinema.core.names import han_viet_name, protect_names, restore_names, seed_names
from may_cinema.core.subtitles import Cue, load_memory, save_project


@pytest.mark.parametrize(
    "source,target",
    [
        ("李忘忧", "Lý Vong Ưu"),
        ("李忘憂", "Lý Vong Ưu"),
        ("苏朝英", "Tô Triều Anh"),
        ("蘇朝英", "Tô Triều Anh"),
        ("李明", "Lý Minh"),
        ("欧阳明", "Âu Dương Minh"),
    ],
)
def test_reads_names_locally_with_simplified_and_traditional_forms(source, target):
    assert han_viet_name(source) == target


def test_discovery_does_not_transliterate_dialogue_or_titles_or_guess_unknown_characters():
    glossary = {}
    learned = seed_names(
        [
            "王爷",
            "王八蛋",
            "我是王爷",
            "何必如此",
            "白天",
            "李子",
            "我叫李明，我来晚了。",
            "苏朝英",
            "我是李忘忧",
            "李明今天回家",
            "李龘",
        ],
        glossary,
    )
    assert {"李明": "Lý Minh", "苏朝英": "Tô Triều Anh", "李忘忧": "Lý Vong Ưu"}.items() <= learned.items()
    assert not {"王爷", "王八蛋", "何必如此", "白天", "李子", "李明今天回家"} & glossary.keys()
    assert han_viet_name("李\u4dbf") is None


def test_discovery_skips_gaming_words_and_common_phrases():
    glossary = {}
    learned = seed_names(
        ["谢甲", "龙之骨", "谢谢你", "谢了", "白给", "羅不開揮", "我叫李明", "苏朝英"],
        glossary,
    )
    assert learned == {"李明": "Lý Minh", "苏朝英": "Tô Triều Anh"}


def test_existing_user_glossary_wins_and_limit_is_respected():
    glossary = {"李明": "Tên tôi chọn"}
    assert seed_names(["李明", "苏朝英"], glossary) == {"苏朝英": "Tô Triều Anh"}
    assert glossary["李明"] == "Tên tôi chọn"
    full = {f"term-{i}": "value" for i in range(100)}
    assert not seed_names(["李明"], full) and len(full) == 100


def test_repeated_overlapping_names_are_restored_without_cascading_replacement():
    source, mapping = protect_names("李明，李明宇叫李明。", {"李明": "Lý Minh", "李明宇": "Lý Minh Vũ"})
    assert len(mapping) == 3
    assert restore_names(source, mapping) == "Lý Minh，Lý Minh Vũ叫Lý Minh。"
    assert restore_names("Tôi là Lý Minh.", {"MAYNAME0X": "Lý Minh"}) == "Tôi là Lý Minh."


@pytest.mark.parametrize("output", ["Li Ming", "Tôi đây.", "MAYNAME0X MAYNAME0X", "MAYNAME1X"])
def test_model_cannot_silently_drop_duplicate_or_change_a_protected_name(output):
    with pytest.raises(ValueError):
        restore_names(output, {"MAYNAME0X": "Lý Minh"})


def test_a_direct_name_cannot_hide_a_missing_second_occurrence():
    with pytest.raises(ValueError):
        restore_names("Lý Minh", {"MAYNAME0X": "Lý Minh", "MAYNAME1X": "Lý Minh"})
    with pytest.raises(ValueError):
        restore_names("Lý Minh Vũ", {"MAYNAME0X": "Lý Minh", "MAYNAME1X": "Lý Minh Vũ"})


def test_names_are_seeded_before_first_batch_and_saved_for_resume(tmp_path):
    translator = object.__new__(ContextTranslator)
    seen = []

    def batch(payload, ids):
        seen.append(payload["glossary"].copy())
        return {i: {"text": "Lý Minh đã về.", "emotion": "neutral"} for i in ids}

    translator.batch = batch
    cues = [Cue(0, 1, "原文", "李明回来了"), Cue(2, 3, "原文", "我叫李明")]
    memory = FilmMemory()
    path = tmp_path / "project.may.json"
    translator.translate(
        cues,
        memory,
        lambda *_: None,
        lambda: save_project(path, tmp_path / "movie.mp4", 3, cues, memory),
        batch_size=1,
    )
    assert all(g["李明"] == "Lý Minh" for g in seen)
    assert load_memory(path).glossary["李明"] == "Lý Minh"


def test_actual_batch_protects_names_before_inference_and_never_learns_pinyin():
    prompts = []

    class Model:
        def tokenize(self, data, **_):
            prompts.append(data.decode())
            return [1]

        def __call__(self, *_a, **_k):
            # Only the current source follows this separator in the native prompt.
            source = prompts[-1].rsplit("\n\n", 1)[1]
            token = re.search(r"MAYNAME\d+X", source).group()
            return {"choices": [{"text": f"Tôi là {token}.", "finish_reason": "stop"}]}

    translator = object.__new__(HunyuanTranslationModel)
    translator.model = Model()
    result = translator.batch({"translate": [{"id": 0, "source": "我是李忘忧"}]}, [0])
    assert result[0]["text"] == "Tôi là Lý Vong Ưu."
    assert translator.last_terms == {"李忘忧": "Lý Vong Ưu"}
