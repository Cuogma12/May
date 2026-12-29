def main() -> int:
    import argparse
    from pathlib import Path

    from .core.engines import configure_storage, data_dir

    configure_storage()

    parser = argparse.ArgumentParser(description="Mây Cinema · dịch, thuyết minh và xuất phim tự động")
    parser.add_argument("video", nargs="?", help="File phim; bỏ trống để mở giao diện desktop")
    parser.add_argument("--output", type=Path, default=data_dir() / "outputs")
    parser.add_argument("--model", choices=["tiny", "base", "small"], default="small")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--fast", action="store_true", help="Dịch trực tiếp với ít ngữ cảnh hơn")
    parser.add_argument("--resume-job", type=Path, help="Tiếp tục tác vụ từ checkpoint đã lưu")
    args = parser.parse_args()
    if args.resume_job:
        import json

        from .ui import run_app

        return run_app(json.loads(args.resume_job.read_text(encoding="utf-8")))
    if args.video:
        from .core.voice import configure_voice_cache

        configure_voice_cache()
        from .pipeline import generate
        from .worker import emit, report

        try:
            generate(
                {
                    "source": args.video,
                    "output": str(args.output),
                    "model": args.model,
                    "language": args.language,
                    "context": not args.fast,
                },
                report,
                emit,
            )
            return 0
        except KeyboardInterrupt:
            emit({"event": "cancelled"})
            return 130
        except Exception as error:
            emit({"event": "error", "message": str(error)})
            return 1

    from .ui import run_app

    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
