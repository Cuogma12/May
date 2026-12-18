import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")


@dataclass(frozen=True)
class Settings:
    cache_dir: Path = field(default_factory=lambda: Path(os.getenv("MAY_CACHE_DIR", ".cache/audio")).resolve())
    static_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[3] / "frontend" / "dist")
    password: str = field(default_factory=lambda: os.getenv("APP_PASSWORD", ""))
    session_secret: str = field(default_factory=lambda: os.getenv("SESSION_SECRET", ""))
    secure_cookie: bool = field(default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() == "true")
    pot_provider_dir: str = field(default_factory=lambda: os.getenv("MAY_POT_PROVIDER_DIR", ""))
    youtube_player_clients: str = field(default_factory=lambda: os.getenv("MAY_YOUTUBE_PLAYER_CLIENTS", "mweb"))
    youtube_pot_policy: str = field(default_factory=lambda: os.getenv("MAY_YOUTUBE_POT_POLICY", "auto"))
    audio_format: str = field(default_factory=lambda: os.getenv("MAY_AUDIO_FORMAT", "m4a"))
    youtube_cookie_file: str = field(default_factory=lambda: os.getenv("MAY_YOUTUBE_COOKIE_FILE", ""))
    youtube_cookies_base64: str = field(default_factory=lambda: os.getenv("MAY_YOUTUBE_COOKIES_BASE64", ""), repr=False)
    cache_bytes: int = 256 * 1024 * 1024
    max_file_bytes: int = 48 * 1024 * 1024
    cache_ttl: int = 6 * 60 * 60
    download_timeout: int = 180
    max_duration: int = 30 * 60
