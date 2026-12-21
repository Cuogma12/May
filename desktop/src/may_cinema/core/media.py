from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path


class Cancelled(Exception):
    pass


def run(command: list[str], timeout: float = 3600, cwd: Path | None = None) -> str:
    """No shell, no window, bounded stderr; always reap owned child processes."""
    import tempfile

    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            command,
            stdout=output,
            stderr=subprocess.STDOUT,
            cwd=cwd,
            creationflags=flags,
            stdin=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + timeout
            while process.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("Xử lý quá lâu. Hãy thử đoạn phim ngắn hơn.")
                time.sleep(0.08)
            output.seek(0)
            if process.returncode:
                output.seek(0, 2)
                size = output.tell()
                output.seek(max(0, size - 2400))
                raise RuntimeError(
                    "Công cụ xử lý media gặp lỗi:\n" + output.read().decode("utf-8", "replace")
                )
            return output.read().decode("utf-8", "replace")
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


def require_tools() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"Thiếu {tool}. Cài FFmpeg và thêm thư mục bin vào PATH rồi mở lại app.")


def probe(path: Path) -> dict:
    require_tools()
    if not path.is_file():
        raise ValueError("Không tìm thấy file phim.")
    data = json.loads(
        run(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path.resolve())],
            timeout=30,
        )
    )
    duration = float(data.get("format", {}).get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Không đọc được thời lượng phim.")
    return {
        "duration": duration,
        "has_audio": any(s.get("codec_type") == "audio" for s in data["streams"]),
        "has_video": any(s.get("codec_type") == "video" for s in data["streams"]),
    }


def tempo_filters(factor: float) -> str:
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("Tốc độ đọc không hợp lệ.")
    factors = []
    while factor > 2:
        factors.append(2.0)
        factor /= 2
    while factor < 0.5:
        factors.append(0.5)
        factor /= 0.5
    factors.append(factor)
    return ",".join(f"atempo={f:.8f}" for f in factors)


def extract_audio(source: Path, target: Path) -> None:
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source.resolve()),
            "-vn",
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(target),
        ]
    )


def export_video(
    source: Path, subtitles: Path, target: Path, narration: Path | None, original_volume: float, burn: bool
) -> None:
    info = probe(source)
    if not info["has_video"]:
        raise ValueError("File đã chọn không có hình ảnh video.")
    if target.exists() or target.resolve() == source.resolve():
        raise ValueError("File đích đã tồn tại. Chọn tên khác để giữ bản cũ.")
    if not 0 <= original_volume <= 1:
        raise ValueError("Âm lượng phim gốc phải nằm trong 0–100%.")
    # A private working directory keeps the filter filename literal, including on Windows.
    import tempfile

    with tempfile.TemporaryDirectory(prefix="may-export-") as temp:
        work = Path(temp)
        shutil.copyfile(subtitles, work / "captions.srt")
        partial = target.with_name(target.stem + f".{uuid.uuid4().hex[:12]}.partial.mp4")
        command = [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-n",
            "-i",
            str(source.resolve()),
        ]
        if narration:
            command += ["-i", str(narration.resolve())]
        sub_index = 2 if narration else 1
        if not burn:
            command += ["-i", "captions.srt"]
        command += ["-map", "0:v:0"]
        if narration:
            if info["has_audio"]:
                command += [
                    "-filter_complex",
                    f"[0:a:0]volume={original_volume}[bg];"
                    "[bg][1:a:0]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[mix]",
                    "-map",
                    "[mix]",
                ]
            else:
                command += ["-map", "1:a:0"]
        elif info["has_audio"]:
            command += ["-map", "0:a:0"]
        if burn:
            command += [
                "-vf",
                "subtitles=filename=captions.srt:force_style='FontName=Arial,FontSize=22,"
                "Outline=2,MarginV=24'",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
            ]
        else:
            command += [
                "-map",
                f"{sub_index}:0",
                "-c:s",
                "mov_text",
                "-metadata:s:s:0",
                "language=vie",
                "-disposition:s:0",
                "default",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "20",
            ]
        command += [
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            str(info["duration"]),
            "-movflags",
            "+faststart",
            str(partial.resolve()),
        ]
        try:
            run(command, timeout=max(3600, info["duration"] * 15), cwd=work)
            if target.exists():
                raise ValueError("Tên file đích vừa được sử dụng. Hãy chọn tên khác.")
            partial.rename(target)
        finally:
            partial.unlink(missing_ok=True)
