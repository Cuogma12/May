import asyncio
import json
import re
import shutil
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from collections import OrderedDict
from pathlib import Path

from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import ServiceError
from app.core.youtube_cookies import youtube_cookie_arguments
from app.shared.process import run_process

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class Track(BaseModel):
    id: str
    title: str
    artist: str
    duration: float
    artwork: str


def base_command() -> list[str]:
    command = [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-cache-dir", "--no-warnings",
               "--socket-timeout", "15", "--retries", "1", "--extractor-retries", "1"]
    if shutil.which("node"):
        command.extend(["--js-runtimes", "node"])
    return command


def audio_command(settings: Settings) -> list[str]:
    command = base_command()
    if not settings.pot_provider_dir:
        return command
    provider = Path(settings.pot_provider_dir).resolve()
    try:
        plugin_available = version("bgutil-ytdlp-pot-provider") == "2.0.2"
    except PackageNotFoundError:
        plugin_available = False
    if not plugin_available or not shutil.which("node") or not (provider / "build" / "generate_once.js").is_file():
        raise ServiceError("Máy chủ chưa sẵn sàng tạo xác minh nguồn nhạc.", 503)
    clients = settings.youtube_player_clients.split(",")
    if not clients or not all(client in {"mweb", "tv", "web_safari"} for client in clients):
        raise ServiceError("Cấu hình trình phát nguồn nhạc chưa hợp lệ.", 503)
    command.remove("--no-warnings")  # Capture provider failures privately for diagnostics.
    return command + [
        "--verbose",
        "--extractor-args", f"youtube:player_client={','.join(clients)};fetch_pot=always",
        "--extractor-args", f"youtubepot-bgutilscript:server_home={provider}",
    ]


class MusicService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.searches: OrderedDict[str, tuple[float, list[Track]]] = OrderedDict()
        self.pending: dict[str, asyncio.Task[Path]] = {}
        self.download_slots = asyncio.Semaphore(1)
        self.search_slots = asyncio.Semaphore(2)
        settings.cache_dir.mkdir(parents=True, exist_ok=True)

    async def search(self, query: str) -> list[Track]:
        query = " ".join(query.split())
        cached = self.searches.get(query.casefold())
        if cached and time.monotonic() - cached[0] < 300:
            return cached[1]
        async with self.search_slots:
            raw = await run_process(base_command() + ["--flat-playlist", "--dump-single-json", "--playlist-end", "12", "--", f"ytsearch12:{query}"], 40)
        try:
            entries = json.loads(raw).get("entries", [])
        except (ValueError, AttributeError) as exc:
            raise ServiceError("Nguồn tìm kiếm trả về dữ liệu không hợp lệ.") from exc
        tracks = []
        for entry in entries:
            if not entry or not VIDEO_ID.fullmatch(entry.get("id", "")):
                continue
            duration = entry.get("duration") or 0
            if duration <= 0 or duration > self.settings.max_duration or entry.get("live_status") == "is_live":
                continue
            tracks.append(Track(id=entry["id"], title=entry.get("title") or "Chưa có tên",
                                artist=entry.get("channel") or entry.get("uploader") or "YouTube",
                                duration=duration, artwork=f"https://i.ytimg.com/vi/{entry['id']}/hqdefault.jpg"))
        self.searches[query.casefold()] = (time.monotonic(), tracks)
        self.searches.move_to_end(query.casefold())
        while len(self.searches) > 40:
            self.searches.popitem(last=False)
        return tracks

    def prune(self, keep: Path | None = None):
        files = sorted(self.settings.cache_dir.glob("*.mp3"), key=lambda file: file.stat().st_mtime)
        total = sum(file.stat().st_size for file in files)
        for file in files:
            stat = file.stat()
            if file == keep or file.stem in self.pending:
                continue
            if total > self.settings.cache_bytes or time.time() - stat.st_mtime > self.settings.cache_ttl:
                try:
                    file.unlink()
                    total -= stat.st_size
                except PermissionError:
                    # Windows may still have an active FileResponse reader.
                    pass

    async def audio(self, video_id: str) -> Path:
        if not VIDEO_ID.fullmatch(video_id):
            raise ServiceError("Mã bài hát không hợp lệ.", 422)
        target = self.settings.cache_dir / f"{video_id}.mp3"
        if target.exists() and 0 < target.stat().st_size <= self.settings.max_file_bytes:
            target.touch()
            return target
        if video_id not in self.pending:
            if len(self.pending) >= 4:
                raise ServiceError("Máy chủ đang xử lý vài bài nhạc. Thử lại sau một lát nhé.", 503)
            task = asyncio.create_task(self._download(video_id, target))
            self.pending[video_id] = task

            def done(completed: asyncio.Task):
                self.pending.pop(video_id, None)
                if not completed.cancelled():
                    completed.exception()  # Retrieve errors even if the HTTP caller disconnected.

            task.add_done_callback(done)
        return await asyncio.shield(self.pending[video_id])

    async def _download(self, video_id: str, target: Path) -> Path:
        async with self.download_slots:
            self.prune()
            try:
                with youtube_cookie_arguments(self.settings.youtube_cookie_file, self.settings.youtube_cookies_base64) as cookie_args:
                    await run_process(audio_command(self.settings) + cookie_args + [
                        "--no-playlist", "--max-filesize", str(self.settings.max_file_bytes),
                        "--match-filters", f"!is_live & duration <= {self.settings.max_duration}",
                        "-f", "bestaudio/best", "--extract-audio", "--audio-format", "mp3", "--audio-quality", "5",
                        "--no-progress", "--no-part", "--no-overwrites",
                        "-o", str(self.settings.cache_dir / f"{video_id}.%(ext)s"),
                        "--", f"https://www.youtube.com/watch?v={video_id}",
                    ], self.settings.download_timeout)
                if not target.exists() or not 0 < target.stat().st_size <= self.settings.max_file_bytes:
                    raise ServiceError("Bài nhạc quá dài, quá lớn hoặc chưa tải được. Hãy thử bài khác.", 422)
                self.prune(keep=target)
                return target
            except BaseException:
                for file in self.settings.cache_dir.glob(f"{video_id}.*"):
                    file.unlink(missing_ok=True)
                raise

    async def close(self):
        tasks = list(self.pending.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
