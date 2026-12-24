import pytest

from may_cinema.core.mt import HunyuanTranslationModel, translation_prompt


def test_native_prompt_keeps_unicode_source_and_separates_context():
    prompt = translation_prompt(
        "王爷，您回来了。",
        [{"source": "李明", "vietnamese": "Lý Minh"}],
        [{"source": "别走。"}],
        {"王爷": "vương gia"},
    )
    assert "王爷，您回来了。" in prompt and "Lý Minh" in prompt and "vương gia" in prompt
    assert "<｜hy_User｜>" in prompt and prompt.endswith("<｜hy_Assistant｜>")
    assert prompt.encode("utf-8").decode("utf-8") == prompt


def test_translation_model_preserves_ids_and_carries_terms_between_lines():
    prompts = []

    class Model:
        def tokenize(self, data, **kwargs):
            assert kwargs == {"add_bos": False, "special": True}
            prompts.append(data.decode("utf-8"))
            return [1]

        def __call__(self, *_a, **_k):
            return {
                "choices": [
                    {"text": "Lý Minh" if len(prompts) == 1 else "Vương gia đã về.", "finish_reason": "stop"}
                ]
            }

    translator = object.__new__(HunyuanTranslationModel)
    translator.model = Model()
    result = translator.batch(
        {"translate": [{"id": 4, "source": "李明"}, {"id": 5, "source": "王爷回来了"}]}, [4, 5]
    )
    assert set(result) == {4, 5}
    assert "Lý Minh" in prompts[1] and translator.last_terms == {"李明": "Lý Minh"}


@pytest.mark.parametrize("text,reason", [("I do not know", "stop"), ("原文", "stop"), ("Bản dịch", "length")])
def test_translation_model_rejects_leaked_or_truncated_output(text, reason):
    class Model:
        def tokenize(self, *_a, **_k):
            return [1]

        def __call__(self, *_a, **_k):
            return {"choices": [{"text": text, "finish_reason": reason}]}

    translator = object.__new__(HunyuanTranslationModel)
    translator.model = Model()
    with pytest.raises(ValueError):
        translator.batch({"translate": [{"id": 0, "source": "我不知道"}]}, [0])
