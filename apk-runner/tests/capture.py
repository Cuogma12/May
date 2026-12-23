"""Capture only our own test window via PrintWindow, never the user's desktop."""

import ctypes
import tkinter as tk
from ctypes import wintypes
from pathlib import Path


def capture(root, filename):
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    handle = ctypes.c_void_p
    u.GetAncestor.argtypes, u.GetAncestor.restype = [handle, wintypes.UINT], handle
    u.GetDC.argtypes, u.GetDC.restype = [handle], handle
    u.ReleaseDC.argtypes = [handle, handle]
    u.GetWindowRect.argtypes = [handle, ctypes.POINTER(wintypes.RECT)]
    u.PrintWindow.argtypes = [handle, handle, wintypes.UINT]
    g.CreateCompatibleDC.argtypes, g.CreateCompatibleDC.restype = [handle], handle
    g.CreateCompatibleBitmap.argtypes, g.CreateCompatibleBitmap.restype = (
        [handle, ctypes.c_int, ctypes.c_int],
        handle,
    )
    g.SelectObject.argtypes, g.SelectObject.restype = [handle, handle], handle
    g.DeleteObject.argtypes = [handle]
    g.DeleteDC.argtypes = [handle]
    g.GetDIBits.argtypes = [handle, handle, wintypes.UINT, wintypes.UINT, handle, handle, wintypes.UINT]
    hwnd = u.GetAncestor(root.winfo_id(), 2)
    rect = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    dc = u.GetDC(hwnd)
    memory = g.CreateCompatibleDC(dc)
    bitmap = g.CreateCompatibleBitmap(dc, width, height)
    old = g.SelectObject(memory, bitmap)
    try:
        if not u.PrintWindow(hwnd, memory, 2):
            raise RuntimeError("PrintWindow failed")
        import struct

        info = ctypes.create_string_buffer(
            struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        )
        pixels = ctypes.create_string_buffer(width * height * 4)
        if not g.GetDIBits(memory, bitmap, 0, height, pixels, info, 0):
            raise RuntimeError("GetDIBits failed")
        raw = pixels.raw
        rgb = bytearray(width * height * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = raw[2::4], raw[1::4], raw[0::4]
        ppm = f"P6\n{width} {height}\n255\n".encode() + rgb
        photo = tk.PhotoImage(master=root, data=ppm, format="PPM")
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        photo.write(str(path), format="png")
    finally:
        g.SelectObject(memory, old)
        g.DeleteObject(bitmap)
        g.DeleteDC(memory)
        u.ReleaseDC(hwnd, dc)
