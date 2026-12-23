"""Win32 child-window host for scrcpy, keeping game rendering/input native."""

from __future__ import annotations

import ctypes
import subprocess
import tempfile
import time
import uuid
from ctypes import wintypes

from .core import RunnerError
from .runtime import NO_WINDOW, Runtime


def dpi_awareness():
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass


class GameView:
    def __init__(self, frame):
        self.frame = frame
        self.process = None
        self.hwnd = None
        self.log = None
        self.generation = 0
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._api()
        frame.bind("<Configure>", lambda event: self.resize())

    def _api(self):
        u = self.user32
        u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u.FindWindowW.restype = wintypes.HWND
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
        u.SetParent.restype = wintypes.HWND
        u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        u.SetWindowPos.restype = wintypes.BOOL
        u.SetFocus.argtypes = [wintypes.HWND]
        u.SetFocus.restype = wintypes.HWND

    def start(self, runtime: Runtime, ready, failed):
        self.stop()
        self.generation += 1
        generation = self.generation
        title = "MayGame_" + uuid.uuid4().hex
        command, env = runtime.stream_command(title)
        self.log = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(
                command, env=env, stdout=self.log, stderr=self.log, creationflags=NO_WINDOW
            )
        except OSError as exc:
            self.stop()
            raise RunnerError("Không mở được thành phần hiển thị game.") from exc
        deadline = time.monotonic() + 25

        def poll():
            if generation != self.generation:
                return
            if self.process.poll() is not None or time.monotonic() > deadline:
                self.log.seek(0)
                detail = self.log.read().decode("utf-8", "replace")[-1500:]
                self.stop()
                failed(RunnerError("Không hiển thị được game trong player.\n" + detail))
                return
            hwnd = self.user32.FindWindowW(None, title)
            pid = wintypes.DWORD()
            if hwnd:
                self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if hwnd and pid.value == self.process.pid:
                ctypes.set_last_error(0)
                old = self.user32.SetParent(hwnd, self.frame.winfo_id())
                error = ctypes.get_last_error()
                if not old and error:
                    self.stop()
                    failed(RunnerError(f"Windows từ chối nhúng cửa sổ game (mã {error})."))
                    return
                style = self.user32.GetWindowLongPtrW(hwnd, -16)
                style = (style & ~(0x80000000 | 0x00C00000 | 0x00040000 | 0x00080000)) | 0x40000000
                self.user32.SetWindowLongPtrW(hwnd, -16, style)
                self.hwnd = hwnd
                self.resize()
                ready()
                self._watch(generation, failed)
                return
            self.frame.after(100, poll)

        self.frame.after(100, poll)

    def _watch(self, generation, failed):
        if generation != self.generation:
            return
        if self.process.poll() is not None:
            self.stop()
            failed(RunnerError("Kết nối màn hình Android đã đóng. Bấm chơi lại để kết nối."))
            return
        self.frame.after(1000, lambda: self._watch(generation, failed))

    def resize(self):
        if self.hwnd:
            self.user32.SetWindowPos(
                self.hwnd,
                None,
                0,
                0,
                max(1, self.frame.winfo_width()),
                max(1, self.frame.winfo_height()),
                0x0040 | 0x0020 | 0x0010 | 0x0004,
            )

    def focus(self):
        if self.hwnd:
            self.user32.SetFocus(self.hwnd)

    def stop(self):
        self.generation += 1
        self.hwnd = None
        process, self.process = self.process, None
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        if self.log:
            self.log.close()
            self.log = None
