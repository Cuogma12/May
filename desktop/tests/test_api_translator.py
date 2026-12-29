import json

import pytest

from may_cinema.core import api_translator
from may_cinema.core.api_translator import (
    ApiTranslationModel,
    api_is_configured,
    load_api_config,
    save_api_config,
    validate_base_url,
)


def test_validate_base_url_blocks_remote_http():
    assert validate_base_url("https://api.deepseek.com/v1/") == "https://api.deepseek.com/v1"
    assert validate_base_url("http://127.0.0.1:11434/v1") == "http://127.0.0.1:11434/v1"
    assert validate_base_url("http://localhost:8000/v1") == "http://localhost:8000/v1"
    with pytest.raises(ValueError):
        validate_base_url("http://example.com/v1")


def test_api_config_roundtrip_and_env_override(tmp_path, monkeypatch):
    cfg_path = tmp_path / "translation-api.json"
    save_api_config(
        {
            "provider": "gemini",
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
            "model": "gemini-2.5-flash",
            "api_key": "file-secret",
        },
        cfg_path,
    )
    monkeypatch.delenv("MAY_TRANSLATE_API_KEY", raising=False)
    loaded = load_api_config(cfg_path)
    assert loaded["api_key"] == "file-secret" and api_is_configured(loaded)
    monkeypatch.setenv("MAY_TRANSLATE_API_KEY", "env-secret")
    assert load_api_config(cfg_path)["api_key"] == "env-secret"


def test_api_batch_protects_names_and_validates_ids(monkeypatch):
    seen = {}

    def fake_chat(_cfg, messages, **_kwargs):
        user = json.loads(messages[1]["content"])
        seen["payload"] = user
        items = user["translate"]
        return json.dumps(
            {
                "translations": [
                    {"id": items[0]["id"], "text": f"Tôi là {items[0]['source'].replace('我是', '').strip()}."},
                    {"id": items[1]["id"], "text": "Vương gia đã về rồi."},
                ]
            },
            ensure_ascii=False,
        )

    monkeypatch.setattr(api_translator, "_chat_completion", fake_chat)
    model = ApiTranslationModel(
        lambda *_: None,
        {
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "api_key": "sk-test",
        },
    )
    result = model.batch(
        {
            "glossary": {"李明": "Lý Minh", "王爷": "vương gia"},
            "translate": [
                {"id": 0, "source": "我是李明"},
                {"id": 1, "source": "王爷回来了"},
            ],
        },
        [0, 1],
    )
    assert "MAYNAME0X" in seen["payload"]["translate"][0]["source"]
    assert result[0]["text"] == "Tôi là Lý Minh."
    assert result[1]["text"] == "Vương gia đã về rồi."


def test_api_batch_splits_on_missing_id_and_recovers(monkeypatch):
    calls = []

    def fake_chat(_cfg, messages, **_kwargs):
        user = json.loads(messages[1]["content"])
        ids = [item["id"] for item in user["translate"]]
        calls.append(ids)
        if len(ids) == 2:
            return json.dumps({"translations": [{"id": ids[0], "text": "Một."}]}, ensure_ascii=False)
        return json.dumps(
            {"translations": [{"id": ids[0], "text": "Một." if ids[0] == 0 else "Hai."}]},
            ensure_ascii=False,
        )

    monkeypatch.setattr(api_translator, "_chat_completion", fake_chat)
    model = ApiTranslationModel(
        lambda *_: None,
        {
            "provider": "custom",
            "base_url": "http://127.0.0.1:11434/v1",
            "model": "local-model",
            "api_key": "",
        },
    )
    result = model.batch(
        {"translate": [{"id": 0, "source": "一"}, {"id": 1, "source": "二"}]}, [0, 1]
    )
    assert calls == [[0, 1], [0], [1]]
    assert result == {
        0: {"text": "Một.", "emotion": "neutral"},
        1: {"text": "Hai.", "emotion": "neutral"},
    }


def test_chat_completion_retries_on_429_and_honors_retry_after(monkeypatch):
    import email.message
    import io
    import time
    import urllib.error
    import urllib.request

    attempts = []
    slept = []
    reports = []

    class FakeResponse:
        def __init__(self, payload: dict):
            self.raw = json.dumps(payload).encode("utf-8")

        def read(self):
            return self.raw

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

    def fake_urlopen(_req, timeout=90):
        attempts.append(timeout)
        if len(attempts) == 1:
            headers = email.message.Message()
            headers["Retry-After"] = "7"
            raise urllib.error.HTTPError(
                "https://example.com", 429, "Too Many Requests", headers, io.BytesIO(b"rate limit")
            )
        return FakeResponse({"choices": [{"message": {"content": '{"translations":[{"id":0,"text":"OK"}]}'}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(time, "sleep", slept.append)

    out = api_translator._chat_completion(
        {
            "provider": "gemini",
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
            "model": "gemini-3.5-flash-lite",
            "api_key": "sk-secret",
        },
        [{"role": "user", "content": "hi"}],
        report=lambda msg, _f: reports.append(msg),
    )
    assert len(attempts) == 2
    assert slept == [7.0]
    assert reports and "429" in reports[0] and "7s" in reports[0]
    assert "OK" in out
