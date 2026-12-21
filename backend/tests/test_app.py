import asyncio
import json
import os
import sys
import time
from pathlib import Path
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ServiceError
from app.core.youtube_cookies import youtube_cookie_arguments
from app.main import create_app
from app.modules.music import MusicService, audio_command, base_command
from app.shared.process import run_process, source_error

VIDEO = "n6Pnzi6r9NU"


def output_file(arguments, extension="mp3"):
    return Path(arguments[arguments.index("-o") + 1].replace("%(ext)s", extension))


@pytest.fixture
def settings(tmp_path):
    return Settings(cache_dir=tmp_path / "audio", static_dir=tmp_path / "static", password="", session_secret="test-secret", audio_format="mp3")


def test_session_authentication_and_audio_cookie(settings):
    app = create_app(replace(settings, password="mật khẩu riêng"))
    with TestClient(app) as client:
        assert client.get("/api/session").json() == {"authenticated": False, "protected": True}
        assert client.get("/api/search?q=Vu").status_code == 401
        assert client.post("/api/session", json={"password": "sai"}).status_code == 401
        assert client.post("/api/session", json={"password": "mật khẩu riêng"}).status_code == 200
        assert client.get("/api/session").json()["authenticated"] is True
        path = settings.cache_dir / f"{VIDEO}.mp3"
        path.write_bytes(b"ID3audio-data")
        assert client.get(f"/api/stream/{VIDEO}").status_code == 200
        client.cookies.set("may_session", "tampered")
        assert client.get("/api/session").json()["authenticated"] is False


def test_login_rate_limit(settings):
    with TestClient(create_app(replace(settings, password="private"))) as client:
        for _ in range(5):
            assert client.post("/api/session", json={"password": "wrong"}).status_code == 401
        assert client.post("/api/session", json={"password": "wrong"}).status_code == 429


def test_search_filters_live_long_and_invalid_items_and_caches(settings, monkeypatch):
    calls = []

    async def runner(arguments, timeout):
        calls.append(arguments)
        return json.dumps({"entries": [
            {"id": VIDEO, "title": "Bước qua mùa cô đơn", "channel": "Vũ.", "duration": 343},
            {"id": "aaaaaaaaaaa", "duration": 5000},
            {"id": "bbbbbbbbbbb", "duration": 100, "live_status": "is_live"},
            {"id": "not-valid", "duration": 100},
            None,
        ]})

    monkeypatch.setattr("app.modules.music.run_process", runner)
    with TestClient(create_app(settings)) as client:
        result = client.get("/api/search", params={"q": "  Vũ   official  "})
        assert result.status_code == 200
        assert len(result.json()) == 1
        assert result.json()[0]["artist"] == "Vũ."
        assert result.json()[0]["artwork"] == f"https://i.ytimg.com/vi/{VIDEO}/hqdefault.jpg"
        client.get("/api/search", params={"q": "Vũ official"})
        assert len(calls) == 1
        assert calls[0][-2:] == ["--", "ytsearch12:Vũ official"]
        assert client.get("/api/search?q=a").status_code == 422
        assert client.get("/api/search", params={"q": " " * 3}).status_code == 422


def test_source_failure_is_a_user_facing_error(settings, monkeypatch):
    async def fail(*_args):
        raise ServiceError("Nguồn nhạc chưa phản hồi.", 504)

    monkeypatch.setattr("app.modules.music.run_process", fail)
    with TestClient(create_app(settings)) as client:
        result = client.get("/api/search?q=Vu")
        assert result.status_code == 504
        assert result.json() == {"error": {"message": "Nguồn nhạc chưa phản hồi."}}


@pytest.mark.parametrize("extension,mime", [("mp3", "audio/mpeg"), ("m4a", "audio/mp4")])
def test_audio_supports_safari_head_and_byte_ranges(settings, extension, mime):
    app = create_app(settings)
    payload = b"ID3" + bytes(range(100))
    (settings.cache_dir / f"{VIDEO}.{extension}").write_bytes(payload)
    with TestClient(app) as client:
        response = client.get(f"/api/stream/{VIDEO}", headers={"Range": "bytes=0-9"})
        assert response.status_code == 206
        assert response.content == payload[:10]
        assert response.headers["content-range"] == "bytes 0-9/103"
        assert response.headers["accept-ranges"] == "bytes"
        assert response.headers["content-type"].startswith(mime)
        assert client.get(f"/api/stream/{VIDEO}", headers={"Range": "bytes=-5"}).content == payload[-5:]
        assert client.get(f"/api/stream/{VIDEO}", headers={"Range": "bytes=999-"}).status_code == 416
        head = client.head(f"/api/stream/{VIDEO}")
        assert head.status_code == 200
        assert head.content == b""
        assert head.headers["content-length"] == str(len(payload))
        assert client.get("/api/stream/not-an-id").status_code == 422


