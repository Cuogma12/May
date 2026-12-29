import pytest

from may_cinema.core.mt import (
    HunyuanTranslationModel,
    choose_gpu_layers,
    clean_model_output,
    translation_prompt,
)


def test_native_prompt_keeps_unicode_source_and_separates_context():
    prompt = translation_prompt(
        "王爷，您回来了。",
        [{"source": "李明", "vietnamese": "Lý Minh"}],
        [{"source": "别走。"}],
        {"王爷": "vương gia"},
    )
    assert "王爷，您回来了。" in prompt and "Lý Minh" in prompt and "vương gia" in prompt
    assert prompt.startswith("<|startoftext|>") and prompt.endswith("<|extra_0|>")
    assert "hy_User" not in prompt
    assert prompt.encode("utf-8").decode("utf-8") == prompt


def test_simple_prompt_only_includes_matched_glossary_and_no_previous_lines():
    prompt = translation_prompt(
        "王爷，您回来了。",
        [{"source": "无关前文", "vietnamese": "Câu trước"}],
        [{"source": "无关后文"}],
        {"王爷": "vương gia", "皇帝": "hoàng đế"},
        mode="simple",
    )
    assert prompt.startswith("<|startoftext|>") and prompt.endswith("<|extra_0|>")
    assert "王爷 翻译成 vương gia" in prompt
    assert "皇帝" not in prompt
    assert "无关前文" not in prompt
    assert "无关后文" not in prompt
    assert "\n\n王爷，您回来了。" in prompt


def test_clean_model_output_strips_special_tokens_and_extra_lines():
    assert clean_model_output("Xin chào bạn<|extra_0|>") == "Xin chào bạn"
    assert clean_model_output("Xin chào bạn<|") == "Xin chào bạn"
    assert clean_model_output("Dòng một\nDòng thừa") == "Dòng một"


def test_choose_gpu_layers_respects_device_and_vram():
    assert choose_gpu_layers("hy-mt-1.8b", "cpu", True, 4000) == 0
    assert choose_gpu_layers("hy-mt-1.8b", "auto", False, 4000) == 0
    with pytest.raises(RuntimeError):
        choose_gpu_layers("hy-mt-1.8b", "gpu", False, 4000)
    assert choose_gpu_layers("hy-mt-1.8b", "auto", True, 2372) == -1
    assert 1 <= choose_gpu_layers("hy-mt-7b", "auto", True, 2372) <= 20
    assert choose_gpu_layers("hy-mt-7b", "auto", True, 6000) == -1


def test_parallel_server_batch_preserves_order_and_cleans_tokens():
    class FakeServer:
        def complete(self, prompt, **_kwargs):
            src = prompt.rsplit("\n\n", 1)[1]
            if "一" in src:
                return {"choices": [{"text": "Một<|extra_0|>", "finish_reason": "stop"}]}
            return {"choices": [{"text": "Hai<|", "finish_reason": "stop"}]}

    translator = object.__new__(HunyuanTranslationModel)
    translator.server = FakeServer()
    translator.prompt_mode = "simple"
    translator.parallel_slots = 2
    out = translator.batch(
        {"translate": [{"id": 10, "source": "一"}, {"id": 11, "source": "二"}]}, [10, 11]
    )
    assert out == {
        10: {"text": "Một", "emotion": "neutral"},
        11: {"text": "Hai", "emotion": "neutral"},
    }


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
        {"translate": [{"id": 4, "source": "我是李明"}, {"id": 5, "source": "王爷回来了"}]}, [4, 5]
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
