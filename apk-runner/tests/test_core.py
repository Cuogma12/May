import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apk_runner.core import (  # noqa: E402
    Adb,
    Apk,
    RunnerError,
    Settings,
    _manifest_package,
    avds,
    emulator_command,
    run,
    start_emulator,
)


def manifest(package="com.example.game", utf8=True, typed=False):
    """Minimal compiled AXML with actual string-pool and start-element chunks."""
    strings = ["manifest", "package", package]
    content = bytearray()
    offsets = []
    for text in strings:
        offsets.append(len(content))
        if utf8:
            encoded = text.encode("utf-8")
            content.extend(bytes([len(text), len(encoded)]) + encoded + b"\0")
        else:
            content.extend(struct.pack("<H", len(text)) + text.encode("utf-16-le") + b"\0\0")
    content.extend(b"\0" * (-len(content) % 4))
    pool = struct.pack("<HHIIIIII", 1, 28, 28 + 12 + len(content), 3, 0, 0x100 if utf8 else 0, 40, 0)
    pool += struct.pack("<III", *offsets) + content
    element = struct.pack("<HHIII", 0x102, 16, 56, 1, 0xFFFFFFFF)
    element += struct.pack("<IIHHHHHH", 0xFFFFFFFF, 0, 20, 20, 1, 0, 0, 0)
    element += struct.pack("<IIIHBBI", 0xFFFFFFFF, 1, 0xFFFFFFFF if typed else 2, 8, 0, 3, 2)
    return struct.pack("<HHI", 3, 8, 8 + len(pool) + len(element)) + pool + element


