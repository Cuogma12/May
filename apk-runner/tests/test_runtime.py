import hashlib
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from apk_runner.core import RunnerError, Settings
from apk_runner.runtime import (
    SCRCPY_VERSION,
    Library,
    Runtime,
    android_storage,
    create_avd,
    ensure_scrcpy,
    system_image,
)


def sdk_fixture(base):
    sdk = base / "SDK"
    image = sdk / "system-images/android-35/google_apis/x86_64"
    image.mkdir(parents=True)
    (image / "source.properties").write_text(
        "AndroidVersion.ApiLevel=35\nSystemImage.TagId=google_apis\n", encoding="utf-8"
    )
    (image / "system.img").touch()
    for path in (sdk / "emulator/emulator.exe", sdk / "platform-tools/adb.exe"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    return sdk, image


class RuntimeTests(unittest.TestCase):
    def test_storage_falls_back_on_low_disk_and_keeps_selected_location(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            data, existing = base / "app-data", base / "other-avds"
            existing.mkdir()
            with (
                patch.dict(os.environ, {"ANDROID_AVD_HOME": str(existing)}),
                patch(
                    "apk_runner.runtime.shutil.disk_usage",
                    side_effect=[Mock(free=100), Mock(free=20 * 1024**3)],
                ),
            ):
                chosen = android_storage(data)
            self.assertEqual(chosen, existing / "MayPlayerData")
            self.assertEqual(android_storage(data), chosen.resolve())

    def test_existing_game_data_is_never_relocated_on_low_disk(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            avd = data / "android/MayPlayer.avd"
            avd.mkdir(parents=True)
            (avd / "userdata-qemu.img").write_bytes(b"save")
            with patch("apk_runner.runtime.shutil.disk_usage", return_value=Mock(free=0)):
                self.assertEqual(android_storage(data), data)

    def test_private_avd_preserves_userdata_and_does_not_touch_existing_avds(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            sdk, image = sdk_fixture(base)
            unrelated = base / "other-avds"
            unrelated.mkdir()
            original = unrelated / "Phone.ini"
            original.write_text("leave alone", encoding="utf-8")
            with patch.dict(os.environ, {"ANDROID_AVD_HOME": str(unrelated)}):
                home = create_avd(base / "player", sdk)
                self.assertTrue(home.is_relative_to(base / "player"))
                data = home / "MayPlayer.avd/userdata-qemu.img"
                data.write_bytes(b"game save")
                self.assertEqual(create_avd(base / "player", sdk), home)
                self.assertEqual(data.read_bytes(), b"game save")
                self.assertIn(
                    image.as_posix(), (home / "MayPlayer.avd/config.ini").read_text(encoding="utf-8")
                )
            self.assertEqual(original.read_text(encoding="utf-8"), "leave alone")

    def test_missing_image_is_actionable(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(RunnerError):
            system_image(Path(tmp))

    def test_library_persists_names_and_rejects_invalid_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            library = Library(data)
            library.add("com.example.game", "Ngọc Rồng")
            self.assertEqual(Library(data).names, {"com.example.game": "Ngọc Rồng"})
            with self.assertRaises(RunnerError):
                library.add("com.game;id", "Invalid")
            library.remove("com.example.game")
            self.assertEqual(Library(data).names, {})
            library.path.write_text("[]", encoding="utf-8")
            self.assertEqual(Library(data).names, {})

    def test_renderer_download_checksum_and_safe_extraction(self):
        for malicious in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w") as archive:
                    archive.writestr(f"scrcpy-win64-v{SCRCPY_VERSION}/scrcpy.exe", b"test executable")
                    archive.writestr(f"scrcpy-win64-v{SCRCPY_VERSION}/scrcpy-server", b"test server")
                    if malicious:
                        archive.writestr("../../escaped.exe", b"reject")
                payload = buffer.getvalue()
                with (
                    patch("apk_runner.runtime.urllib.request.urlopen", return_value=io.BytesIO(payload)),
                    patch("apk_runner.runtime.SCRCPY_SHA256", hashlib.sha256(payload).hexdigest()),
                ):
                    if malicious:
                        with self.assertRaises(RunnerError):
                            ensure_scrcpy(Path(tmp))
                    else:
                        executable = ensure_scrcpy(Path(tmp))
                        self.assertTrue(executable.is_file())
                        self.assertEqual(ensure_scrcpy(Path(tmp)), executable)

    def test_corrupt_download_is_not_executed_or_extracted(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("apk_runner.runtime.urllib.request.urlopen", return_value=io.BytesIO(b"corrupted")),
        ):
            with self.assertRaisesRegex(RunnerError, "SHA-256"):
                ensure_scrcpy(Path(tmp))
            self.assertEqual(list((Path(tmp) / "tools").iterdir()), [])

    def test_headless_boot_and_scoped_shutdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            sdk, _ = sdk_fixture(base)
            runtime = Runtime(
                Settings(
                    adb=str(sdk / "platform-tools/adb.exe"), emulator=str(sdk / "emulator/emulator.exe")
                ),
                base / "player",
            )
            process = Mock()
            process.poll.return_value = None
            with (
                patch.object(runtime, "acquire"),
                patch.object(runtime, "_port", return_value=5582),
                patch.object(runtime.cancel, "wait", return_value=False),
                patch("apk_runner.runtime.ensure_scrcpy", return_value=base / "scrcpy.exe"),
                patch("apk_runner.runtime.android_storage", return_value=base / "player"),
                patch("apk_runner.runtime.Adb") as adb,
                patch("apk_runner.runtime.subprocess.Popen", return_value=process) as spawn,
            ):
                adb.return_value.call.return_value = "1"
                runtime.ensure()
                command = spawn.call_args.args[0]
                self.assertIn("-no-window", command)
                self.assertIn("-no-snapshot", command)
                self.assertEqual(
                    spawn.call_args.kwargs["env"]["ANDROID_AVD_HOME"], str(base / "player/android")
                )
                self.assertEqual(runtime.serial, "emulator-5582")
                stream, env = runtime.stream_command("UniqueTitle")
                self.assertIn("--window-borderless", stream)
                self.assertEqual(env["ADB"], str(sdk / "platform-tools/adb.exe"))
                runtime.stop()
                adb.return_value.call.assert_called_with("emu", "kill", serial="emulator-5582", timeout=10)
                self.assertEqual(runtime.serial, "")

    @unittest.skipUnless(os.name == "nt", "Windows file locking")
    def test_only_one_owner_can_use_the_private_android(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Runtime(Settings(), Path(tmp)), Runtime(Settings(), Path(tmp))
            try:
                first.acquire()
                with self.assertRaises(RunnerError):
                    second.acquire()
                first.stop()
                second.acquire()
            finally:
                first.stop()
                second.stop()
