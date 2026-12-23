"""Persistent, sequential download/translation queue, isolated in the worker process."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .core.douyin import MAX_EPISODES, download_episode
from .core.media import Cancelled, probe
from .core.subtitles import atomic_text
from .pipeline import generate


def run_series(config, report, publish):
    if config.get("queue"):
        manifest = Path(config["queue"]).resolve()
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data.get("version") != 1 or not data.get("episodes") or "settings" not in data:
            raise ValueError("File hàng đợi không hợp lệ.")
        root = manifest.parent
    else:
        episodes = config.get("episodes", [])
        if not episodes:
            raise ValueError("Chưa chọn tập nào.")
        output = Path(config["output"]).resolve()
        output.mkdir(parents=True, exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="Bo-Douyin-", dir=output))
        manifest = root / "hang-doi.json"
        data = {"version": 1, "status": "running", "settings": config["settings"],
                "episodes": [dict(ep, status="pending") for ep in episodes]}
    if len(data["episodes"]) > MAX_EPISODES:
        raise ValueError(f"Mỗi hàng đợi tối đa {MAX_EPISODES} tập.")

    def save():
        atomic_text(manifest, json.dumps(data, ensure_ascii=False, indent=2))

    save()
    publish({"event": "series_started", "path": str(root), "queue": str(manifest)})
    total = len(data["episodes"])
    data["status"] = "running"
    current = None
    try:
        for i, episode in enumerate(data["episodes"]):
            current = episode
            if episode["status"] == "completed" and Path(episode.get("result", "")).is_file():
                continue
            # Folder names come from trusted sequence numbers, never remote titles/IDs.
            folder = root / f"Tap-{i + 1:03d}"
            folder.mkdir(exist_ok=True)
            prefix = f"Tập {i + 1}/{total} · "
            try:
                episode.update(status="downloading", error="")
                save()
                source = Path(episode.get("source", ""))
                if not source.is_file():
                    source = download_episode(episode, folder / "video-goc", config.get("cookiefile", ""),
                                              lambda msg, f: report(prefix + msg, (i + f * .15) / total))
                episode.update(source=str(source), status="translating")
                save()

                def on_event(event):
                    if event["event"] == "workspace":
                        episode["workspace"] = event["path"]
                    elif event["event"] == "exported":
                        episode["result"] = event["path"]
                    elif event["event"] == "subtitles":
                        episode["project"] = event["project"]
                    save()

                generate(data["settings"] | {"source": str(source), "output": str(folder),
                                             "auto_export": True},
                         lambda msg, f: report(prefix + msg, (i + .15 + .85 * f) / total), on_event)
                target = Path(episode.get("result", ""))
                if not target.is_file():
                    raise RuntimeError("Chưa xuất được MP4, không đánh dấu tập hoàn tất.")
                media = probe(target)
                if not media["has_video"] or not media["has_audio"]:
                    raise RuntimeError("MP4 xuất thiếu hình hoặc âm thanh.")
                episode["status"] = "completed"
            except Cancelled:
                raise
            except Exception as error:
                episode.update(status="failed", error=str(error))
            save()
            publish({"event": "series_episode", "number": i + 1, "total": total,
                     "status": episode["status"], "error": episode.get("error", "")})
        failed = sum(ep["status"] != "completed" for ep in data["episodes"])
        data["status"] = "partial" if failed else "completed"
        save()
        publish({"event": "series_summary", "path": str(root), "queue": str(manifest),
                 "completed": total - failed, "failed": failed, "total": total})
        if failed:
            raise RuntimeError(f"Chỉ xong {total - failed}/{total} tập; {failed} tập lỗi. "
                               "Bấm Tiếp tục bộ đang dở để thử lại; các tập đã xong được giữ nguyên.")
        report(f"Đã tải, dịch và xuất đủ {total}/{total} tập: {root}", 1)
    except (Cancelled, KeyboardInterrupt):
        if current and current["status"] not in {"completed", "failed"}:
            current["status"] = "interrupted"
        data["status"] = "interrupted"
        save()
        raise
