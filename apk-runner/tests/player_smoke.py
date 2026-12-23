"""Player UI tests; --integration also boots private Android on a hidden desktop."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def child(integration=False):
    import ctypes
    import tempfile
    import time
    import tkinter as tk
    from unittest.mock import patch

    from apk_runner.core import Apk, Settings
    from apk_runner.embed import GameView, dpi_awareness
    from apk_runner.runtime import Runtime
    from apk_runner.ui import App

    dpi_awareness()

    def drain(app):
        deadline = time.monotonic() + 10
        while app.busy and time.monotonic() < deadline:
            app.root.update()
            time.sleep(0.01)
        assert not app.busy
        app.root.update()

    if not integration:
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("apk_runner.ui.settings_path", return_value=Path(temporary) / "settings.json"),
            patch("apk_runner.ui.Runtime") as runtime,
            patch("apk_runner.ui.GameView") as view,
            patch("apk_runner.ui.messagebox.showerror") as errors,
        ):
            runtime.return_value.serial = "emulator-5580"
            view.return_value.start.side_effect = lambda _, ready, failed: ready()
            root = tk.Tk()
            root.withdraw()
            app = App(root)
            try:
                assert not hasattr(app, "device_combo"), "Main UI must not expose ADB/AVD selection"
                apk = Apk(Path(temporary) / "Ngọc Rồng Online.apk", "com.example.game", ())
                with patch("apk_runner.ui.Apk.read", return_value=apk):
                    app.install(str(apk.path))
                    drain(app)
                runtime.return_value.adb.return_value.install.assert_called_once()
                runtime.return_value.adb.return_value.launch.assert_called_once_with(
                    "emulator-5580", apk.package
                )
                view.return_value.start.assert_called_once()
                assert app.current == apk.package
                assert app.library.names[apk.package] == "Ngọc Rồng Online"
                assert app.game_panel.winfo_manager() == "pack"
                app.home()
                assert not app.game_panel.winfo_manager()
                import os

                if os.environ.get("MAY_PLAYER_PREVIEW") == "1":
                    from capture import capture

                    root.deiconify()
                    root.update()
                    capture(root, Path(__file__).resolve().parents[2] / "test-results/may-player/home.png")
                app.query.set("does not exist")
                app.query.set("Ngoc")
                app.configure()
                root.update()
                for widget in root.winfo_children():
                    if isinstance(widget, tk.Toplevel):
                        widget.destroy()
                errors.assert_not_called()
                # A close during a backend action must wait before stopping Android.
                app.set_busy(True)
                app.close()
                time.sleep(0.15)
                root.update()
                runtime.return_value.stop.assert_not_called()
                app.events.put(("done", None, None))
                deadline = time.monotonic() + 3
                while not runtime.return_value.stop.called and time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.02)
                runtime.return_value.stop.assert_called_once()
            finally:
                root.destroy()
        print(
            "PASS: player library, APK install-to-play, embedded view lifecycle, search, settings; no ADB/AVD in main UI"
        )
        return

    runtime = Runtime(Settings())
    root = None
    view = None
    try:
        runtime.ensure(lambda text: print(text, flush=True))
        root = tk.Tk()
        root.geometry("900x560")
        host = tk.Frame(root, bg="black")
        host.pack(fill="both", expand=True)
        root.update()
        view = GameView(host)
        outcome = []
        view.start(runtime, lambda: outcome.append(True), lambda error: outcome.append(error))
        deadline = time.monotonic() + 30
        while not outcome and time.monotonic() < deadline:
            root.update()
            time.sleep(0.03)
        assert outcome and outcome[0] is True, outcome
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetParent.restype = ctypes.c_void_p
        assert user32.GetParent(view.hwnd) == host.winfo_id(), "Renderer is not embedded in the player"
        root.geometry("1100x650")
        root.update()
        view.resize()
        deadline = time.monotonic() + 10
        rendered = False
        while time.monotonic() < deadline:
            root.update()
            view.log.seek(0)
            if b"Texture:" in view.log.read():
                rendered = True
                break
            time.sleep(0.1)
        assert rendered, "No decoded Android video frame was reported"
        print(
            "PASS: real Android headless boot + verified scrcpy + Win32 embedding + resize, on inactive desktop",
            flush=True,
        )
    finally:
        if view:
            view.stop()
        if root:
            root.destroy()
        runtime.stop()


if __name__ == "__main__":
    if "--child" in sys.argv:
        import os

        child(os.environ.get("MAY_PLAYER_INTEGRATION") == "1")
    else:
        import os

        from ui_smoke import isolated_windows_desktop

        if "--integration" in sys.argv:
            os.environ["MAY_PLAYER_INTEGRATION"] = "1"
        if "--preview" in sys.argv:
            os.environ["MAY_PLAYER_PREVIEW"] = "1"
        raise SystemExit(isolated_windows_desktop(Path(__file__).resolve(), timeout=240))
