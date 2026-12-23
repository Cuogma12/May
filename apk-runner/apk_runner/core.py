from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


class RunnerError(Exception):
    """Actionable error safe to show in the UI."""


def package_name(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)+", value):
        raise RunnerError("Tên package Android không hợp lệ.")
    return value


def _manifest_package(data: bytes) -> str:
    """Read the package attribute from Android's compiled binary XML.

    No APK code is imported or executed. Resource references are not resolved.
    """
    strings: list[str] = []

    def length(pos: int, utf8: bool) -> tuple[int, int]:
        if utf8:
            size = data[pos]
            if size & 0x80:
                return ((size & 0x7F) << 8) | data[pos + 1], pos + 2
            return size, pos + 1
        size = struct.unpack_from("<H", data, pos)[0]
        if size & 0x8000:
            return ((size & 0x7FFF) << 16) | struct.unpack_from("<H", data, pos + 2)[0], pos + 4
        return size, pos + 2

    try:
        kind, header, total = struct.unpack_from("<HHI", data)
        if kind != 3 or header < 8 or total != len(data):
            raise ValueError("Not compiled Android XML")
        pos = header
        while pos < total:
            kind, header, size = struct.unpack_from("<HHI", data, pos)
            end = pos + size
            if header < 8 or size < header or end > total:
                raise ValueError("Invalid XML chunk")
            if kind == 1:  # RES_STRING_POOL_TYPE
                count, _, flags, start, _ = struct.unpack_from("<IIIII", data, pos + 8)
                if header < 28 or count > (size - header) // 4 or start < header + count * 4:
                    raise ValueError("Invalid string pool")
                for index in range(count):
                    offset = struct.unpack_from("<I", data, pos + header + index * 4)[0]
                    cursor = pos + start + offset
                    utf8 = bool(flags & 0x100)
                    if utf8:
                        _, cursor = length(cursor, True)  # UTF-16 character count
                    count_bytes, cursor = length(cursor, utf8)
                    count_bytes *= 1 if utf8 else 2
                    if cursor + count_bytes > end:
                        raise ValueError("String outside pool")
                    strings.append(
                        data[cursor : cursor + count_bytes].decode("utf-8" if utf8 else "utf-16-le")
                    )
            elif kind == 0x102:  # RES_XML_START_ELEMENT_TYPE
                if header < 16 or size < header + 20:
                    raise ValueError("Invalid element")
                name = struct.unpack_from("<I", data, pos + header + 4)[0]
                attr_start, attr_size, count = struct.unpack_from("<HHH", data, pos + header + 8)
                if strings[name] == "manifest":
                    if attr_size < 20 or attr_start < 20:
                        raise ValueError("Invalid attributes")
                    for index in range(count):
                        cursor = pos + header + attr_start + index * attr_size
                        if cursor + attr_size > end:
                            raise ValueError("Attribute outside element")
                        namespace, name, raw = struct.unpack_from("<III", data, cursor)
                        if namespace == 0xFFFFFFFF and strings[name] == "package":
                            if raw != 0xFFFFFFFF:
                                return package_name(strings[raw])
                            if data[cursor + 15] == 3:  # TYPE_STRING
                                return package_name(strings[struct.unpack_from("<I", data, cursor + 16)[0]])
            pos = end
    except (IndexError, struct.error, UnicodeError, ValueError) as exc:
        raise RunnerError("AndroidManifest.xml bị lỗi hoặc không được hỗ trợ.") from exc
    raise RunnerError("APK không khai báo package hợp lệ.")