def test_spa_fallback_never_exposes_api_or_parent_files(settings):
    settings.static_dir.mkdir()
    (settings.static_dir / "index.html").write_text("<h1>Mây</h1>", encoding="utf-8")
    (settings.static_dir.parent / "private.txt").write_text("secret", encoding="utf-8")
    with TestClient(create_app(settings)) as client:
        assert client.get("/library").status_code == 200
        assert client.get("/api/missing").status_code == 404
        assert client.get("/missing.js").status_code == 404
        assert "secret" not in client.get("/%2e%2e/private.txt").text


@pytest.mark.parametrize("extension", ["mp3", "m4a"])
def test_concurrent_requests_download_once(settings, monkeypatch, extension):
    settings = replace(settings, audio_format=extension)
    calls = []

    async def runner(arguments, timeout):
        calls.append(arguments)
        output_file(arguments, extension).write_bytes(b"audio-data")
        assert not (settings.cache_dir / f"{VIDEO}.{extension}").exists()
        await asyncio.sleep(.01)  # Another request must not receive the in-progress file.
        return ""

    monkeypatch.setattr("app.modules.music.run_process", runner)

    async def scenario():
        service = MusicService(settings)
        result = await asyncio.gather(service.audio(VIDEO), service.audio(VIDEO))
        assert result[0] == result[1]
        assert len(calls) == 1
        assert result[0].suffix == f".{extension}"
        assert result[0].read_bytes() == b"audio-data"
        assert calls[0][calls[0].index("--audio-format") + 1] == extension
        if extension == "m4a":
            assert "bestaudio[ext=m4a]/bestaudio/best" in calls[0]
        assert list(settings.cache_dir.iterdir()) == [result[0]]
        assert calls[0][-1] == f"https://www.youtube.com/watch?v={VIDEO}"
        await service.close()

    asyncio.run(scenario())


def test_download_failure_cleans_files_and_can_retry(settings, monkeypatch):
    count = 0

    async def runner(arguments, timeout):
        nonlocal count
        count += 1
        if count == 1:
            output_file(arguments, "webm").write_bytes(b"incomplete")
            raise ServiceError("Unavailable")
        output_file(arguments).write_bytes(b"ID3audio")
        return ""

    monkeypatch.setattr("app.modules.music.run_process", runner)

    async def scenario():
        service = MusicService(settings)
        with pytest.raises(ServiceError):
            await service.audio(VIDEO)
        assert not list(settings.cache_dir.iterdir())
        assert (await service.audio(VIDEO)).exists()
        assert count == 2
        await service.close()

    asyncio.run(scenario())


def test_cache_prunes_expired_files_and_enforces_budget(settings):
    service = MusicService(replace(settings, cache_bytes=20))
    old = settings.cache_dir / "aaaaaaaaaaa.mp3"
    recent = settings.cache_dir / "bbbbbbbbbbb.m4a"
    old.write_bytes(b"a" * 15)
    recent.write_bytes(b"b" * 15)
    os.utime(old, (time.time() - 100, time.time() - 100))
    service.prune(keep=recent)
    assert not old.exists()
    assert recent.exists()


def test_subprocess_errors_do_not_return_raw_stderr():
    with pytest.raises(ServiceError) as caught:
        asyncio.run(run_process([sys.executable, "-c", "import sys; sys.stderr.write('SECRET_INTERNAL_PATH'); sys.exit(1)"], 5))
    assert "SECRET_INTERNAL_PATH" not in caught.value.message


def test_subprocess_timeout_terminates_owned_process():
    with pytest.raises(ServiceError) as caught:
        asyncio.run(run_process([sys.executable, "-c", "import time; time.sleep(20)"], .05))
    assert caught.value.status == 504


