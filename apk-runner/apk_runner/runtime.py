"""One private, headless Android instance and a verified scrcpy renderer.

No existing user AVD is opened or modified. Android is an implementation detail
of the player rather than a separate phone window the user needs to manage.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from .core import Adb, RunnerError, Settings, discover, package_name, settings_path

SCRCPY_VERSION = "3.3.4"
SCRCPY_SHA256 = "d8a155b7c180b7ca4cdadd40712b8750b63f3aab48cb5b8a2a39ac2d0d4c5d38"
SCRCPY_URL = f"https://github.com/Genymobile/scrcpy/releases/download/v{SCRCPY_VERSION}/scrcpy-win64-v{SCRCPY_VERSION}.zip"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def read_properties(path: Path) -> dict[str, str]:
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            result[key.strip()] = value.strip()
    return result


def system_image(sdk: Path) -> tuple[Path, dict[str, str]]:
    images = []
    for source in (sdk / "system-images").glob("*/*/x86_64/source.properties"):
        try:
            props = read_properties(source)
            api = int(props.get("AndroidVersion.ApiLevel", "0"))
            # scrcpy supports Android >= 5; prefer modern stable images with ARM translation.
            if api >= 26 and (source.parent / "system.img").is_file():
                images.append((api, source.parent, props))
        except (OSError, ValueError):
            continue
    if not images:
        raise RunnerError(
            "Chưa có bộ Android x86_64. Cài một system image trong Android SDK Manager rồi mở lại."
        )
    _, folder, props = max(images, key=lambda item: item[0])
    return folder, props


def create_avd(data: Path, sdk: Path) -> Path:
    """Create only our own config; preserve userdata across runs."""
    home = data / "android"
    folder = home / "MayPlayer.avd"
    config = folder / "config.ini"
    if config.is_file() and (home / "MayPlayer.ini").is_file():
        props = read_properties(config)
        if not Path(props.get("image.sysdir.1", "")).joinpath("system.img").is_file():
            raise RunnerError(
                "Bộ Android đã bị di chuyển. Kiểm tra SDK trong Cài đặt; dữ liệu game vẫn được giữ."
            )
        return home
    image, props = system_image(sdk)
    folder.mkdir(parents=True, exist_ok=True)
    values = {
        "AvdId": "MayPlayer",
        "avd.ini.displayname": "May Player",
        "avd.ini.encoding": "UTF-8",
        "abi.type": "x86_64",
        "hw.cpu.arch": "x86_64",
        "hw.cpu.ncore": "2",
        "hw.ramSize": "2048",
        "hw.lcd.width": "1280",
        "hw.lcd.height": "720",
        "hw.lcd.density": "240",
        "hw.gpu.enabled": "yes",
        "hw.gpu.mode": "auto",
        "hw.keyboard": "yes",
        "hw.mainKeys": "yes",
        "hw.camera.back": "none",
        "hw.camera.front": "none",
        "hw.audioInput": "no",
        "hw.battery": "no",
        "hw.sensors.orientation": "no",
        "disk.dataPartition.size": "4G",
        "image.sysdir.1": image.as_posix() + "/",
        "tag.id": props.get("SystemImage.TagId", "google_apis").split(",")[0],
        "tag.display": props.get("SystemImage.TagDisplay", "Google APIs"),
        "PlayStore.enabled": "true" if "playstore" in str(image) else "false",
        "showDeviceFrame": "no",
        "skin.dynamic": "yes",
        "skin.name": "1280x720",
        "fastboot.forceColdBoot": "yes",
    }
    config.write_text("".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8")
    (home / "MayPlayer.ini").write_text(
        f"avd.ini.encoding=UTF-8\npath={folder.as_posix()}\ntarget=android-{props['AndroidVersion.ApiLevel']}\n",
        encoding="utf-8",
    )
    return home


def android_storage(data: Path) -> Path:
    """Keep a stable private location; never relocate installed game data silently."""
    location = data / "android-location.json"
    try:
        root = Path(json.loads(location.read_text(encoding="utf-8"))["path"])
        if root.is_absolute():
            return root
    except (OSError, ValueError, TypeError, KeyError):
        pass
    if any((data / "android/MayPlayer.avd").glob("userdata*.img*")):
        return data
    candidates = [data]
    if os.environ.get("ANDROID_AVD_HOME"):
        candidates.append(Path(os.environ["ANDROID_AVD_HOME"]) / "MayPlayerData")
    for candidate in candidates:
        existing = candidate
        while not existing.exists() and existing != existing.parent:
            existing = existing.parent
        try:
            if shutil.disk_usage(existing).free < 8 * 1024**3:
                continue
            candidate.mkdir(parents=True, exist_ok=True)
            data.mkdir(parents=True, exist_ok=True)
            location.write_text(json.dumps({"path": str(candidate.resolve())}), encoding="utf-8")
            return candidate
        except OSError:
            continue
    raise RunnerError(
        "Android cần khoảng 8 GB dung lượng trống. Giải phóng ổ chứa dữ liệu ứng dụng rồi thử lại."
    )


def ensure_scrcpy(data: Path, progress=lambda _: None) -> Path:
    # Use a pinned upstream distribution, never a similarly named third-party download.
    target = data / "tools" / f"scrcpy-win64-v{SCRCPY_VERSION}"
    executable = target / "scrcpy.exe"
    if executable.is_file() and (target / "scrcpy-server").is_file():
        return executable
    progress("Đang tải thành phần hiển thị (chỉ lần đầu)…")
    tools = data / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tools) as temporary:
        archive_path = Path(temporary) / "scrcpy.zip"
        request = urllib.request.Request(SCRCPY_URL, headers={"User-Agent": "MayApkRunner/0.2"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response, archive_path.open("wb") as output:
                size = 0
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > 100 * 1024 * 1024:
                        raise RunnerError("Gói hiển thị lớn bất thường; đã hủy tải.")
                    output.write(chunk)
        except OSError as exc:
            raise RunnerError(
                "Chưa tải được thành phần hiển thị từ GitHub. Kiểm tra mạng rồi thử lại."
            ) from exc
        with archive_path.open("rb") as content:
            actual_hash = hashlib.file_digest(content, "sha256").hexdigest()
        if actual_hash != SCRCPY_SHA256:
            raise RunnerError("Gói hiển thị sai SHA-256; đã từ chối cài đặt.")
        with zipfile.ZipFile(archive_path) as archive:
            extraction = Path(temporary) / "unpacked"
            for item in archive.infolist():
                destination = (extraction / item.filename).resolve()
                if not destination.is_relative_to(extraction.resolve()):
                    raise RunnerError("Gói hiển thị chứa đường dẫn không hợp lệ.")
            archive.extractall(extraction)
        source = extraction / target.name
        if not (source / "scrcpy.exe").is_file() or not (source / "scrcpy-server").is_file():
            raise RunnerError("Gói hiển thị thiếu thành phần bắt buộc.")
        if target.exists():
            # Only replace files in our pinned component folder, never touch a user installation.
            for item in source.iterdir():
                if item.is_file():
                    shutil.copy2(item, target / item.name)
        else:
            shutil.move(str(source), str(target))
    return executable


class Library:
    def __init__(self, data: Path):
        self.path = data / "library.json"
        try:
            values = json.loads(self.path.read_text(encoding="utf-8"))
            self.names = {package_name(k): v for k, v in values.items() if isinstance(v, str)}
        except (OSError, ValueError, AttributeError, RunnerError):
            self.names = {}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.names, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self, package: str, name: str):
        self.names[package_name(package)] = name
        self.save()

    def remove(self, package: str):
        self.names.pop(package, None)
        self.save()


class Runtime:
    def __init__(self, settings: Settings, data: Path | None = None):
        self.settings = settings
        self.data = data or settings_path().parent
        self.process: subprocess.Popen | None = None
        self.serial = ""
        self.scrcpy: Path | None = None
        self.cancel = threading.Event()
        self._log = None
        self.lock_handle = None

    def paths(self) -> tuple[Path, Path, Path]:
        adb, emulator = discover()
        emulator_path = Path(self.settings.emulator or emulator)
        adb_path = Path(self.settings.adb or adb)
        if emulator_path.name.lower() != "emulator.exe" or not emulator_path.is_file():
            raise RunnerError("Chưa tìm thấy bộ máy Android. Chọn thư mục Android SDK trong Cài đặt.")
        if not adb_path.is_file():
            raise RunnerError("Bộ Android thiếu platform-tools/adb.exe. Kiểm tra SDK trong Cài đặt.")
        return adb_path, emulator_path, emulator_path.parent.parent

    def adb(self) -> Adb:
        return Adb(str(self.paths()[0]))

    def acquire(self):
        if self.lock_handle:
            return
        import msvcrt

        self.data.mkdir(parents=True, exist_ok=True)
        handle = (self.data / "player.lock").open("a+b")
        try:
            handle.seek(0)
            if not handle.read(1):
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            handle.close()
            raise RunnerError("Mây Player đang mở ở cửa sổ khác. Dùng cửa sổ đó hoặc đóng nó trước.") from exc
        self.lock_handle = handle

    def ensure(self, progress=lambda _: None):
        if self.cancel.is_set():
            raise RunnerError("Đã hủy khởi động.")
        if self.process and self.process.poll() is None:
            self.adb().ready(self.serial)
            return
        adb, emulator, sdk = self.paths()
        self.acquire()
        self.scrcpy = ensure_scrcpy(self.data, progress)
        if self.cancel.is_set():
            raise RunnerError("Đã hủy khởi động.")
        home = create_avd(android_storage(self.data), sdk)
        port = self._port()
        self.serial = f"emulator-{port}"
        env = os.environ.copy()
        env["ANDROID_AVD_HOME"] = str(home)
        command = [
            str(emulator),
            "-avd",
            "MayPlayer",
            "-port",
            str(port),
            "-no-window",
            "-no-boot-anim",
            "-no-snapshot",
            "-memory",
            str(self.settings.memory),
            "-cores",
            str(self.settings.cores),
            "-camera-back",
            "none",
            "-camera-front",
            "none",
        ]
        self._log = tempfile.TemporaryFile()
        progress("Đang khởi động Android nền… lần đầu có thể mất vài phút")
        try:
            self.process = subprocess.Popen(
                command, env=env, stdout=self._log, stderr=self._log, creationflags=NO_WINDOW
            )
            deadline = time.monotonic() + 180
            bridge = Adb(str(adb))
            while time.monotonic() < deadline:
                if self.cancel.wait(1):
                    raise RunnerError("Đã hủy khởi động.")
                if self.process.poll() is not None:
                    self._log.seek(0)
                    detail = self._log.read().decode("utf-8", "replace")[-1800:]
                    errors = [
                        line.strip() for line in detail.splitlines() if "FATAL" in line or "ERROR" in line
                    ]
                    raise RunnerError("Android không khởi động được.\n" + "\n".join(errors[-4:]))
                try:
                    state = bridge.call(
                        "shell", "getprop", "sys.boot_completed", serial=self.serial, timeout=5
                    )
                    if state.strip() == "1":
                        bridge.call("shell", "input", "keyevent", "82", serial=self.serial)
                        progress("Sẵn sàng")
                        return
                except RunnerError:
                    continue
            raise RunnerError("Android khởi động quá lâu. Thử lại hoặc kiểm tra ảo hóa trong Cài đặt.")
        except Exception:
            self.stop()
            raise

    @staticmethod
    def _port() -> int:
        for port in range(5580, 5680, 2):
            with socket.socket() as first, socket.socket() as second:
                try:
                    first.bind(("127.0.0.1", port))
                    second.bind(("127.0.0.1", port + 1))
                    return port
                except OSError:
                    continue
        raise RunnerError("Không tìm được cổng nội bộ trống cho Android.")

    def stream_command(self, title: str) -> tuple[list[str], dict[str, str]]:
        if not self.scrcpy or not self.serial:
            raise RunnerError("Android chưa sẵn sàng.")
        env = os.environ.copy()
        env["ADB"] = str(self.paths()[0])
        command = [
            str(self.scrcpy),
            "--serial",
            self.serial,
            "--window-title",
            title,
            "--window-borderless",
            "--window-x=-32000",
            "--window-y=-32000",
            "--window-width=1280",
            "--window-height=720",
            "--max-size=1280",
            "--max-fps=30",
            "--video-bit-rate=4M",
            "--no-clipboard-autosync",
        ]
        return command, env

    def stop(self):
        process, self.process = self.process, None
        if process and process.poll() is None:
            # Never kill an arbitrary device or another program's ADB server.
            try:
                self.adb().call("emu", "kill", serial=self.serial, timeout=10)
                process.wait(timeout=10)
            except (RunnerError, subprocess.TimeoutExpired):
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        self.serial = ""
        if self._log:
            self._log.close()
            self._log = None
        if self.lock_handle:
            self.lock_handle.close()
            self.lock_handle = None
