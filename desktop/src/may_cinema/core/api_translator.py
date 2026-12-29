"""OpenAI-compatible translation backend (Gemini, DeepSeek, OpenAI, Groq, OpenRouter, local servers).

API keys are read only from environment or the user's local data directory (translation-api.json)
and are never written into project files, job-settings.json, logs, or error messages.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .engines import data_dir
from .names import protect_names, restore_names, seed_names
from .translation import translation_issue

API_PRESETS: dict[str, dict[str, str]] = {
    "gemini": {
        "label": "Google Gemini (OpenAI API)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "google/gemini-2.5-flash",
    },
    "custom": {
        "label": "Tùy chỉnh / Server local",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "",
    },
}

CONFIG_NAME = "translation-api.json"
DEFAULT_API_BATCH = 28
MAX_RATE_LIMIT_RETRIES = 6
SYSTEM_PROMPT = (
    "You are an expert film and video subtitle translator translating into natural spoken Vietnamese.\n"
    "Rules:\n"
    "- Translate faithfully: preserve meaning, negation, pronouns, humor, emotion, slang, and game/tech terms.\n"
    "- The source text comes from speech recognition (ASR) and may contain minor homophone typos; "
    "use surrounding lines to infer the intended meaning without inventing new facts.\n"
    "- Keep Vietnamese concise and natural for both subtitles and voice-over dubbing.\n"
    "- Chinese personal names must use standard Hán-Việt readings (never pinyin).\n"
    "- Tokens like MAYNAME0X, MAYNAME1X are protected name placeholders: copy each token verbatim "
    "once per occurrence without translating, modifying, splitting, or omitting it.\n"
    "- Output ONLY a valid JSON object matching:\n"
    '  {"translations": [{"id": <int>, "text": "<vietnamese>"}]}\n'
    "- Include every id from the 'translate' list exactly once, with no extra commentary or markdown."
)


def api_config_path() -> Path:
    return data_dir() / CONFIG_NAME


def validate_base_url(url: str) -> str:
    cleaned = url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme == "https" and parsed.netloc:
        return cleaned
    if parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}:
        return cleaned
    raise ValueError("URL API phải dùng https:// (chỉ cho phép http:// với localhost/127.0.0.1).")


def load_api_config(path: Path | None = None) -> dict[str, str]:
    target = path or api_config_path()
    saved = {}
    if target.is_file():
        raw = json.loads(target.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            saved = {k: str(raw.get(k, "")).strip() for k in ("provider", "base_url", "model", "api_key")}
    provider = saved.get("provider") or "gemini"
    preset = API_PRESETS.get(provider, API_PRESETS["custom"])
    api_key = os.environ.get("MAY_TRANSLATE_API_KEY", "").strip() or saved.get("api_key", "")
    return {
        "provider": provider,
        "base_url": saved.get("base_url") or preset["base_url"],
        "model": saved.get("model") or preset["model"],
        "api_key": api_key,
    }


def save_api_config(config: dict[str, str], path: Path | None = None) -> Path:
    provider = str(config.get("provider", "gemini")).strip() or "gemini"
    base_url = validate_base_url(str(config.get("base_url", "")))
    model = str(config.get("model", "")).strip()
    if not model:
        raise ValueError("Cần nhập tên model API (ví dụ: gemini-2.5-flash, deepseek-chat).")
    api_key = str(config.get("api_key", "")).strip()
    target = path or api_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "provider": provider,
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
    }
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def api_is_configured(config: dict[str, str] | None = None) -> bool:
    cfg = config if config is not None else load_api_config()
    if not cfg.get("base_url") or not cfg.get("model"):
        return False
    parsed = urllib.parse.urlparse(cfg["base_url"])
    if parsed.hostname in {"127.0.0.1", "localhost", "::1"}:
        return True
    return bool(cfg.get("api_key"))


def _extract_json_object(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise ValueError("API không trả về JSON hợp lệ.")


def _retry_after_seconds(error: urllib.error.HTTPError, attempt: int) -> float:
    raw = error.headers.get("Retry-After", "").strip() if error.headers else ""
    if raw:
        try:
            return max(2.0, min(90.0, float(raw)))
        except ValueError:
            pass
    # Free-tier APIs (e.g. Gemini 15 RPM) reset per minute; wait progressively longer.
    return float(min(65, 10 * (2 ** min(attempt, 3))))


def _chat_completion(
    config: dict[str, str],
    messages: list[dict],
    *,
    timeout: int = 90,
    max_tokens: int = 4096,
    report=None,
) -> str:
    import time

    base_url = validate_base_url(config["base_url"])
    endpoint = base_url + "/chat/completions"
    body = {
        "model": config["model"],
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    # Use JSON mode when supported; retry once without it if server rejects response_format.
    headers = {"Content-Type": "application/json", "User-Agent": "MayCinema/0.1"}
    if config.get("api_key"):
        headers["Authorization"] = f"Bearer {config['api_key']}"

    for attempt_json_mode in (True, False):
        payload = dict(body)
        if attempt_json_mode:
            payload["response_format"] = {"type": "json_object"}
        for retry in range(MAX_RATE_LIMIT_RETRIES + 1):
            request = urllib.request.Request(
                endpoint,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                choices = data.get("choices") or []
                if not choices:
                    raise ValueError("API trả về phản hồi rỗng.")
                message = choices[0].get("message") or {}
                content = message.get("content", "")
                if isinstance(content, list):
                    content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
                if not str(content).strip():
                    raise ValueError("API trả về nội dung trống.")
                return str(content)
            except urllib.error.HTTPError as error:
                detail = ""
                try:
                    raw_err = error.read().decode("utf-8", errors="replace")[:400]
                    if config.get("api_key"):
                        raw_err = raw_err.replace(config["api_key"], "***")
                    detail = raw_err
                except Exception:
                    pass
                if attempt_json_mode and error.code in (400, 422) and "response_format" in detail.lower():
                    break
                if error.code in (401, 403):
                    raise RuntimeError(f"API từ chối khóa (HTTP {error.code}). Kiểm tra lại API key.") from None
                if error.code in (429, 500, 502, 503, 504):
                    if retry < MAX_RATE_LIMIT_RETRIES:
                        wait_s = _retry_after_seconds(error, retry)
                        if report:
                            report(
                                f"API giới hạn tốc độ / bận (HTTP {error.code}), "
                                f"tự chờ {wait_s:.0f}s rồi thử lại ({retry + 1}/{MAX_RATE_LIMIT_RETRIES})…",
                                0,
                            )
                        time.sleep(wait_s)
                        continue
                    if error.code == 429:
                        raise RuntimeError(
                            "API bị giới hạn tốc độ (HTTP 429) sau nhiều lần chờ. "
                            "Chờ một lát hoặc đổi key/model rồi bấm Tiếp tục dịch từ checkpoint."
                        ) from None
                raise RuntimeError(f"Lỗi API (HTTP {error.code}): {detail or error.reason}") from None
            except urllib.error.URLError as error:
                if retry < 2:
                    if report:
                        report(f"Mạng chập chờn ({error.reason}), thử lại ({retry + 1}/2)…", 0)
                    time.sleep(3)
                    continue
                raise RuntimeError(f"Không kết nối được API ({error.reason}). Kiểm tra mạng hoặc Base URL.") from None
    raise RuntimeError("Không nhận được phản hồi hợp lệ từ API.")


def test_api_connection(config: dict[str, str]) -> str:
    content = _chat_completion(
        config,
        [
            {"role": "system", "content": 'Reply only with JSON: {"translations":[{"id":0,"text":"<vietnamese>"}]}'},
            {"role": "user", "content": '{"translate":[{"id":0,"source":"你好，世界。"}]}'},
        ],
        timeout=30,
        max_tokens=128,
    )
    data = _extract_json_object(content)
    items = data.get("translations") or []
    if not items or not str(items[0].get("text", "")).strip():
        raise ValueError("API phản hồi nhưng chưa đúng định dạng JSON.")
    return str(items[0]["text"]).strip()


class ApiTranslationModel:
    def __init__(self, report, config: dict[str, str] | None = None):
        self.report = report
        self.config = dict(config) if config is not None else load_api_config()
        self.config["base_url"] = validate_base_url(self.config.get("base_url", ""))
        if not self.config.get("model"):
            raise ValueError("Chưa chọn model API. Mở Cấu hình API dịch để nhập key và model.")
        if not api_is_configured(self.config):
            raise ValueError("Chưa có API key. Mở Cấu hình API dịch để nhập key hoặc đặt biến MAY_TRANSLATE_API_KEY.")
        self.report(f"Dùng API dịch: {self.config['model']}", 0)

    def _translate_slice(
        self,
        lines: list[dict],
        previous: list[dict],
        following: list[dict],
        glossary: dict[str, str],
        notes: str,
    ) -> dict[int, dict]:
        protected_lines = []
        name_maps: dict[int, dict[str, str]] = {}
        for line in lines:
            protected, names = protect_names(line["source"], glossary)
            name_maps[line["id"]] = names
            protected_lines.append({"id": line["id"], "source": protected})
        user_payload = {
            "glossary": glossary,
            "previous_dialogue": [
                {"source": p.get("source", ""), "vietnamese": p.get("vietnamese", "")} for p in previous[-4:]
            ],
            "next_dialogue": [{"source": n.get("source", "")} for n in following[:2]],
            "translate": protected_lines,
        }
        if notes:
            user_payload["film_notes"] = notes[:1000]
        content = _chat_completion(
            self.config,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            timeout=90,
            max_tokens=max(1024, len(lines) * 200),
            report=getattr(self, "report", None),
        )
        parsed = _extract_json_object(content)
        entries = parsed.get("translations")
        if not isinstance(entries, list):
            raise ValueError("API không trả về danh sách translations hợp lệ.")
        indices = [line["id"] for line in lines]
        sources = {line["id"]: line["source"] for line in lines}
        result: dict[int, dict] = {}
        for item in entries:
            if not isinstance(item, dict) or type(item.get("id")) is not int:
                raise ValueError("API trả về mã câu không hợp lệ.")
            index = item["id"]
            text = item.get("text")
            if index in result or index not in indices:
                raise ValueError("API trả về thừa hoặc lặp câu thoại.")
            if not isinstance(text, str) or not text.strip() or len(text) > 3000:
                raise ValueError(f"Câu {index + 1}: API trả về nội dung trống hoặc quá dài.")
            restored = restore_names(text.strip(), name_maps[index])
            problem = translation_issue(restored, sources[index], glossary)
            if problem:
                raise ValueError(f"Câu {index + 1}: {problem}")
            result[index] = {"text": restored, "emotion": "neutral"}
        if set(result) != set(indices):
            raise ValueError("API bỏ sót câu thoại trong lô dịch.")
        return result

    def batch(self, payload: dict, indices: list[int]) -> dict[int, dict]:
        lines = payload["translate"]
        if [line["id"] for line in lines] != indices:
            raise ValueError("Mã câu dịch không khớp.")
        previous = list(payload.get("previous_dialogue", []))
        following = list(payload.get("next_dialogue", []))
        glossary = dict(payload.get("glossary", {}))
        notes = "\n".join(
            str(payload.get(key, ""))
            for key in ("film_notes", "story_so_far", "relationships_and_addressing")
        ).strip()
        self.last_summary = ""
        self.last_terms = seed_names(
            [line["source"] for line in previous + lines + following], glossary
        )
        if hasattr(self, "report"):
            self.report(f"Đang dịch API câu {indices[0] + 1}–{indices[-1] + 1}…", 0)
        try:
            return self._translate_slice(lines, previous, following, glossary, notes)
        except ValueError:
            if len(lines) <= 1:
                raise
            # Split failing batch in half so one tricky line never stalls the whole group.
            mid = len(lines) // 2
            left_lines, right_lines = lines[:mid], lines[mid:]
            left_result = self.batch(
                {**payload, "translate": left_lines, "next_dialogue": right_lines + following},
                [line["id"] for line in left_lines],
            )
            updated_prev = previous + [
                {"source": line["source"], "vietnamese": left_result[line["id"]]["text"]} for line in left_lines
            ]
            right_result = self.batch(
                {**payload, "translate": right_lines, "previous_dialogue": updated_prev},
                [line["id"] for line in right_lines],
            )
            return {**left_result, **right_result}

    def close(self):
        pass