@pytest.mark.parametrize("detail,category,status", [
    ("error: sign in to confirm you're not a bot; token=PRIVATE", "source_bot_verification", 502),
    ("http error 403: forbidden; signed_url=PRIVATE", "source_forbidden", 502),
    ("ffmpeg not found; internal_path=PRIVATE", "ffmpeg_missing", 503),
    ("no module named yt_dlp; internal_path=PRIVATE", "runtime_missing", 503),
    ("requested format is not available; token=PRIVATE", "source_no_formats", 502),
])
def test_source_error_classification_keeps_sensitive_details_private(detail, category, status):
    actual_category, message, actual_status = source_error(detail)
    assert actual_category == category
    assert actual_status == status
    assert "PRIVATE" not in message


def test_po_token_disabled_preserves_existing_command(settings):
    assert audio_command(replace(settings, pot_provider_dir="")) == base_command()


@pytest.mark.parametrize("outcome", ["success", "failure", "cancel"])
def test_cookie_secret_uses_disposable_copy_and_preserves_original(settings, monkeypatch, tmp_path, outcome):
    from pathlib import Path

    source = tmp_path / "private.txt"
    original = ("# Netscape HTTP Cookie File\n"
                ".youtube.com\tTRUE\t/\tTRUE\t0\tSID\tFAKE_TEST_ONLY\n"
                ".example.com\tTRUE\t/\tTRUE\t0\tOTHER\tUNRELATED\n")
    source.write_text(original, encoding="utf-8")
    temporary = []

    async def runner(arguments, timeout):
        cookie = Path(arguments[arguments.index("--cookies") + 1])
        temporary.append(cookie)
        assert cookie != source
        assert "FAKE_TEST_ONLY" in cookie.read_text(encoding="utf-8")
        assert "UNRELATED" not in cookie.read_text(encoding="utf-8")
        cookie.write_text("modified by downloader", encoding="utf-8")
        if outcome == "failure":
            raise ServiceError("Unavailable")
        if outcome == "cancel":
            raise asyncio.CancelledError()
        output_file(arguments).write_bytes(b"ID3audio")
        return ""

    monkeypatch.setattr("app.modules.music.run_process", runner)

    async def scenario():
        service = MusicService(replace(settings, youtube_cookie_file=str(source)))
        try:
            if outcome == "success":
                assert (await service.audio(VIDEO)).exists()
            else:
                expected = ServiceError if outcome == "failure" else asyncio.CancelledError
                with pytest.raises(expected):
                    await service.audio(VIDEO)
        finally:
            await service.close()

    asyncio.run(scenario())
    assert source.read_text(encoding="utf-8") == original
    assert len(temporary) == 1
    assert not temporary[0].parent.exists()


@pytest.mark.parametrize("content", [None, "PRIVATE_MALFORMED_COOKIE", "# Netscape HTTP Cookie File\n"])
def test_invalid_cookie_secret_fails_without_exposing_content(tmp_path, content, caplog, recwarn):
    source = tmp_path / "private-secret.txt"
    if content is not None:
        source.write_text(content, encoding="utf-8")
    with pytest.raises(ServiceError) as caught:
        with youtube_cookie_arguments(str(source)):
            pytest.fail("Invalid configuration must not run a download")
    assert caught.value.status == 503
    assert str(source) not in caught.value.message
    assert "PRIVATE_MALFORMED_COOKIE" not in caught.value.message + caplog.text
    assert not recwarn


def test_no_cookie_configuration_is_optional():
    with youtube_cookie_arguments("") as arguments:
        assert arguments == []


def test_prepare_api_returns_quickly_and_polling_does_not_start_more_downloads(settings, monkeypatch):
    calls = []

    async def runner(arguments, _timeout):
        calls.append(arguments)
        await asyncio.sleep(30)
        return ""

    monkeypatch.setattr("app.modules.music.run_process", runner)
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/tracks/{VIDEO}/status").status_code == 409
        response = client.post(f"/api/tracks/{VIDEO}/prepare")
        assert response.status_code == 202
        assert response.json() == {"ready": False}
        assert client.get(f"/api/tracks/{VIDEO}/status").json() == {"ready": False}
        assert client.post(f"/api/tracks/{VIDEO}/prepare").status_code == 202
        assert len(calls) == 1
        assert client.get("/api/tracks/invalid/status").status_code == 422


