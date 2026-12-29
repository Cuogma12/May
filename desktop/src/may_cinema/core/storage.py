"""Move model storage only after copying and verifying every file."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from .engines import data_dir, model_dir
from .subtitles import atomic_text


def relocate_models(folder: Path, report) -> Path:
    destination = folder.expanduser().resolve() / "models"
    source = model_dir().resolve()
    if source == destination:
        return source
    if source in destination.parents or destination in source.parents:
        raise ValueError("Thư mục mới không được chứa hoặc nằm trong thư mục model hiện tại.")
    # Migration owns only a models directory, never an entire drive or user profile.
    if source.name != "models":
        raise ValueError("Thư mục model cũ có cấu hình riêng; cần di chuyển thủ công để bảo toàn dữ liệu.")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Thư mục models đích đã có dữ liệu. Chọn một thư mục trống.")
    files = [p for p in source.rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    folder = destination.parent
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder).free < total + 128 * 1024 * 1024:
        raise ValueError("Ổ đích không đủ chỗ để chuyển và kiểm tra model.")
    staging = Path(tempfile.mkdtemp(prefix="models-moving-", dir=folder))
    # On cancellation the original root stays selected; an incomplete staging folder is recoverable.
    for i, path in enumerate(files):
        target = staging / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        with path.open("rb") as original, target.open("rb") as copied:
            if hashlib.file_digest(original, "sha256").digest() != hashlib.file_digest(copied, "sha256").digest():
                raise RuntimeError("Kiểm tra model sau khi chuyển thất bại; giữ nguyên thư mục cũ.")
        report(f"Chuyển và kiểm tra model: {i + 1}/{len(files)}", (i + 1) / max(1, len(files)))
    if destination.exists():
        destination.rmdir()  # Only an empty, preflighted destination.
    staging.rename(destination)
    atomic_text(data_dir() / "model-storage.json", json.dumps({"root": str(destination)}))
    # All file contents were verified and the config now points to the new models directory.
    shutil.rmtree(source)
    return destination
