"""Use the public yt-dlp API; never implement site signatures or authentication bypasses."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .media import probe, require_tools

MAX_EPISODES = 500


def parse_links(text: str) -> list[str]:
    links = []
    for raw in re.findall(r"https?://[^\s<>\"'()\[\]]+", text):
        url = raw.rstrip(".,;，。；）)]}！!")
        parts = urlsplit(url)
        if parts.hostname not in {"douyin.com", "www.douyin.com", "v.douyin.com"}:
            raise ValueError("Chỉ nhận link douyin.com hoặc v.douyin.com.")
        if parts.username or parts.password or parts.port:
            raise ValueError("Link Douyin không hợp lệ.")
        modal = parse_qs(parts.query).get("modal_id", [])
        if modal and modal[0].isdigit():
            url = f"https://www.douyin.com/video/{modal[0]}"
        elif match := re.fullmatch(r"/video/(\d+)/?", parts.path):
            url = f"https://www.douyin.com/video/{match[1]}"
        elif parts.path.startswith(("/user", "/search", "/live")) or parts.path in {"", "/"}:
            raise ValueError("Hãy dán link video hoặc tuyển tập, không phải trang tác giả/tìm kiếm.")
        if url not in links:
            links.append(url)
    if not links:
        raise ValueError("Chưa tìm thấy link Douyin. Có thể dán cả đoạn chia sẻ từ Douyin.")
    if len(links) > MAX_EPISODES:
        raise ValueError(f"Mỗi hàng đợi tối đa {MAX_EPISODES} tập.")
    return links


class QuietLogger:
    # Do not leak signed media URLs, cookies or SDK diagnostics to UI/job manifests.
    def debug(self, _):
        pass

    def warning(self, _):
        pass

    def error(self, _):
        pass


def options(cookiefile: str = "") -> dict:
    result = {"quiet": True, "no_warnings": True, "logger": QuietLogger(), "socket_timeout": 25,
              "retries": 2, "fragment_retries": 2, "noplaylist": False}
    if cookiefile:
        if not Path(cookiefile).is_file():
            raise ValueError("Không tìm thấy file cookies đã chọn.")
        result["cookiefile"] = cookiefile
    return result


def friendly_error(error: Exception) -> RuntimeError:
    message = str(error).lower()
    if any(term in message for term in ("cookie", "login", "403", "captcha")):
        return RuntimeError("Douyin chưa cho phép tải link này. Kiểm tra link trong trình duyệt; "
                            "nếu cần đăng nhập, chọn file cookies Netscape của bạn rồi thử lại. "
                            "Nếu vẫn lỗi, bộ tải có thể chưa hỗ trợ link hiện tại.")
    return RuntimeError("Không tải/đọc được link Douyin này. Kiểm tra kết nối và link; "
                        "tuyển tập có thể chưa được bộ tải hỗ trợ. Bạn có thể nhập các link từng tập.")


def discover(links: list[str], cookiefile: str, report) -> list[dict]:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    result, seen = [], set()
    # Resolve a finite list only. Author pages never become an implicit whole-channel download.
    def collect(ydl, info, depth=0):
        if not info or depth > 8:
            raise ValueError("Danh sách tập không đầy đủ hoặc link chuyển hướng quá nhiều lần.")
        kind = info.get("_type", "video")
        if kind in {"playlist", "multi_video"}:
            count = 0
            for entry in info.get("entries") or []:
                collect(ydl, entry, depth + 1)
                count += 1
                if count > MAX_EPISODES:
                    raise ValueError(f"Tuyển tập vượt quá {MAX_EPISODES} tập.")
            expected = info.get("playlist_count") or info.get("n_entries")
            if not count or (expected is not None and int(expected) != count):
                raise ValueError("Chưa đọc đủ danh sách tuyển tập; không bắt đầu tải thiếu tập.")
            return
        if kind in {"url", "url_transparent"}:
            url = parse_links(info["url"])[0]
            return collect(ydl, ydl.extract_info(url, download=False, process=False), depth + 1)
        video_id = str(info.get("id", ""))
        if not video_id.isdigit():
            raise ValueError("Không nhận diện được mã tập Douyin.")
        if video_id not in seen:
            if len(result) >= MAX_EPISODES:
                raise ValueError(f"Mỗi hàng đợi tối đa {MAX_EPISODES} tập.")
            seen.add(video_id)
            result.append({"id": video_id, "title": str(info.get("title") or video_id),
                           "url": f"https://www.douyin.com/video/{video_id}",
                           "duration": info.get("duration")})

    try:
        with YoutubeDL(options(cookiefile)) as ydl:
            for i, url in enumerate(parse_links("\n".join(links))):
                report(f"Đọc danh sách Douyin: link {i + 1}/{len(links)}…", i / len(links))
                collect(ydl, ydl.extract_info(url, download=False, process=False))
    except DownloadError as error:
        raise friendly_error(error) from None
    if not result:
        raise ValueError("Không tìm thấy tập nào để tải.")
    return result


def download_episode(episode: dict, folder: Path, cookiefile: str, report) -> Path:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    require_tools()
    folder.mkdir(parents=True, exist_ok=True)

    def hook(data):
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            fraction = min(.99, data.get("downloaded_bytes", 0) / total) if total else 0
            report("Đang tải video…", fraction)

    settings = options(cookiefile) | {
        "noplaylist": True, "outtmpl": str(folder / "source.%(ext)s"),
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b", "merge_output_format": "mp4",
        "continuedl": True, "overwrites": False, "progress_hooks": [hook],
    }
    try:
        with YoutubeDL(settings) as ydl:
            info = ydl.extract_info(episode["url"], download=True)
    except DownloadError as error:
        raise friendly_error(error) from None
    if not info or info.get("_type", "video") != "video":
        raise RuntimeError("Link tập không trả về một video hoàn chỉnh.")
    files = [p for p in folder.glob("source.*") if p.suffix in {".mp4", ".mkv", ".webm", ".mov"}]
    if len(files) != 1:
        raise RuntimeError("Chưa có file video hoàn chỉnh sau khi tải; giữ file tạm để thử lại.")
    media = probe(files[0])
    if not media["has_video"] or not media["has_audio"]:
        raise RuntimeError("Video tải về thiếu hình hoặc âm thanh.")
    expected = info.get("duration")
    if expected and abs(media["duration"] - expected) > max(2, expected * .01):
        raise RuntimeError("Video tải về chưa đủ thời lượng; chưa đánh dấu tải xong.")
    return files[0].resolve()
