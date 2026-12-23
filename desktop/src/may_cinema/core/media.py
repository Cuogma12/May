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
    video = next((s for s in data["streams"] if s.get("codec_type") == "video"), {})
    width, height = video.get("width", 0), video.get("height", 0)
    rotation = next(
        (side["rotation"] for side in video.get("side_data_list", []) if "rotation" in side),
        video.get("tags", {}).get("rotate", 0),
    )
    if round(float(rotation)) % 180 == 90:
        width, height = height, width
    return {
        "duration": duration,
        "has_audio": any(s.get("codec_type") == "audio" for s in data["streams"]),
        "has_video": any(s.get("codec_type") == "video" for s in data["streams"]),
        "width": width,
        "height": height,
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


def branding_asset() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "logo-may-sub.png"


def default_cleanup(burn: bool = True) -> dict:
    result = {
        "branding": {"width": 16, "corner": "tr", "margin": 2},
        "logo_mode": "delogo",
        "logos": [{"x": .3, "y": .5, "width": 15.5, "height": 10.5}],
    }
    if burn:
        result["subtitle_band"] = {"height": 12, "bottom": 5, "mode": "blur"}
    return result


def video_encoding_args(video_bitrate_mbps: float | None = None) -> list[str]:
    args = ["-c:v", "libx264", "-preset", "fast"]
    if video_bitrate_mbps is None:
        return args + ["-crf", "18"]
    if isinstance(video_bitrate_mbps, bool):
        raise ValueError("Bitrate video phải là số từ 0.25 đến 80 Mbps.")
    rate = float(video_bitrate_mbps)
    if not math.isfinite(rate) or not .25 <= rate <= 80:
        raise ValueError("Bitrate video phải từ 0.25 đến 80 Mbps.")
    return args + ["-b:v", f"{rate:g}M", "-maxrate", f"{rate * 1.5:g}M", "-bufsize", f"{rate * 3:g}M"]


def write_ass_captions(source: Path, target: Path, width: int, height: int, cleanup: dict) -> None:
    from .subtitles import parse_srt

    cues = parse_srt(source.read_text(encoding="utf-8-sig"))
    band = cleanup.get("subtitle_band")
    size = max(14, round(min(height * .05, height * float(band["height"]) / 100 * .38))) if band else max(14, round(height * .05))
    alignment, margin = (5, 0) if band else (2, round(height * .035))
    header = (
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\nWrapStyle: 0\n"
        "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,Arial,{size},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,"
        f"{max(1, round(height / 360))},0,{alignment},{round(width * .04)},{round(width * .04)},{margin},1\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )

    def stamp(seconds):
        value = round(seconds * 100)
        hours, value = divmod(value, 360000)
        minutes, value = divmod(value, 6000)
        seconds, fraction = divmod(value, 100)
        return f"{hours}:{minutes:02}:{seconds:02}.{fraction:02}"

    lines = []
    for cue in cues:
        # Dialogue is data, never ASS override commands.
        text = cue.text.replace("\\", "＼").replace("{", "｛").replace("}", "｝").replace("\n", r"\N")
        position = ""
        if band:
            center = round(height * (1 - (float(band["bottom"]) + float(band["height"]) / 2) / 100))
            position = r"{\pos(" + f"{width // 2},{center}" + ")}"
        lines.append(f"Dialogue: 0,{stamp(cue.start)},{stamp(cue.end)},Default,,0,0,0,,{position}{text}\n")
    target.write_text(header + "".join(lines), encoding="utf-8")


def export_video(
    source: Path, subtitles: Path, target: Path, narration: Path | None, original_volume: float, burn: bool,
    cleanup: dict | None = None,
    video_bitrate_mbps: float | None = None,
) -> None:
    encoding = video_encoding_args(video_bitrate_mbps)
    info = probe(source)
    cleanup = default_cleanup(burn) if cleanup is None else cleanup
    video_filters = cleanup_filters(cleanup, burn, info["width"], info["height"])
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
        if burn:
            write_ass_captions(subtitles, work / "captions.ass", info["width"], info["height"], cleanup)
        if cleanup.get("branding"):
            logo = branding_asset()
            if not logo.is_file():
                raise ValueError("Thiếu ảnh logo MÂY SUB trong ứng dụng. Chạy lại bộ cài/cập nhật.")
            shutil.copyfile(logo, work / "branding.png")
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
            command += ["-vf", ",".join(video_filters)]
        else:
            if video_filters:
                command += ["-vf", ",".join(video_filters)]
            command += [
                "-map",
                f"{sub_index}:0",
                "-c:s",
                "mov_text",
                "-metadata:s:s:0",
                "language=vie",
                "-disposition:s:0",
                "default",
            ]
        command += encoding
        command += [
            "-pix_fmt",
            "yuv420p",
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


def cleanup_filters(cleanup: dict | None, burn: bool, frame_width: int = 0, frame_height: int = 0) -> list[str]:
    cleanup = cleanup or {}
    filters = []
    mode = cleanup.get("logo_mode", "black")
    if mode not in {"black", "delogo"}:
        raise ValueError("Cách xử lý logo không được hỗ trợ.")
    band = cleanup.get("subtitle_band")
    band_filter = None
    if band:
        if not burn:
            raise ValueError("Bật gắn phụ đề cứng để đặt vietsub lên vùng che chữ gốc.")
        height, bottom = float(band["height"]), float(band["bottom"])
        if not all(math.isfinite(v) for v in (height, bottom)) or not (
            0 < height <= 100 and bottom >= 0 and bottom + height <= 100 + 1e-6
        ):
            raise ValueError("Vùng che phụ đề phải nằm trong khung hình.")
        band_mode = band.get("mode", "black")  # Preserve explicit older black-band projects.
        if band_mode == "blur":
            if frame_width < 4 or frame_height < 4:
                raise ValueError("Không đọc được kích thước phim để blur chữ gốc.")
            # Even pixel coordinates avoid chroma shifts when compositing YUV420 video.
            h = max(2, min(frame_height, round(frame_height * height / 200) * 2))
            y = max(0, min(frame_height - h, round(frame_height * (100 - bottom - height) / 200) * 2))
            radius = max(1, min(24, h // 4, frame_width // 4))
            band_filter = (
                f"split[maybase][mayband];[mayband]crop=iw:{h}:0:{y},"
                f"boxblur=luma_radius={radius}:luma_power=3:chroma_radius={radius // 2}:chroma_power=3[mayblur];"
                f"[maybase][mayblur]overlay=x=0:y={y}:format=auto"
            )
        elif band_mode == "black":
            band_filter = (
                f"drawbox=x=0:y=ih*{1 - (bottom + height) / 100:.8f}:w=iw:"
                f"h=ih*{height / 100:.8f}:color=black:t=fill"
            )
        else:
            raise ValueError("Cách che phụ đề không được hỗ trợ.")
    for rect in cleanup.get("logos", []):
        x, y, width, height = (float(rect[key]) for key in ("x", "y", "width", "height"))
        if not all(math.isfinite(v) for v in (x, y, width, height)) or not (
            0 <= x < 100 and 0 <= y < 100 and width > 0 and height > 0
            and x + width <= 100 + 1e-6 and y + height <= 100 + 1e-6
        ):
            raise ValueError("Vùng che logo phải nằm trong khung hình.")
        if mode == "delogo":
            if frame_width < 4 or frame_height < 4:
                raise ValueError("Không đọc được kích thước phim để xóa logo.")
            # delogo needs a border of surrounding pixels to interpolate the selected area.
            left = max(1, min(frame_width - 3, math.floor(x * frame_width / 100)))
            top = max(1, min(frame_height - 3, math.floor(y * frame_height / 100)))
            right = max(left + 1, min(frame_width - 1, math.ceil((x + width) * frame_width / 100)))
            bottom = max(top + 1, min(frame_height - 1, math.ceil((y + height) * frame_height / 100)))
            filters.append(f"delogo=x={left}:y={top}:w={right - left}:h={bottom - top}:show=0")
        else:
            filters.append(
                f"drawbox=x=iw*{x / 100:.8f}:y=ih*{y / 100:.8f}:"
                f"w=iw*{width / 100:.8f}:h=ih*{height / 100:.8f}:color=black:t=fill"
            )
    if band_filter:
        filters.append(band_filter)
    branding = cleanup.get("branding")
    if branding:
        width = float(branding.get("width", 16))
        margin = float(branding.get("margin", 2))
        corner = branding.get("corner", "tr")
        if (not all(math.isfinite(v) for v in (width, margin)) or not 4 <= width <= 40
                or not 0 <= margin <= 15 or corner not in {"tl", "tr", "bl", "br"}):
            raise ValueError("Kích thước hoặc vị trí logo MÂY SUB không hợp lệ.")
        if frame_width < 4:
            raise ValueError("Không đọc được kích thước phim để gắn logo.")
        pixels = max(2, round(frame_width * width / 200) * 2)
        x = f"W-w-W*{margin / 100:.6f}" if corner.endswith("r") else f"W*{margin / 100:.6f}"
        y = f"H-h-H*{margin / 100:.6f}" if corner.startswith("b") else f"H*{margin / 100:.6f}"
        filters.append(
            f"null[mayclean];movie=filename=branding.png,scale={pixels}:-1,format=rgba[maybrand];"
            f"[mayclean][maybrand]overlay=x={x}:y={y}:format=auto"
        )
    if burn:
        filters.append("ass=filename=captions.ass")
    return filters
