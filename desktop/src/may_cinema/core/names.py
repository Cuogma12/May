"""Conservative Chinese name discovery and deterministic, local reading protection.

This is not general Chinese NER. Only short standalone names and explicit introductions
are learned automatically. Unihan has gaps and alternative/historical readings; manual
project glossary entries always take priority. Never transliterate ordinary dialogue.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from functools import lru_cache
from importlib.resources import files

HAN = r"[\u3400-\u9fff]"
SURNAMES = set(
    "李王张張刘劉陈陳杨楊黄黃赵趙周吴吳徐孙孫朱马馬胡郭何林苏蘇郑鄭谢謝沈秦许許韩韓曹魏唐宋梁冯馮于董萧蕭程袁邓鄧傅叶葉方杜丁陆陸江顾顧孟白夏田尹薛任潘钟鍾石贺賀罗羅龙龍曾蔡彭孔崔邱汪"
)
COMPOUND = {
    "欧阳": "Âu Dương",
    "歐陽": "Âu Dương",
    "司马": "Tư Mã",
    "司馬": "Tư Mã",
    "上官": "Thượng Quan",
    "诸葛": "Gia Cát",
    "諸葛": "Gia Cát",
    "慕容": "Mộ Dung",
}
# Common surname orthography/polyphones and readings missing from Unihan kVietnamese.
READING_OVERRIDES = {
    "李": "Lý",
    "王": "Vương",
    "张": "Trương",
    "張": "Trương",
    "刘": "Lưu",
    "劉": "Lưu",
    "陈": "Trần",
    "陳": "Trần",
    "杨": "Dương",
    "楊": "Dương",
    "黄": "Hoàng",
    "黃": "Hoàng",
    "赵": "Triệu",
    "趙": "Triệu",
    "周": "Chu",
    "吴": "Ngô",
    "吳": "Ngô",
    "徐": "Từ",
    "孙": "Tôn",
    "孫": "Tôn",
    "朱": "Chu",
    "马": "Mã",
    "馬": "Mã",
    "胡": "Hồ",
    "郭": "Quách",
    "何": "Hà",
    "林": "Lâm",
    "苏": "Tô",
    "蘇": "Tô",
    "郑": "Trịnh",
    "鄭": "Trịnh",
    "谢": "Tạ",
    "謝": "Tạ",
    "沈": "Thẩm",
    "秦": "Tần",
    "许": "Hứa",
    "許": "Hứa",
    "韩": "Hàn",
    "韓": "Hàn",
    "曹": "Tào",
    "魏": "Ngụy",
    "唐": "Đường",
    "宋": "Tống",
    "梁": "Lương",
    "冯": "Phùng",
    "馮": "Phùng",
    "于": "Vu",
    "董": "Đổng",
    "萧": "Tiêu",
    "蕭": "Tiêu",
    "程": "Trình",
    "袁": "Viên",
    "邓": "Đặng",
    "鄧": "Đặng",
    "傅": "Phó",
    "叶": "Diệp",
    "葉": "Diệp",
    "方": "Phương",
    "杜": "Đỗ",
    "丁": "Đinh",
    "陆": "Lục",
    "陸": "Lục",
    "江": "Giang",
    "顾": "Cố",
    "顧": "Cố",
    "孟": "Mạnh",
    "白": "Bạch",
    "夏": "Hạ",
    "田": "Điền",
    "尹": "Doãn",
    "薛": "Tiết",
    "任": "Nhậm",
    "潘": "Phan",
    "钟": "Chung",
    "鍾": "Chung",
    "石": "Thạch",
    "贺": "Hạ",
    "賀": "Hạ",
    "罗": "La",
    "羅": "La",
    "龙": "Long",
    "龍": "Long",
    "曾": "Tăng",
    "蔡": "Thái",
    "彭": "Bành",
    "孔": "Khổng",
    "崔": "Thôi",
    "邱": "Khâu",
    "汪": "Uông",
}
# These short phrases/titles must never become personal names based on surname shape.
NOT_NAMES = set(
    "王爷 王爺 王妃 王子 王八蛋 王八 王朝 王国 王國 王府 王宫 王宮 王室 王后 王位 王上 "
    "陈述 陳述 周围 周圍 周末 周到 何人 何事 何处 何處 何时 何時 何必 何苦 "
    "白天 白痴 白色 白话 白話 白日 白菜 小姐 先生 公子 陛下 皇上 太子 本王 本宫 本宮 "
    "李子 朱砂 孔子 孔雀 任性 任务 任務 任何 田地 石头 石頭 江湖 方才 方向 方言 "
    "张嘴 張嘴 张开 張開 张口 張口 周全 周岁 周歲 许多 許多 何必如此".split()
)


@lru_cache(maxsize=1)
def reading_data():
    return json.loads(files("may_cinema.core").joinpath("data/unihan_names.json").read_text(encoding="utf-8"))


def likely_name(value: str) -> bool:
    if value in NOT_NAMES or not re.fullmatch(HAN + "{2,4}", value):
        return False
    return value[:2] in COMPOUND and len(value) >= 3 or value[0] in SURNAMES


def han_viet_name(name: str) -> str | None:
    """Resolve only complete likely names, never guess a missing/ambiguous character."""
    if not likely_name(name):
        return None
    data = reading_data()
    readings, variants = data["readings"], data["traditional"]
    prefix = COMPOUND.get(name[:2])
    parts = prefix.split() if prefix else []
    for char in name[2:] if prefix else name:
        reading = READING_OVERRIDES.get(char) or readings.get(char)
        if not reading:
            alternatives = {
                READING_OVERRIDES.get(v) or readings.get(v) for v in variants.get(char, []) if v != char
            }
            if len(alternatives) == 1 and None not in alternatives:
                reading = alternatives.pop()
        if not reading:
            return None
        parts.append(reading.capitalize())
    return " ".join(parts)


# Common grammatical/particle/pronoun/action characters that invalidate auto-discovered names.
NON_NAME_CHARS = set(
    "的之了呢啊吧呀哦嘛吗哈嘿哎嗯我你他她它们咱不没别很太最真好要"
    "想能会给谢开開关關过過去来來走打杀死有是在这這那啥什么麼着著说說看做吃拿"
)
INTRO_PATTERN = re.compile(r"^(?:我叫|我是|在下叫|在下名叫|我的名字是)\s*")


def _is_auto_name(name: str, *, has_intro: bool) -> bool:
    if not likely_name(name):
        return False
    if any(char in NON_NAME_CHARS for char in name):
        return False
    if len(name) >= 2 and name[0] == name[1]:
        return False
    if has_intro:
        return True
    # Without an explicit introduction, reject 2-char words (e.g. 谢甲/白给/石子)
    # and 4-char non-compound phrases (usually ordinary dialogue or ASR garbles).
    if name[:2] in COMPOUND:
        return 3 <= len(name) <= 4
    return len(name) == 3


def seed_names(sources: list[str], glossary: dict[str, str]) -> dict[str, str]:
    learned = {}
    for source in sources:
        # A boundary is required after an introduction; do not consume part of a sentence.
        for part in re.split(r"[，。！？,.!?：:；;\n]", source):
            text = part.strip()
            has_intro = bool(INTRO_PATTERN.match(text))
            name = INTRO_PATTERN.sub("", text)
            if (
                name not in glossary
                and len(glossary) < 100
                and _is_auto_name(name, has_intro=has_intro)
                and (target := han_viet_name(name))
            ):
                glossary[name] = learned[name] = target
    return learned


def protect_names(source: str, glossary: dict[str, str]) -> tuple[str, dict[str, str]]:
    names = sorted((name for name in glossary if likely_name(name)), key=len, reverse=True)
    if not names:
        return source, {}
    replacements = {}

    def replace(match):
        token = f"MAYNAME{len(replacements)}X"
        # One distinct token per occurrence, even when a name is repeated.
        while token in source:
            token += "X"
        replacements[token] = glossary[match.group()]
        return token

    return re.sub("|".join(re.escape(n) for n in names), replace, source), replacements


def restore_names(text: str, replacements: dict[str, str]) -> str:
    # Accept a model that already wrote the exact desired name instead of its marker.
    direct = Counter()
    without_markers = text
    for token, name in replacements.items():
        marker = r"(?<![A-Za-z0-9_])" + re.escape(token) + r"(?![A-Za-z0-9_])"
        count = len(re.findall(marker, text))
        if count == 0:
            direct[name] += 1
        elif count != 1:
            raise ValueError("Model lặp tên nhân vật; chưa xuất bản dịch.")
        without_markers = re.sub(marker, " ", without_markers)
    # Count non-overlapping full names: Minh Vũ cannot also satisfy a missing Minh.
    name_counts = Counter()
    if direct:
        name_pattern = (
            r"(?<!\w)(?:"
            + "|".join(map(re.escape, sorted(set(replacements.values()), key=len, reverse=True)))
            + r")(?!\w)"
        )
        name_counts.update(re.findall(name_pattern, without_markers))
    for name, count in direct.items():
        if name_counts[name] < count:
            raise ValueError(f"Model làm mất hoặc đổi tên nhân vật ({name}); chưa xuất bản dịch.")
    if replacements:
        pattern = r"(?<![A-Za-z0-9_])(?:" + "|".join(map(re.escape, replacements)) + r")(?![A-Za-z0-9_])"
        text = re.sub(pattern, lambda m: replacements[m.group()], text)
    if re.search(r"MAYNAME\d+X", text):
        raise ValueError("Model trả về mã tên không hợp lệ; chưa xuất bản dịch.")
    return text