@dataclass(frozen=True)
class Apk:
    path: Path
    package: str
    abis: tuple[str, ...]

    @classmethod
    def read(cls, filename: str) -> Apk:
        path = Path(filename).expanduser().resolve()
        if path.suffix.lower() != ".apk" or not path.is_file():
            raise RunnerError("Chọn một file .apk có thật; chưa hỗ trợ XAPK/APKS hoặc split APK.")
        try:
            with zipfile.ZipFile(path) as archive:
                info = archive.getinfo("AndroidManifest.xml")
                if info.file_size > 4 * 1024 * 1024:
                    raise RunnerError("Manifest quá lớn (giới hạn 4 MB).")
                package = _manifest_package(archive.read(info))
                abis = tuple(
                    sorted(
                        {
                            p.split("/")[1]
                            for p in archive.namelist()
                            if p.startswith("lib/") and p.endswith(".so") and len(p.split("/")) >= 3
                        }
                    )
                )
                return cls(path, package, abis)
        except (OSError, KeyError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
            raise RunnerError(
                "Không đọc được APK: file lỗi, bị khóa hoặc thiếu AndroidManifest.xml."
            ) from exc


def run(args: list[str], timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise RunnerError(
            "Thao tác quá thời gian chờ. Kiểm tra giả lập rồi thử lại; thao tác có thể vẫn đang chạy trên Android."
        ) from exc
    except OSError as exc:
        raise RunnerError("Không chạy được công cụ. Kiểm tra đường dẫn file thực thi.") from exc
    output = (result.stdout + "\n" + result.stderr).strip()
    if result.returncode:
        raise RunnerError(output[-2500:] or f"Công cụ kết thúc với mã {result.returncode}.")
    return output


@dataclass(frozen=True)
class Device:
    serial: str
    state: str
    detail: str = ""


class Adb:
    def __init__(self, executable: str):
        if not executable.strip():
            raise RunnerError("Chưa tìm thấy ADB. Chọn adb.exe của giả lập hoặc Android SDK Platform Tools.")
        self.executable = executable

    def call(self, *args: str, serial: str = "", timeout: int = 30) -> str:
        target = ["-s", serial] if serial else []
        return run([self.executable, *target, *args], timeout)

    def devices(self) -> list[Device]:
        result = []
        for line in self.call("devices", "-l").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[1] in {"device", "offline", "unauthorized", "no"}:
                result.append(Device(parts[0], parts[1], " ".join(parts[2:])))
        return result

    def ready(self, serial: str) -> str:
        if not serial:
            raise RunnerError("Chọn thiết bị Android trước.")
        if self.call("get-state", serial=serial).strip() != "device":
            raise RunnerError("Thiết bị chưa sẵn sàng. Kiểm tra trạng thái hoặc quyền ADB.")
        if self.call("shell", "getprop", "sys.boot_completed", serial=serial).strip() != "1":
            raise RunnerError("Android đang khởi động. Đợi màn hình chính rồi thử lại.")
        return serial

    def connect(self, endpoint: str) -> str:
        match = re.fullmatch(r"(127\.0\.0\.1|localhost):(\d{1,5})", endpoint.strip())
        if not match or not 1 <= int(match[2]) <= 65535:
            raise RunnerError("Nhập địa chỉ nội bộ, ví dụ 127.0.0.1:5555 (port 1–65535).")
        output = self.call("connect", f"127.0.0.1:{int(match[2])}")
        if "connected to" not in output.lower():
            raise RunnerError(output or "Không kết nối được. Bật ADB trong cài đặt giả lập.")
        return output

    def packages(self, serial: str) -> list[str]:
        self.ready(serial)
        return sorted(
            {
                package_name(line[8:].strip())
                for line in self.call("shell", "pm", "list", "packages", "-3", serial=serial).splitlines()
                if line.startswith("package:")
            }
        )

    def install(self, serial: str, apk: Apk) -> str:
        self.ready(serial)
        output = self.call("install", "-r", str(apk.path), serial=serial, timeout=300)
        if not any(line.strip() == "Success" for line in output.splitlines()):
            raise RunnerError(output or "Android chưa xác nhận cài đặt thành công.")
        return apk.package

    def launch(self, serial: str, package: str) -> str:
        self.ready(serial)
        package = package_name(package)
        resolved = self.call(
            "shell",
            "cmd",
            "package",
            "resolve-activity",
            "--brief",
            "-a",
            "android.intent.action.MAIN",
            "-c",
            "android.intent.category.LAUNCHER",
            package,
            serial=serial,
        )
        component = next(
            (
                line.strip()
                for line in reversed(resolved.splitlines())
                if re.fullmatch(re.escape(package) + r"/[A-Za-z_.$0-9]+", line.strip())
            ),
            "",
        )
        if not component:
            raise RunnerError("Không tìm thấy màn hình mở app. Kiểm tra APK đã cài và tương thích Android.")
        output = self.call("shell", "am", "start", "-W", "-n", component, serial=serial, timeout=60)
        if re.search(r"(?im)^\s*(error\b|exception\b|status:\s*(?!ok\b)\w+)", output):
            raise RunnerError(output)
        return "Đã gửi lệnh mở app. Xem cửa sổ giả lập để chơi."

    def stop(self, serial: str, package: str) -> str:
        self.ready(serial)
        self.call("shell", "am", "force-stop", package_name(package), serial=serial)
        return "Đã dừng app."

    def uninstall(self, serial: str, package: str) -> str:
        self.ready(serial)
        output = self.call("uninstall", package_name(package), serial=serial, timeout=120)
        if output.strip() != "Success":
            raise RunnerError(output or "Android chưa xác nhận gỡ cài đặt.")
        return "Đã gỡ app và dữ liệu app trên thiết bị đã chọn."


@dataclass
class Settings:
    adb: str = ""
    emulator: str = ""
    avd: str = ""
    memory: int = 2048
    cores: int = 2
    endpoint: str = "127.0.0.1:5555"

    @classmethod
    def load(cls, path: Path) -> Settings:
        try:
            values = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(values, dict):
                return cls()
            result = cls()
            for key in ("adb", "emulator", "avd", "endpoint"):
                if isinstance(values.get(key), str):
                    setattr(result, key, values[key])
            for key, low, high in (("memory", 1536, 8192), ("cores", 1, 16)):
                value = values.get(key)
                if type(value) is int and low <= value <= high:
                    setattr(result, key, value)
            return result
        except (OSError, ValueError):
            return cls()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        filename = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
                filename = file.name
                json.dump(asdict(self), file, ensure_ascii=False, indent=2)
            os.replace(filename, path)
        finally:
            if filename and Path(filename).exists():
                Path(filename).unlink()


def settings_path() -> Path:
    return (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "share")))
        / "MayApkRunner"
        / "settings.json"
    )


