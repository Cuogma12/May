"""Run Tk on a separate Windows desktop which is never activated."""

import ctypes
import subprocess
import sys
import uuid
from ctypes import wintypes
from pathlib import Path


def isolated_windows_desktop(script=None, timeout=30):
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateDesktopW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    ]
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.CloseDesktop.restype = wintypes.BOOL
    name = "MayApkTest_" + uuid.uuid4().hex
    desktop = user32.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        startup = subprocess.STARTUPINFO()
        startup.lpDesktop = "winsta0\\" + name
        startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(script or Path(__file__).with_name("player_smoke.py")),
                "--child",
            ],
            startupinfo=startup,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        return result.returncode
    finally:
        user32.CloseDesktop(desktop)


if __name__ == "__main__":
    raise SystemExit(isolated_windows_desktop())
