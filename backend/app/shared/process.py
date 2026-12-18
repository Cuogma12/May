import asyncio
import logging
import os
import signal
import subprocess

from app.core.errors import ServiceError

logger = logging.getLogger("uvicorn.error")


def source_error(detail: str) -> tuple[str, str, int]:
    if "ffmpeg" in detail and ("not found" in detail or "not installed" in detail):
        return "ffmpeg_missing", "Máy chủ chưa có FFmpeg để xử lý âm thanh.", 503
    if "sign in to confirm" in detail or "not a bot" in detail or "not a robot" in detail:
        return "source_bot_verification", "YouTube đang yêu cầu xác minh truy cập từ máy chủ này. Hiện chưa phát được bài nhạc từ nguồn.", 502
    if "http error 403" in detail or "403 forbidden" in detail:
        return "source_forbidden", "Nguồn nhạc từ chối truy cập âm thanh trên máy chủ này. Hãy thử lại sau.", 502
    if "no supported javascript runtime" in detail or "no module named" in detail:
        return "runtime_missing", "Máy chủ thiếu thành phần xử lý nguồn nhạc.", 503
    if "requested format is not available" in detail:
        return "source_no_formats", "Nguồn hiện chưa cung cấp định dạng âm thanh có thể phát cho bài này.", 502
    return "source_unavailable", "Chưa lấy được bài này từ YouTube. Nguồn có thể đang chặn truy cập; thử bài khác hoặc thử lại sau.", 502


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
        category, message, status = source_error(detail)
        # Never log raw stderr, media URLs, cookies or caller credentials.
        flow = (stdout.decode(errors="replace") + "\n" + detail).lower()
        logger.warning(
            "music_source_failure category=%s exit_code=%s pot_provider_loaded=%s pot_requested=%s pot_retrieved=%s pot_error=%s",
            category, process.returncode, "bgutil:script-node-2.0.2 (external)" in flow,
            "po token" in flow and "generating a " in flow,
            any(f"retrieved a {context} po token" in flow for context in ("player", "gvs", "subs")),
            any(marker in flow for marker in ("get_pot_via_script failed", "failed to check script version", "failed while generating pot")),
        )
        raise ServiceError(message, status)
    flow = (stdout.decode(errors="replace") + "\n" + stderr.decode(errors="replace")).lower()
    if "bgutil:script-node-2.0.2 (external)" in flow:
        logger.info("music_source_success pot_provider_loaded=True pot_requested=%s",
                    "po token" in flow and "generating a " in flow)
    return stdout.decode("utf-8", errors="replace")
