"""One isolated process per job: inference and downloads never block the desktop UI."""

from __future__ import annotations

import json
import signal
import sys
from pathlib import Path

from .core.media import Cancelled, export_video
from .core.voice import configure_voice_cache
from .pipeline import dub_project, generate, retranslate_project

event_log: Path | None = None


def emit(data: dict) -> None:
    line = json.dumps(data, ensure_ascii=True)
    if event_log:
        with event_log.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    print(line, flush=True)


def report(message: str, fraction: float) -> None:
    emit({"event": "progress", "message": message, "fraction": max(0, min(1, fraction))})


def main() -> int:
    global event_log
    event_log = None
    configure_voice_cache()
    def cancel(*_):
        raise Cancelled()

    signal.signal(signal.SIGTERM, cancel)
    try:
        config = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        if config.get("event_log"):
            event_log = Path(config["event_log"])
        action = config["action"]
        if action == "generate":
            generate(config, report, emit)
        elif action == "move_models":
            from .core.storage import relocate_models

            destination = relocate_models(Path(config["folder"]), report)
            emit({"event": "models_moved", "path": str(destination)})
        elif action == "douyin_scan":
            from .core.douyin import discover

            episodes = discover(config["links"], config.get("cookiefile", ""), report)
            emit({"event": "douyin_list", "episodes": episodes})
        elif action == "douyin_series":
            from .series import run_series

            run_series(config, report, emit)
        elif action == "dub":
            dub_project(config, report, emit)
        elif action == "retranslate":
            retranslate_project(config, report, emit)
        elif action == "export":
            report("Đang xuất video MP4… Phim dài có thể cần nhiều thời gian.", 0.05)
            export_video(
                Path(config["source"]),
                Path(config["subtitles"]),
                Path(config["target"]),
                Path(config["narration"]) if config.get("narration") else None,
                config["original_volume"],
                config["burn"],
                cleanup=config.get("cleanup"),
                video_bitrate_mbps=config.get("video_bitrate_mbps"),
            )
            emit({"event": "exported", "path": config["target"]})
        else:
            raise ValueError("Tác vụ không được hỗ trợ.")
        emit({"event": "done"})
        return 0
    except Cancelled:
        emit({"event": "cancelled"})
        return 2
    except Exception as error:
        emit({"event": "error", "message": str(error) or type(error).__name__})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
