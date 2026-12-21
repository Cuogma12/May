import hmac
import shutil
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.core.errors import ServiceError
from app.core.security import Access
from app.modules.music import MusicService, Track


class Login(BaseModel):
    password: str = Field(max_length=256)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    music = MusicService(config)
    access = Access(config.password, config.session_secret)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        music.prune()
        yield
        await music.close()

    app = FastAPI(title="Mây", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.music = music

    @app.exception_handler(ServiceError)
    async def service_error(_request: Request, error: ServiceError):
        return JSONResponse({"error": {"message": error.message}}, status_code=error.status)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "ffmpeg": bool(shutil.which("ffmpeg")), "node": bool(shutil.which("node")),
                "po_token_configured": bool(config.pot_provider_dir)}

    @app.get("/api/session")
    async def session(request: Request):
        return {"authenticated": access.authenticated(request), "protected": bool(config.password)}

    @app.post("/api/session")
    async def login(body: Login, request: Request, response: Response):
        access.limit(request, "login", 5)
        if config.password and not hmac.compare_digest(body.password.encode(), config.password.encode()):
            raise ServiceError("Mật khẩu chưa đúng.", 401)
        response.set_cookie("may_session", access.token(), httponly=True, secure=config.secure_cookie,
                            samesite="strict", max_age=30 * 86400, path="/")
        return {"authenticated": True}

    @app.get("/api/search", response_model=list[Track])
    async def search(request: Request, q: str = Query(min_length=2, max_length=100)):
        access.require(request)
        access.limit(request)
        if len(q.strip()) < 2:
            raise ServiceError("Nhập ít nhất 2 ký tự để tìm nhạc.", 422)
        return await music.search(q)

    @app.post("/api/tracks/{video_id}/prepare")
    async def prepare(video_id: str, request: Request):
        access.require(request)
        access.limit(request, "prepare", 15)
        ready = music.prepare(video_id)
        return JSONResponse({"ready": ready}, status_code=200 if ready else 202)

    @app.get("/api/tracks/{video_id}/status")
    async def preparation_status(video_id: str, request: Request):
        access.require(request)
        access.limit(request, "status", 180)
        return {"ready": music.preparation_status(video_id)}

    @app.api_route("/api/stream/{video_id}", methods=["GET", "HEAD"])
    async def stream(video_id: str, request: Request):
        access.require(request)
        access.limit(request, "stream", 180)
        file = await music.audio(video_id)
        # Complete AAC/M4A or MP3 files retain byte ranges for Safari seeking.
        return FileResponse(file, media_type="audio/mp4" if file.suffix == ".m4a" else "audio/mpeg")

    @app.get("/{path:path}")
    async def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"error": {"message": "Không tìm thấy API."}}, status_code=404)
        root = config.static_dir.resolve()
        target = (root / path).resolve()
        if target.is_relative_to(root) and target.is_file():
            return FileResponse(target)
        if path and "." in path.rsplit("/", 1)[-1]:
            return Response(status_code=404)
        if (root / "index.html").exists():
            return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})
        return JSONResponse({"message": "Chạy frontend dev server hoặc npm run build trước."}, status_code=503)

    return app


app = create_app()