def discover() -> tuple[str, str]:
    sdk_roots = [
        Path(os.environ[name]) for name in ("ANDROID_HOME", "ANDROID_SDK_ROOT") if os.environ.get(name)
    ]
    sdk_roots.append(Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Android" / "Sdk")
    adb_candidates = [root / "platform-tools" / "adb.exe" for root in sdk_roots]
    for base in (
        "C:/LDPlayer/LDPlayer9",
        "C:/LDPlayer/LDPlayer4",
        "C:/Program Files/BlueStacks_nxt",
        "C:/Program Files/BlueStacks",
    ):
        adb_candidates.extend([Path(base) / "adb.exe", Path(base) / "HD-Adb.exe"])
    adb = next((str(path) for path in adb_candidates if path.is_file()), shutil.which("adb") or "")
    emulator = next(
        (
            str(root / "emulator" / "emulator.exe")
            for root in sdk_roots
            if (root / "emulator" / "emulator.exe").is_file()
        ),
        "",
    )
    return adb, emulator


def avds(executable: str) -> list[str]:
    if Path(executable).name.lower() not in {"emulator.exe", "emulator"}:
        raise RunnerError("Danh sách AVD chỉ dùng với emulator.exe của Google. Giả lập khác: để trống AVD.")
    return [
        line.strip()
        for line in run([executable, "-list-avds"]).splitlines()
        if re.fullmatch(r"[A-Za-z0-9_.-]+", line.strip())
    ]


def emulator_command(executable: str, avd: str, memory: int, cores: int) -> list[str]:
    path = Path(executable)
    if not path.is_file() or path.suffix.lower() != ".exe":
        raise RunnerError("Chọn file .exe khởi động giả lập trước.")
    if path.name.lower() != "emulator.exe":
        return [str(path)]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", avd):
        raise RunnerError("Chọn tên AVD đã tạo trong Android Studio Device Manager.")
    if not (1536 <= memory <= 8192 and 1 <= cores <= 16):
        raise RunnerError("RAM phải từ 1536–8192 MB, CPU từ 1–16 nhân.")
    return [str(path), "-avd", avd, "-memory", str(memory), "-cores", str(cores), "-no-boot-anim"]


def start_emulator(command: list[str]) -> None:
    try:
        # The emulator itself supplies the game window. Its console stays hidden.
        with open(os.devnull, "wb") as output:
            subprocess.Popen(
                command,
                stdout=output,
                stderr=output,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
    except OSError as exc:
        raise RunnerError("Không khởi động được giả lập. Kiểm tra file .exe.") from exc
