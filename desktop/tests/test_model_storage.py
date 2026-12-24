import io
import json
from types import SimpleNamespace

import pytest

from may_cinema.core import engines


def test_model_cache_can_use_another_drive_without_machine_paths_in_repo(tmp_path, monkeypatch):
    root = tmp_path / "app"
    root.mkdir()
    target = tmp_path / "models"
    (root / "model-storage.json").write_text(json.dumps({"root": str(target)}))
    monkeypatch.setattr(engines, "data_dir", lambda: root)
    assert engines.model_dir() == target and target.is_dir()


def test_model_download_rejects_insufficient_disk_before_receiving_payload(tmp_path, monkeypatch):
    class Response(io.BytesIO):
        headers = {"Content-Length": "1000"}

        def read(self, *_):
            pytest.fail("Must check free space before downloading payload")

    monkeypatch.setattr(engines.urllib.request, "urlopen", lambda *_a, **_k: Response())
    monkeypatch.setattr(engines.shutil, "disk_usage", lambda _: SimpleNamespace(free=100))
    target = tmp_path / "model.gguf"
    with pytest.raises(RuntimeError, match="model-storage.json"):
        engines.download("https://example.invalid/model", target, lambda *_: None)
    assert not target.exists() and not target.with_suffix(".gguf.part").exists()
