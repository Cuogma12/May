"""Rebuild the bundled reading table from the pinned public Unicode data archive.

Usage: python tools/build_unihan_names.py path/to/Unihan-17.zip
Archive: https://www.unicode.org/Public/17.0.0/ucd/Unihan.zip
The adjacent Unicode license must be distributed with the generated data.
"""

import hashlib
import json
import sys
import unicodedata
import zipfile
from pathlib import Path

SHA256 = "f7a48b2b545acfaa77b2d607ae28747404ce02baefee16396c5d2d7a8ef34b5e"


def build(archive: Path):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the unchanged Unicode 17.0.0 Unihan archive")
    readings, variants = {}, {}
    with zipfile.ZipFile(archive) as data:
        for filename in ("Unihan_Readings.txt", "Unihan_Variants.txt"):
            for row in data.read(filename).decode("utf-8").splitlines():
                if not row or row.startswith("#"):
                    continue
                codepoint, field, value = row.split("\t")
                char = chr(int(codepoint[2:], 16))
                if field == "kVietnamese":
                    readings[char] = unicodedata.normalize("NFC", value).split()
                elif field == "kTraditionalVariant":
                    variants[char] = [chr(int(v[2:], 16)) for v in value.split()]
    # Only unambiguous readings; retain traditional variants for conservative fallback.
    result = {
        "unicode_version": "17.0.0",
        "archive_sha256": SHA256,
        "readings": {c: v[0] for c, v in sorted(readings.items()) if len(v) == 1},
        "traditional": dict(sorted(variants.items())),
    }
    target = Path(__file__).resolve().parents[1] / "src/may_cinema/core/data/unihan_names.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