def test_preparation_status_reports_failure_and_explicit_prepare_can_retry(settings, monkeypatch):
    attempts = 0

    async def runner(arguments, _timeout):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ServiceError("Nguồn tạm bận.", 502)
        output_file(arguments).write_bytes(b"ID3complete")
        return ""

    monkeypatch.setattr("app.modules.music.run_process", runner)

    async def scenario():
        service = MusicService(settings)
        assert service.prepare(VIDEO) is False
        await asyncio.gather(*service.pending.values(), return_exceptions=True)
        with pytest.raises(ServiceError, match="Nguồn tạm bận"):
            service.preparation_status(VIDEO)
        assert service.prepare(VIDEO) is False
        await asyncio.gather(*service.pending.values())
        assert service.preparation_status(VIDEO) is True
        assert service.prepare(VIDEO) is True
        assert attempts == 2
        await service.close()

    asyncio.run(scenario())


def test_environment_cookie_secret_is_private_and_disposable(settings):
    import base64
    from pathlib import Path

    raw = b"# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tSID\tFAKE_ENV_ONLY\n"
    encoded = base64.b64encode(raw).decode("ascii")
    assert encoded not in repr(replace(settings, youtube_cookies_base64=encoded))
    with youtube_cookie_arguments("", encoded) as arguments:
        cookie = Path(arguments[1])
        assert "FAKE_ENV_ONLY" in cookie.read_text(encoding="utf-8")
    assert not cookie.parent.exists()


@pytest.mark.parametrize("source,encoded", [("", "INVALID_SECRET!"), ("", "a" * 1400001), ("private", "AAAA")])
def test_invalid_environment_cookie_is_rejected_without_disclosure(source, encoded):
    with pytest.raises(ServiceError) as caught:
        with youtube_cookie_arguments(source, encoded):
            pytest.fail("Must reject invalid secret")
    assert caught.value.status == 503
    assert encoded not in caught.value.message


def test_po_token_configuration_uses_compiled_script_and_rejects_injected_clients(settings, monkeypatch, tmp_path):
    provider = tmp_path / "provider"
    (provider / "build").mkdir(parents=True)
    (provider / "build" / "generate_once.js").touch()
    monkeypatch.setattr("app.modules.music.version", lambda _name: "2.0.2")
    monkeypatch.setattr("app.modules.music.shutil.which", lambda _name: "node")
    enabled = replace(settings, pot_provider_dir=str(provider), youtube_player_clients="mweb")
    command = audio_command(enabled)
    assert "youtube:player_client=mweb;fetch_pot=auto" in command
    assert "youtube:player_client=mweb;fetch_pot=always" in audio_command(replace(enabled, youtube_pot_policy="always"))
    with pytest.raises(ServiceError):
        audio_command(replace(enabled, youtube_pot_policy="injected"))
    assert f"youtubepot-bgutilscript:server_home={provider.resolve()}" in command
    assert "--no-warnings" not in command
    with pytest.raises(ServiceError) as error:
        audio_command(replace(enabled, youtube_player_clients="mweb;po_token=INJECTED"))
    assert error.value.status == 503
    with pytest.raises(ServiceError):
        audio_command(replace(enabled, pot_provider_dir=str(tmp_path / "missing")))


def test_po_token_diagnostics_report_provider_and_request_without_raw_details(caplog):
    script = (
        "import sys; "
        "print('[debug] PO Token Providers: bgutil:script-node-2.0.2 (external)'); "
        "print('[pot:bgutil:script-node] Generating a gvs PO Token for mweb client'); "
        "print('[debug] Retrieved a gvs PO Token for mweb client'); "
        "sys.stderr.write('Sign in to confirm you are not a bot; PRIVATE_SAMPLE_VALUE'); "
        "sys.exit(1)"
    )
    with pytest.raises(ServiceError):
        asyncio.run(run_process([sys.executable, "-c", script], 5))
    assert "pot_provider_loaded=True pot_requested=True" in caplog.text
    assert "pot_retrieved=True pot_error=False" in caplog.text
    assert "PRIVATE_SAMPLE_VALUE" not in caplog.text
