from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from tkinter import filedialog, messagebox, simpledialog, ttk

from .core import Apk, RunnerError, Settings, settings_path
from .embed import GameView, dpi_awareness
from .runtime import Library, Runtime

BG, PANEL, CARD = "#121019", "#1b1726", "#252032"
TEXT, MUTED, ACCENT = "#f1edf9", "#aaa0ba", "#c2a7ff"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Mây Player")
        root.geometry("1160x740")
        root.minsize(920, 620)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.settings_file = settings_path()
        self.settings = Settings.load(self.settings_file)
        self.runtime = Runtime(self.settings, self.settings_file.parent)
        self.library = Library(self.settings_file.parent)
        self.events: Queue = Queue()
        self.busy = self.closing = self.cleaning = self.fullscreen = False
        self.attaching = False
        self.buttons = []
        self.current = ""
        self.status = tk.StringVar(value="Sẵn sàng · Cài APK để thêm game")
        self.query = tk.StringVar()
        self.tab = tk.StringVar()
        self._style()
        self._build()
        self.view = GameView(self.game_host)
        self.query.trace_add("write", lambda *_: self.render_library())
        root.bind("<F11>", lambda _: self.toggle_fullscreen())
        root.bind("<Escape>", lambda _: self.toggle_fullscreen() if self.fullscreen else None)
        root.after(100, self.poll)
        self.render_library()

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
        style.configure("TButton", padding=(14, 9), background=CARD, foreground=TEXT, borderwidth=0)
        style.map(
            "TButton",
            background=[("active", "#3b3051"), ("disabled", "#211b2d")],
            foreground=[("disabled", "#72687f")],
        )
        style.configure("Accent.TButton", background=ACCENT, foreground="#1c142b")
        style.map("Accent.TButton", background=[("active", "#d5c2ff"), ("disabled", "#514460")])
        style.configure("TEntry", fieldbackground=CARD, foreground=TEXT, insertcolor=TEXT, padding=8)
        style.configure(
            "Vertical.TScrollbar",
            background=CARD,
            troughcolor=BG,
            arrowcolor=MUTED,
            borderwidth=0,
            lightcolor=CARD,
            darkcolor=CARD,
        )
        style.map("Vertical.TScrollbar", background=[("active", "#4d3b65")])

    def label(self, parent, text="", size=10, color=TEXT, bg=BG, **kwargs):
        return tk.Label(parent, text=text, bg=bg, fg=color, font=("Segoe UI", size), **kwargs)

    def button(self, parent, text, command, accent=False):
        button = ttk.Button(
            parent, text=text, command=command, style="Accent.TButton" if accent else "TButton"
        )
        self.buttons.append(button)
        if self.busy:
            button.configure(state="disabled")
        return button

    def _build(self):
        bar = tk.Frame(self.root, bg=PANEL)
        bar.pack(fill="x")
        self.label(bar, "MÂY", 20, ACCENT, PANEL).pack(side="left", padx=(22, 12), pady=12)
        self.label(bar, "PLAYER", 10, MUTED, PANEL).pack(side="left", padx=(0, 28))
        self.button(bar, "⌂  Thư viện", self.home).pack(side="left", pady=10)
        self.label(bar, textvariable=self.tab, bg=PANEL, color=MUTED).pack(side="left", padx=18)
        self.button(bar, "+  Cài APK", self.choose_apk, True).pack(side="right", padx=18)
        footer = tk.Frame(self.root, bg=PANEL)
        footer.pack(side="bottom", fill="x")
        self.label(footer, textvariable=self.status, color=MUTED, bg=PANEL, anchor="w", wraplength=950).pack(
            fill="x", padx=18, pady=9
        )
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True)
        sidebar = tk.Frame(body, bg=PANEL, width=170)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        self.label(sidebar, "KHÔNG GIAN CỦA BẠN", 8, MUTED, PANEL).pack(anchor="w", padx=15, pady=(24, 12))
        for text, command in (
            ("Game của tôi", self.home),
            ("Làm mới thư viện", self.refresh_library),
            ("Cài đặt", self.configure),
            ("Hướng dẫn", self.help),
        ):
            self.button(sidebar, text, command).pack(fill="x", padx=10, pady=4)
        self.button(sidebar, "Tắt Android nền", self.stop_android).pack(
            side="bottom", fill="x", padx=10, pady=15
        )
        self.label(sidebar, "Android chạy nền\nChơi ngay trong player", 9, MUTED, PANEL, justify="left").pack(
            side="bottom", anchor="w", padx=15, pady=6
        )
        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        self.home_panel = tk.Frame(self.content, bg=BG)
        self.home_panel.pack(fill="both", expand=True)
        hero = tk.Frame(self.home_panel, bg="#2b2040", padx=28, pady=23)
        hero.pack(fill="x", padx=24, pady=(24, 20))
        self.label(hero, "Game Android. Góc chơi riêng.", 22, bg="#2b2040").pack(anchor="w")
        self.label(hero, "Thêm APK của bạn và bắt đầu chơi ngay tại đây.", 11, "#c3b6d7", "#2b2040").pack(
            anchor="w", pady=(7, 14)
        )
        self.button(hero, "＋ Thêm game từ APK", self.choose_apk, True).pack(anchor="w")
        search = tk.Frame(self.home_panel, bg=BG)
        search.pack(fill="x", padx=24, pady=(0, 14))
        self.label(search, "Thư viện game", 16).pack(side="left")
        ttk.Entry(search, textvariable=self.query, width=28).pack(side="right")
        self.label(search, "Tìm game  ", color=MUTED).pack(side="right")
        scroller = tk.Frame(self.home_panel, bg=BG)
        scroller.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self.canvas = tk.Canvas(scroller, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(scroller, orient="vertical", command=self.canvas.yview)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.cards = tk.Frame(self.canvas, bg=BG)
        self.cards_id = self.canvas.create_window((0, 0), window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.cards_id, width=e.width))
        self.game_panel = tk.Frame(self.content, bg="#08070c")
        tools = tk.Frame(self.game_panel, bg=PANEL)
        tools.pack(side="right", fill="y")
        for text, action in (
            ("↶", lambda: self.android_key("4")),
            ("⌂", self.home),
            ("⛶", self.toggle_fullscreen),
            ("Ảnh", self.screenshot),
            ("Dừng", self.stop_game),
        ):
            self.button(tools, text, action).pack(padx=5, pady=6)
        self.game_host = tk.Frame(self.game_panel, bg="#08070c")
        self.game_host.pack(fill="both", expand=True)

    def set_busy(self, value):
        self.busy = value
        for button in self.buttons:
            if button.winfo_exists():
                button.configure(state="disabled" if value else "normal")

    def task(self, label, work, done=None):
        if self.busy or self.closing:
            return
        self.set_busy(True)
        self.status.set(label)

        def worker():
            try:
                self.events.put(("done", work(), done))
            except Exception as exc:
                self.events.put(("error", exc, None))

        threading.Thread(target=worker, daemon=True).start()

    def progress(self, text):
        self.events.put(("progress", text, None))

    def poll(self):
        try:
            while True:
                kind, value, callback = self.events.get_nowait()
                if kind == "progress":
                    self.status.set(value)
                    continue
                self.set_busy(False)
                if not self.closing:
                    if kind == "error":
                        self.error(value)
                    elif callback:
                        try:
                            callback(value)
                        except Exception as exc:
                            self.error(exc)
        except Empty:
            pass
        if self.closing:
            if self.cleaning and not self.busy:
                self.root.destroy()
                return
            if not self.busy and not self.cleaning:
                self.cleaning = True
                self.set_busy(True)

                def cleanup():
                    try:
                        self.runtime.stop()
                    finally:
                        self.events.put(("done", None, None))

                threading.Thread(target=cleanup, daemon=True).start()
        self.root.after(100, self.poll)

    def error(self, error):
        self.status.set("Chưa hoàn tất · " + str(error).splitlines()[0])
        messagebox.showerror("Mây Player", str(error), parent=self.root)

    def render_library(self):
        self.buttons = [
            b for b in self.buttons if b.winfo_exists() and not str(b).startswith(str(self.cards) + ".")
        ]
        for widget in self.cards.winfo_children():
            widget.destroy()
        values = [
            (p, n) for p, n in self.library.names.items() if self.query.get().lower() in (n + p).lower()
        ]
        if not values:
            self.label(self.cards, "Chưa có game phù hợp. Bấm “Cài APK” để thêm game.", 12, MUTED).pack(
                pady=38
            )
            return
        for column in range(3):
            self.cards.columnconfigure(column, weight=1, uniform="cards")
        for index, (package, name) in enumerate(sorted(values, key=lambda item: item[1].lower())):
            card = tk.Frame(self.cards, bg=CARD, padx=16, pady=16)
            card.grid(row=index // 3, column=index % 3, sticky="nsew", padx=(0, 12), pady=(0, 12))
            self.label(card, name[:2].upper(), 25, ACCENT, "#3b2b55", width=3).pack(anchor="w")
            self.label(card, name, 12, bg=CARD, anchor="w", wraplength=190).pack(fill="x", pady=(12, 3))
            self.label(card, package, 8, MUTED, CARD, anchor="w", wraplength=190).pack(fill="x")
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", pady=(14, 0))
            self.button(row, "▶ Chơi", lambda p=package: self.play(p), True).pack(side="left")
            self.button(row, "⋯", lambda p=package: self.game_menu(p)).pack(side="right")

    def choose_apk(self):
        filename = filedialog.askopenfilename(
            parent=self.root, title="Thêm game Android", filetypes=[("Android APK", "*.apk")]
        )
        if filename:
            self.install(filename)

    def install(self, filename):
        def work():
            apk = Apk.read(filename)
            self.runtime.ensure(self.progress)
            self.progress("Đang cài game…")
            self.runtime.adb().install(self.runtime.serial, apk)
            return apk.package, apk.path.stem

        def done(result):
            package, name = result
            self.library.add(package, name)
            self.render_library()
            self.play(package)

        self.task("Đang chuẩn bị game…", work, done)

    def play(self, package):
        def work():
            self.runtime.ensure(self.progress)
            self.progress("Đang mở game…")
            self.runtime.adb().launch(self.runtime.serial, package)

        def done(_):
            self.current = package
            self.home_panel.pack_forget()
            self.game_panel.pack(fill="both", expand=True)
            self.tab.set(self.library.names.get(package, package))
            self.root.update_idletasks()
            self.set_busy(True)
            self.attaching = True
            self.status.set("Đang kết nối màn hình game…")

            def ready():
                self.attaching = False
                self.set_busy(False)
                if self.closing:
                    self.view.stop()
                else:
                    self.status.set("Đang chơi · Chuột và bàn phím · F11 toàn màn hình")

            def failed(error):
                self.attaching = False
                self.set_busy(False)
                if not self.closing:
                    self.home()
                    self.error(error)

            try:
                self.view.start(self.runtime, ready, failed)
            except Exception:
                self.attaching = False
                self.set_busy(False)
                self.home()
                raise

        self.task("Đang chuẩn bị Android…", work, done)

    def home(self):
        if self.busy:
            return
        self.view.stop()
        self.game_panel.pack_forget()
        self.home_panel.pack(fill="both", expand=True)
        self.tab.set("")
        self.status.set("Thư viện · Android đang chạy nền" if self.runtime.serial else "Sẵn sàng")

    def refresh_library(self):
        def work():
            self.runtime.ensure(self.progress)
            return self.runtime.adb().packages(self.runtime.serial)

        def done(packages):
            old = self.library.names
            self.library.names = {p: old.get(p, p.split(".")[-1]) for p in packages}
            self.library.save()
            self.render_library()
            self.status.set(f"Đã cập nhật {len(packages)} app")

        self.task("Đang làm mới thư viện…", work, done)

    def game_menu(self, package):
        menu = tk.Menu(self.root, tearoff=False, bg=CARD, fg=TEXT)
        menu.add_command(label="Đổi tên", command=lambda: self.rename(package))
        menu.add_command(label="Gỡ game và dữ liệu…", command=lambda: self.uninstall(package))
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def rename(self, package):
        name = simpledialog.askstring(
            "Đổi tên game", "Tên hiển thị:", initialvalue=self.library.names[package], parent=self.root
        )
        if name and name.strip():
            self.library.add(package, name.strip())
            self.render_library()

    def uninstall(self, package):
        if not messagebox.askyesno(
            "Gỡ game?", f"Gỡ {self.library.names[package]}?\nDữ liệu game cục bộ sẽ bị xóa.", parent=self.root
        ):
            return
        self.home()

        def work():
            self.runtime.ensure(self.progress)
            self.runtime.adb().uninstall(self.runtime.serial, package)

        def done(_):
            self.library.remove(package)
            self.render_library()
            self.status.set("Đã gỡ game")

        self.task("Đang gỡ game…", work, done)

    def android_key(self, key):
        if self.runtime.serial:
            self.task(
                "Đang điều khiển…",
                lambda: self.runtime.adb().call(
                    "shell", "input", "keyevent", key, serial=self.runtime.serial
                ),
                lambda _: self.status.set("Đang chơi"),
            )

    def screenshot(self):
        if not self.runtime.serial:
            return
        filename = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".png", filetypes=[("PNG", "*.png")]
        )
        if not filename:
            return

        def work():
            import subprocess

            from .runtime import NO_WINDOW

            result = subprocess.run(
                [self.runtime.adb().executable, "-s", self.runtime.serial, "exec-out", "screencap", "-p"],
                capture_output=True,
                timeout=20,
                creationflags=NO_WINDOW,
            )
            if result.returncode or not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RunnerError("Không chụp được ảnh game.")
            Path(filename).write_bytes(result.stdout)

        self.task("Đang lưu ảnh…", work, lambda _: self.status.set("Đã lưu ảnh game"))

    def stop_game(self):
        package = self.current
        self.home()
        if package and self.runtime.serial:
            self.task(
                "Đang dừng game…",
                lambda: self.runtime.adb().stop(self.runtime.serial, package),
                lambda _: self.status.set("Đã dừng game"),
            )

    def stop_android(self):
        self.home()
        self.task("Đang tắt Android…", self.runtime.stop, lambda _: self.status.set("Đã tắt Android nền"))

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def configure(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Cài đặt Mây Player")
        dialog.configure(bg=BG, padx=25, pady=22)
        dialog.transient(self.root)
        dialog.grab_set()
        self.label(dialog, "Hiệu năng", 20).grid(row=0, columnspan=2, sticky="w", pady=(0, 15))
        memory, cores = (
            tk.StringVar(value=str(self.settings.memory)),
            tk.StringVar(value=str(self.settings.cores)),
        )
        for row, title, variable in ((1, "RAM (MB)", memory), (2, "Nhân CPU", cores)):
            self.label(dialog, title).grid(row=row, column=0, sticky="w", pady=8)
            ttk.Entry(dialog, textvariable=variable, width=12).grid(row=row, column=1, padx=15)
        sdk = tk.StringVar(value="Tự nhận SDK đã cài")
        self.label(dialog, "Bộ máy Android", 12).grid(row=3, columnspan=2, sticky="w", pady=(18, 8))
        self.label(dialog, textvariable=sdk, color=MUTED, wraplength=430).grid(
            row=4, columnspan=2, sticky="w"
        )
        chosen = []

        def select_sdk():
            path = filedialog.askdirectory(parent=dialog, title="Thư mục Android SDK")
            if path:
                chosen[:] = [Path(path)]
                sdk.set(path)

        ttk.Button(dialog, text="Chọn thư mục SDK…", command=select_sdk).grid(
            row=5, columnspan=2, sticky="w", pady=10
        )
        self.label(
            dialog,
            "Gợi ý: 2048–4096 MB, 2–4 nhân.\nÁp dụng sau khi đóng và mở lại player.",
            color=MUTED,
            justify="left",
        ).grid(row=6, columnspan=2, sticky="w", pady=12)

        def save():
            try:
                ram, cpu = int(memory.get()), int(cores.get())
                if not 1536 <= ram <= 8192 or not 1 <= cpu <= 16:
                    raise ValueError()
                new = Settings(**vars(self.settings))
                new.memory, new.cores = ram, cpu
                if chosen:
                    base = chosen[0]
                    if (
                        not (base / "emulator/emulator.exe").is_file()
                        or not (base / "platform-tools/adb.exe").is_file()
                    ):
                        raise RunnerError("SDK thiếu emulator/emulator.exe hoặc platform-tools/adb.exe.")
                    new.emulator, new.adb = (
                        str(base / "emulator/emulator.exe"),
                        str(base / "platform-tools/adb.exe"),
                    )
                new.save(self.settings_file)
                self.settings = new
            except ValueError:
                return messagebox.showerror("Cài đặt", "RAM: 1536–8192 MB. CPU: 1–16 nhân.", parent=dialog)
            except (OSError, RunnerError) as exc:
                return messagebox.showerror("Cài đặt", str(exc), parent=dialog)
            dialog.destroy()
            self.status.set("Đã lưu · Áp dụng sau khi mở lại player")

        ttk.Button(dialog, text="Lưu cài đặt", command=save, style="Accent.TButton").grid(
            row=7, columnspan=2, sticky="e"
        )

    def help(self):
        messagebox.showinfo(
            "Mây Player",
            "Cài APK → đợi cài đặt → chơi ngay trong player.\n"
            "Lần sau chọn Chơi trong thư viện.\n\nAndroid chạy nền, không mở điện thoại Google.\n"
            "Lần đầu cần mạng để tải thành phần hiển thị chính thức.\n"
            "Chuột là thao tác chạm; phím hoạt động theo hỗ trợ của game.\n"
            "Chưa có trình gán phím chạm như BlueStacks.\n\n"
            "Đóng player sẽ tắt Android riêng của Mây.",
            parent=self.root,
        )

    def close(self):
        if not self.closing:
            self.closing = True
            self.runtime.cancel.set()
            self.view.stop()
            # Cancel a pending stream attachment, but let backend work finish safely.
            if self.attaching:
                self.attaching = False
                self.set_busy(False)
            self.status.set("Đang đóng game và tắt Android nền…")


def main():
    if os.name != "nt":
        raise SystemExit("Mây Player hiện hỗ trợ Windows.")
    dpi_awareness()
    root = tk.Tk()
    App(root)
    root.mainloop()
