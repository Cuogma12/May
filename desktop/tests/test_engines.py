import zipfile
from types import SimpleNamespace

import pytest

from may_cinema.core import engines


def test_translation_splits_sentences_and_normalizes_sentencepiece_markers():
    class Tokenizer:
        def encode(self, text, out_type):
            return [text]

        def decode(self, tokens):
            return tokens[0]

    class Model:
        def translate_batch(self, tokens, **kwargs):
            assert tokens == [["Hello."], ["Welcome!"], ["File_name stays."]]
            return [
                SimpleNamespace(hypotheses=[[text]])
                for text in ["▁Xin▁chào.", "▁Chào▁mừng!", "▁File_name▁giữ▁lại."]
            ]

    translator = object.__new__(engines.LocalTranslator)
    translator.tokenizer, translator.model = Tokenizer(), Model()
    assert translator.translate(["Hello. Welcome!", "File_name stays."]) == [
        "Xin chào. Chào mừng!",
        "File_name giữ lại.",
    ]


def test_model_archive_traversal_is_rejected(tmp_path, monkeypatch):
    archive = tmp_path / "translate-en_vi-1_9.argosmodel"
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("package/../../escaped.txt", "bad")
    monkeypatch.setattr(engines, "model_dir", lambda: tmp_path)
    monkeypatch.setattr(engines, "download", lambda *_: None)
    with pytest.raises(ValueError, match="đường dẫn"):
        engines.translation_model(lambda *_: None)
    assert not (tmp_path.parent / "escaped.txt").exists()
