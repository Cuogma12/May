import asyncio
import json
import logging
import re
import shutil
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from collections import OrderedDict
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import ServiceError
from app.core.youtube_cookies import youtube_cookie_arguments
from app.shared.process import run_process

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
logger = logging.getLogger("uvicorn.error")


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
    if settings.youtube_pot_policy not in {"auto", "always"}:
        raise ServiceError("Cấu hình xác minh nguồn nhạc chưa hợp lệ.", 503)
    command.remove("--no-warnings")  # Capture provider failures privately for diagnostics.
    return command + [
        "--verbose",
        "--extractor-args", f"youtube:player_client={','.join(clients)};fetch_pot={settings.youtube_pot_policy}",
        "--extractor-args", f"youtubepot-bgutilscript:server_home={provider}",
    ]


class MusicService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.searches: OrderedDict[str, tuple[float, list[Track]]] = OrderedDict()
        self.pending: dict[str, asyncio.Task[Path]] = {}
        self.failures: OrderedDict[str, ServiceError] = OrderedDict()
        self.download_slots = asyncio.Semaphore(1)
        self.search_slots = asyncio.Semaphore(2)
        settings.cache_dir.mkdir(parents=True, exist_ok=True)

    async def search(self, query: str) -> list[Track]:
        query = " ".join(query.split())
        cached = self.searches.get(query.casefold())
        if cached and time.monotonic() - cached[0] < 300:
            return cached[1]
        try:
            # Include queueing in the deadline, not only the subprocess itself.
            async with asyncio.timeout(45):
                async with self.search_slots:
                    raw = await run_process(base_command() + ["--flat-playlist", "--dump-single-json", "--playlist-end", "12", "--", f"ytsearch12:{query}"], 40)
        except TimeoutError:
            raise ServiceError("Tìm kiếm đang quá tải. Thử lại sau một lát nhé.", 504) from None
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
        files = sorted((file for file in self.settings.cache_dir.iterdir() if file.is_file() and file.suffix in {".mp3", ".m4a"}),
                       key=lambda file: file.stat().st_mtime)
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

    def target(self, video_id: str) -> Path:
        if not VIDEO_ID.fullmatch(video_id):
            raise ServiceError("Mã bài hát không hợp lệ.", 422)
        if self.settings.audio_format not in {"mp3", "m4a"}:
            raise ServiceError("Cấu hình định dạng âm thanh chưa hợp lệ.", 503)
        return self.settings.cache_dir / f"{video_id}.{self.settings.audio_format}"

    def cached_audio(self, video_id: str) -> Path | None:
        target = self.target(video_id)
        for cached in (target, target.with_suffix(".mp3" if target.suffix == ".m4a" else ".m4a")):
            if cached.exists() and 0 < cached.stat().st_size <= self.settings.max_file_bytes:
                cached.touch()
                return cached
        return None

    def prepare(self, video_id: str) -> bool:
        if self.cached_audio(video_id):
            return True
        if video_id not in self.pending:
            if len(self.pending) >= 4:
                raise ServiceError("Máy chủ đang xử lý vài bài nhạc. Thử lại sau một lát nhé.", 503)
            self.failures.pop(video_id, None)
            task = asyncio.create_task(self._download(video_id, self.target(video_id)))
            self.pending[video_id] = task

            def done(completed: asyncio.Task):
                self.pending.pop(video_id, None)
                if not completed.cancelled():
                    error = completed.exception()
                    if error:
                        self.failures[video_id] = ServiceError(error.message, error.status) if isinstance(error, ServiceError) else ServiceError("Chưa chuẩn bị được bài nhạc. Thử lại nhé.")
                        while len(self.failures) > 40:
                            self.failures.popitem(last=False)

            task.add_done_callback(done)
        return False

    def preparation_status(self, video_id: str) -> bool:
        if self.cached_audio(video_id):
            return True
        if video_id in self.pending:
            return False
        if video_id in self.failures:
            error = self.failures[video_id]
            raise ServiceError(error.message, error.status)
        raise ServiceError("Phiên chuẩn bị bài đã dừng. Chạm phát để thử lại nhé.", 409)

    async def audio(self, video_id: str) -> Path:
        if self.prepare(video_id):
            return self.cached_audio(video_id)
        return await asyncio.shield(self.pending[video_id])

    async def _download(self, video_id: str, target: Path) -> Path:
        async with self.download_slots:
            started = time.monotonic()
            self.prune()
            try:
                with TemporaryDirectory(prefix=f".{video_id}-", dir=self.settings.cache_dir) as staging:
                    staged = Path(staging) / target.name
                    with youtube_cookie_arguments(self.settings.youtube_cookie_file, self.settings.youtube_cookies_base64) as cookie_args:
                        await run_process(audio_command(self.settings) + cookie_args + [
                            "--no-playlist", "--max-filesize", str(self.settings.max_file_bytes),
                            "--match-filters", f"!is_live & duration <= {self.settings.max_duration}",
                            "-f", "bestaudio[ext=m4a]/bestaudio/best" if target.suffix == ".m4a" else "bestaudio/best",
                            "--extract-audio", "--audio-format", target.suffix[1:], "--audio-quality", "5",
                            "--concurrent-fragments", "4",
                            "--no-progress", "--no-part", "--no-overwrites",
                            "-o", str(Path(staging) / f"{video_id}.%(ext)s"),
                            "--", f"https://www.youtube.com/watch?v={video_id}",
                        ], self.settings.download_timeout)
                    if not staged.exists() or not 0 < staged.stat().st_size <= self.settings.max_file_bytes:
                        raise ServiceError("Bài nhạc quá dài, quá lớn hoặc chưa tải được. Hãy thử bài khác.", 422)
                    staged.replace(target)
                self.prune(keep=target)
                logger.info("music_audio_ready format=%s elapsed_s=%.2f", target.suffix[1:], time.monotonic() - started)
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
