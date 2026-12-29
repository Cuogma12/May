"""Conservative checks for leaked source text; these are not semantic quality scores."""

from __future__ import annotations

import re
import unicodedata

from .subtitles import Cue

FAILED_TRANSLATION = "[Chưa dịch được câu này]"

ENGLISH_WORDS = set(
    "i you he she it we they my your his her our their the a an is are am was were "
    "be been being do does did have has had will would can could should must "
    "not don't doesn't didn't can't won't this that these those what why where "
    "when how who which with without because but if then and of to for from in on "
    "at please thank thanks unfortunately otherwise".split()
)
ENGLISH_REPLIES = set(
    "yes no hello thanks sorry wait help please goodbye never impossible indeed "
    "exactly really enough nonsense unfortunately otherwise".split()
)


def translation_issue(text: str, source: str = "", glossary: dict | None = None) -> str | None:
    if not text.strip():
        return "Bản dịch trống."
    if re.search(r"MAYNAME\d+X", text):
        return "Bản dịch còn mã tên nhân vật chưa khôi phục."
    if re.search(r"[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]", text):
        return "Bản dịch còn chữ nguồn Trung/Nhật/Hàn."
    if re.search(r"(?:\b(?:np|plt)\.|import\s+\w+|\[:,|\bx\s*=\s*\d)", text) and not re.search(
        r"(?:\b(?:np|plt)\.|import\s+\w+|\[:,|\bx\s*=\s*\d)", source
    ):
        return "Bản dịch có dấu hiệu sinh mã/ký tự nhiễu."
    checked = text
    for value in (glossary or {}).values():
        checked = checked.replace(value, " ")
    words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", checked.lower())
    if not words:
        return None
    plain = " ".join(words)
    if plain in ENGLISH_REPLIES:
        return "Bản dịch còn lời thoại tiếng Anh."
    accents = any(unicodedata.combining(c)
                  for c in unicodedata.normalize("NFD", checked))
    hits = sum(word in ENGLISH_WORDS for word in words)
    if not accents and len(words) >= 3 and hits >= 2 and hits / len(words) >= 0.3:
        return "Bản dịch có dấu hiệu còn nguyên câu tiếng Anh."
    if not accents and checked.strip().casefold() == source.strip().casefold() and len(words) >= 2 and hits:
        return "Bản dịch lặp lại câu nguồn tiếng Anh."
    return None


def dialogue_batches(cues: list[Cue], start: int, maximum: int):
    """Keep nearby dialogue together without crossing long pauses; no visual scene inference."""
    while start < len(cues):
        end = start + 1
        while end < min(len(cues), start + maximum):
            if cues[end].start - cues[end - 1].end >= 3 or cues[end].end - cues[start].start > 45:
                break
            end += 1
        yield start, end
        start = end