class ApkTests(unittest.TestCase):
    def test_binary_xml_string_encodings_and_typed_value(self):
        for utf8 in (True, False):
            for typed in (True, False):
                with self.subTest(utf8=utf8, typed=typed):
                    self.assertEqual(_manifest_package(manifest(utf8=utf8, typed=typed)), "com.example.game")

    def test_truncated_manifest_never_leaks_parser_exceptions(self):
        data = manifest()
        for index in range(len(data)):
            with self.subTest(length=index), self.assertRaises(RunnerError):
                _manifest_package(data[:index])

    def test_invalid_chunk_and_string_index(self):
        for offset, value in ((12, 0), (8 + 28, 0xFFFFFFFF), (8 + 84, 0xFFFFFFFF)):
            data = bytearray(manifest())
            struct.pack_into("<I", data, offset, value)
            with self.assertRaises(RunnerError):
                _manifest_package(bytes(data))

    def test_invalid_package_rejected(self):
        for package in ("com.game;reboot", "--help", "com.game/Other", "com.game$(id)"):
            with self.subTest(package=package), self.assertRaises(RunnerError):
                _manifest_package(manifest(package))

    def test_read_apk_with_unicode_path_and_native_abis(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Ngọc Rồng.apk"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("AndroidManifest.xml", manifest())
                archive.writestr("lib/arm64-v8a/game.so", b"fixture")
                archive.writestr("lib/x86_64/game.so", b"fixture")
            apk = Apk.read(str(path))
            self.assertEqual(apk.package, "com.example.game")
            self.assertEqual(apk.abis, ("arm64-v8a", "x86_64"))

    def test_invalid_archives_and_split_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "game.apk"
            path.write_bytes(b"not a zip")
            with self.assertRaises(RunnerError):
                Apk.read(str(path))
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("other.txt", "fixture")
            with self.assertRaises(RunnerError):
                Apk.read(str(path))
            with self.assertRaises(RunnerError):
                Apk.read(str(path.with_suffix(".xapk")))

    def test_large_manifest_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "game.apk"
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("AndroidManifest.xml", b"\0" * (4 * 1024 * 1024 + 1))
            with self.assertRaisesRegex(RunnerError, "4 MB"):
                Apk.read(str(path))


class AdbTests(unittest.TestCase):
    def setUp(self):
        self.adb = Adb("C:/Android SDK/platform-tools/adb.exe")
        self.run = patch("apk_runner.core.run").start()
        self.addCleanup(patch.stopall)

    def test_parse_devices_including_offline_and_unauthorized(self):
        self.run.return_value = (
            "* daemon started successfully\nList of devices attached\n"
            "emulator-5554 device product:sdk model:Pixel\n127.0.0.1:5555 offline\nphone unauthorized\n"
        )
        self.assertEqual(
            [(d.serial, d.state) for d in self.adb.devices()],
            [("emulator-5554", "device"), ("127.0.0.1:5555", "offline"), ("phone", "unauthorized")],
        )

    def test_no_target_or_booting_device_blocks_install(self):
        apk = Apk(Path("game.apk"), "com.example.game", ())
        with self.assertRaises(RunnerError):
            self.adb.install("", apk)
        self.run.assert_not_called()
        self.run.side_effect = ["device", ""]
        with self.assertRaisesRegex(RunnerError, "khởi động"):
            self.adb.install("emulator-5554", apk)
        self.assertEqual(self.run.call_count, 2)

    def test_install_uses_selected_serial_preserves_data_and_unicode_path(self):
        apk = Apk(Path("C:/Thư mục/game.apk"), "com.example.game", ())
        self.run.side_effect = ["device", "1", "Performing Streamed Install\nSuccess"]
        self.assertEqual(self.adb.install("emulator-5556", apk), apk.package)
        self.run.assert_called_with(
            [self.adb.executable, "-s", "emulator-5556", "install", "-r", str(apk.path)], 300
        )

    def test_install_failure_in_stdout_with_exit_zero_is_failure(self):
        self.run.side_effect = ["device", "1", "Failure [INSTALL_FAILED_NO_MATCHING_ABIS]"]
        with self.assertRaisesRegex(RunnerError, "NO_MATCHING_ABIS"):
            self.adb.install("emulator-5554", Apk(Path("game.apk"), "com.example.game", ()))

    def test_launch_resolves_explicit_activity(self):
        self.run.side_effect = ["device", "1", "priority=0\ncom.example.game/.MainActivity", "Status: ok"]
        self.adb.launch("emulator-5554", "com.example.game")
        self.assertEqual(
            self.run.call_args.args[0],
            [
                self.adb.executable,
                "-s",
                "emulator-5554",
                "shell",
                "am",
                "start",
                "-W",
                "-n",
                "com.example.game/.MainActivity",
            ],
        )

    def test_no_launcher_and_malicious_component_are_never_executed(self):
        for output in ("No activity found", "com.example.game/.Main;reboot", "com.other.game/.Main"):
            self.run.reset_mock(side_effect=True)
            self.run.side_effect = ["device", "1", output]
            with self.assertRaises(RunnerError):
                self.adb.launch("emulator-5554", "com.example.game")
            self.assertEqual(self.run.call_count, 3)

    def test_launch_android_error_in_stdout_and_timeout(self):
        for result in ("Error type 3\nError: Activity class does not exist", "Status: timeout"):
            self.run.side_effect = ["device", "1", "com.example.game/.Main", result]
            with self.assertRaises(RunnerError):
                self.adb.launch("emulator-5554", "com.example.game")

    def test_packages_only_third_party_sorted_unique(self):
        self.run.side_effect = [
            "device",
            "1",
            "package:com.z.game\npackage:com.a.game\npackage:com.z.game\nnoise",
        ]
        self.assertEqual(self.adb.packages("emulator-5554"), ["com.a.game", "com.z.game"])
        self.assertIn("-3", self.run.call_args.args[0])

    def test_connect_restricts_to_valid_loopback_ports(self):
        for endpoint in ("1.2.3.4:5555", "localhost:0", "localhost:65536", "localhost:5555;id", "-help"):
            with self.subTest(endpoint=endpoint), self.assertRaises(RunnerError):
                self.adb.connect(endpoint)
        self.run.assert_not_called()
        self.run.return_value = "already connected to 127.0.0.1:5555"
        self.adb.connect("localhost:5555")
        self.run.assert_called_with([self.adb.executable, "connect", "127.0.0.1:5555"], 30)

    def test_connect_failure_and_uninstall_failure_do_not_report_success(self):
        self.run.return_value = "cannot connect to 127.0.0.1:5555"
        with self.assertRaises(RunnerError):
            self.adb.connect("127.0.0.1:5555")
        self.run.side_effect = ["device", "1", "Failure [DELETE_FAILED_INTERNAL_ERROR]"]
        with self.assertRaises(RunnerError):
            self.adb.uninstall("emulator-5554", "com.example.game")

    def test_stop_targets_one_device_and_rejects_shell_tokens(self):
        self.run.side_effect = ["device", "1", ""]
        self.adb.stop("emulator-5554", "com.example.game")
        self.assertEqual(self.run.call_args.args[0][-4:], ["shell", "am", "force-stop", "com.example.game"])
        self.run.side_effect = ["device", "1"]
        with self.assertRaises(RunnerError):
            self.adb.stop("emulator-5554", "com.game;id")


class RuntimeAndSettingsTests(unittest.TestCase):
    def test_settings_round_trip_and_no_files_in_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "user-data" / "settings.json"
            settings = Settings(adb="C:/Đường dẫn/adb.exe", memory=3072, cores=2)
            settings.save(path)
            self.assertEqual(Settings.load(path), settings)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_corrupt_or_invalid_settings_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            for data in (
                "broken",
                "null",
                "[]",
                '{"memory": -5, "cores": "a", "adb": []}',
                '{"memory": true, "cores": 10000}',
            ):
                path.write_text(data, encoding="utf-8")
                self.assertEqual(Settings.load(path), Settings())

    def test_emulator_sdk_resource_flags_and_external_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "emulator.exe"
            path.touch()
            cmd = emulator_command(str(path), "May_Game", 2048, 2)
            self.assertEqual(cmd[1:], ["-avd", "May_Game", "-memory", "2048", "-cores", "2", "-no-boot-anim"])
            for avd, memory, cores in (("", 2048, 2), ("@bad", 2048, 2), ("May", 0, 2), ("May", 2048, 0)):
                with self.assertRaises(RunnerError):
                    emulator_command(str(path), avd, memory, cores)
            other = Path(tmp) / "dnplayer.exe"
            other.touch()
            self.assertEqual(emulator_command(str(other), "", 2048, 2), [str(other)])

    @patch("apk_runner.core.subprocess.run")
    def test_subprocess_no_shell_and_error_translation(self, command):
        command.return_value = subprocess.CompletedProcess([], 0, "Success", "")
        self.assertEqual(run(["adb.exe", "devices"]), "Success")
        self.assertNotIn("shell", command.call_args.kwargs)
        command.return_value = subprocess.CompletedProcess([], 1, "", "offline")
        with self.assertRaisesRegex(RunnerError, "offline"):
            run(["adb.exe"])
        command.side_effect = subprocess.TimeoutExpired(["adb.exe"], 30)
        with self.assertRaisesRegex(RunnerError, "thời gian"):
            run(["adb.exe"])
        command.side_effect = FileNotFoundError()
        with self.assertRaises(RunnerError):
            run(["missing.exe"])

    @patch("apk_runner.core.run", return_value="INFO | emulator version\nMay_Game\nPixel_2\n")
    def test_avd_list_filters_log_lines(self, command):
        self.assertEqual(avds("C:/Sdk/emulator.exe"), ["May_Game", "Pixel_2"])
        with self.assertRaises(RunnerError):
            avds("dnplayer.exe")

    @patch("apk_runner.core.subprocess.Popen")
    def test_start_emulator_uses_argument_list_without_shell(self, process):
        start_emulator(["C:/Program Files/Emulator/emulator.exe", "-avd", "May"])
        self.assertEqual(process.call_args.args[0][1:], ["-avd", "May"])
        self.assertNotIn("shell", process.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
