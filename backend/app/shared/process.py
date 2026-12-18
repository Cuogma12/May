import asyncio
import os
import signal
import subprocess

from app.core.errors import ServiceError


async def run_process(arguments: list[str], timeout: int) -> str:
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    process = await asyncio.create_subprocess_exec(
        *arguments, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **options
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout)
    except (TimeoutError, asyncio.CancelledError) as exc:
        if process.returncode is None:
            if os.name == "nt":
                # Kill only this owned process tree, including an active ffmpeg child.
                cleanup = await asyncio.create_subprocess_exec(
                    "taskkill", "/PID", str(process.pid), "/T", "/F",
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                await cleanup.wait()
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            await process.wait()
        if isinstance(exc, asyncio.CancelledError):
            raise
        raise ServiceError("Nguồn nhạc phản hồi quá lâu. Thử lại nhé.", 504) from exc
    if process.returncode:
        detail = stderr.decode(errors="replace").lower()
        if "ffmpeg" in detail and ("not found" in detail or "not installed" in detail):
            raise ServiceError("Máy chủ chưa có FFmpeg để xử lý âm thanh.", 503)
        raise ServiceError("Chưa lấy được bài này từ YouTube. Nguồn có thể đang chặn truy cập; thử bài khác hoặc thử lại sau.")
    return stdout.decode("utf-8", errors="replace")
