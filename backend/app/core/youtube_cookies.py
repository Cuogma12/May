from contextlib import contextmanager
from http.cookiejar import LoadError, MozillaCookieJar
from pathlib import Path
from tempfile import TemporaryDirectory
import warnings

from app.core.errors import ServiceError


@contextmanager
def youtube_cookie_arguments(source: str):
    """yt-dlp writes its cookie jar: never pass the mounted secret directly."""
    if not source:
        yield []
        return
    with TemporaryDirectory(prefix="may-youtube-") as directory:
        target = Path(directory) / "cookies.txt"
        try:
            path = Path(source)
            if not path.is_file() or path.stat().st_size > 1024 * 1024:
                raise ValueError("Invalid cookie file")
            jar = MozillaCookieJar(str(path))
            # stdlib can warn with the offending cookie line on malformed input.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                jar.load(ignore_discard=True, ignore_expires=True)
            filtered = MozillaCookieJar(str(target))
            for cookie in jar:
                domain = cookie.domain.lstrip(".").lower()
                if domain == "youtube.com" or domain.endswith(".youtube.com"):
                    filtered.set_cookie(cookie)
            if not len(filtered):
                raise ValueError("No YouTube cookies")
            target.touch(mode=0o600)
            filtered.save(ignore_discard=True, ignore_expires=True)
        except (OSError, ValueError, LoadError):
            raise ServiceError("Cấu hình đăng nhập nguồn nhạc chưa hợp lệ.", 503) from None
        yield ["--cookies", str(target)]
