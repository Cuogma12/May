from __future__ import annotations

import gc
import hashlib
import json
import shutil
import tempfile
import time
import wave
from pathlib import Path

from .core.characters import FilmMemory
from .core.context import ContextTranslator, context_payload, create_translator, default_batch_size
from .core.engines import Report, load_whisper
from .core.media import extract_audio, probe, run, tempo_filters
from .core.mt import DEFAULT_DEVICE, DEFAULT_MODEL
from .core.subtitles import Cue, atomic_text, load_memory, load_project, save_project, srt_text, validate_cues
from .core.translation import FAILED_TRANSLATION, translation_issue
from .core.voice import DEFAULT_VOICE, SingleVoiceNarrator, has_untranslated_cjk


def create_workspace(parent: Path, source: Path) -> Path:
    parent.mkdir(parents=True, exist_ok=True)
    name = "".join(c if c.isalnum() or c in " -_" else "_" for c in source.stem)[:70].strip() or "phim"
    root = parent / f"{name} - {time.strftime('%Y%m%d-%H%M%S')}"
    candidate, i = root, 1
    while True:
        try:
            candidate.mkdir()
            return candidate
        except FileExistsError:
            i += 1
            candidate = root.with_name(f"{root.name}-{i}")


def save_subtitles(
    workspace: Path, source: Path, duration: float, cues: list[Cue], memory: FilmMemory | None = None
) -> None:
    atomic_text(workspace / "vietsub.srt", srt_text(cues))
    save_project(workspace / "project.may.json", source, duration, cues, memory)


def repair_narration_text(
    cues,
    memory,
    workspace,
    source,
    duration,
    report,
    *,
    translation_model: str = DEFAULT_MODEL,
    translation_device: str = DEFAULT_DEVICE,
):
    indices = [i for i, cue in enumerate(cues) if has_untranslated_cjk(cue.text)]
    if not indices:
        return
    report(f"Dịch nốt {len(indices)} câu còn chữ Trung trước khi tạo thuyết minh…", 0)
    translator = _build_translator(
        lambda message, _: report(message, 0),
        translation_model=translation_model,
        translation_device=translation_device,
    )
    try:
        for n, index in enumerate(indices):
            payload = context_payload(cues, index, index + 1, memory)
            payload["translate"][0]["source"] = cues[index].text
            for attempt in range(2):
                result = translator.batch(payload, [index])
                text = result[index]["text"]
                if not has_untranslated_cjk(text):
                    break
                if attempt == 1:
                    raise ValueError(f"Câu {index + 1} vẫn còn chữ Trung; chưa tạo giọng để tránh mất thoại.")
            cues[index].text = text
            save_subtitles(workspace, source, duration, cues, memory)
            report(f"Đã sửa {n + 1}/{len(indices)} câu chưa dịch.", 0)
    finally:
        translator.close()
        gc.collect()


def audio_chunks(audio: Path, target: Path, seconds: int = 300):
    """Bound decoder RAM for feature films; one second of context either side of each chunk."""
    with wave.open(str(audio), "rb") as source:
        rate, total = source.getframerate(), source.getnframes()
        duration = total / rate
        for first in range(0, total, seconds * rate):
            last = min(total, first + seconds * rate)
            context_first, context_last = max(0, first - rate), min(total, last + rate)
            source.setpos(context_first)
            with wave.open(str(target), "wb") as chunk:
                chunk.setparams(source.getparams())
                chunk.writeframes(source.readframes(context_last - context_first))
            yield target, context_first / rate, first / rate, last / rate, duration


def transcribe(
    source: Path,
    workspace: Path,
    model_name: str,
    language: str,
    report: Report,
    memory: FilmMemory | None = None,
    speakers: bool = False,
    max_speakers: int = 12,
    warnings: list[str] | None = None,
) -> list[Cue]:
    if model_name not in {"tiny", "base", "small"}:
        raise ValueError("Model nhận thoại chưa được hỗ trợ.")
    audio = workspace / "speech.wav"
    try:
        report("Tách âm thanh từ phim…", 0.02)
        extract_audio(source, audio)
        report(f"Nạp Whisper {model_name}. Lần đầu cần tải model, có thể mất vài phút…", 0.05)
        model = load_whisper(model_name, report)
        detected_language = None if language == "auto" else language
        cues = []
        with tempfile.TemporaryDirectory(prefix="may-asr-", dir=workspace) as temp:
            for chunk, offset, first, last, duration in audio_chunks(audio, Path(temp) / "chunk.wav"):
                segments, recognition = model.transcribe(
                    str(chunk),
                    language=detected_language,
                    task="transcribe",
                    vad_filter=True,
                    beam_size=3,
                    condition_on_previous_text=False,
                    word_timestamps=speakers,
                )
                if detected_language is None:
                    detected_language = getattr(recognition, "language", None)
                for segment in segments:
                    for part in sentence_parts(segment):
                        part_start, part_end, text = part
                        start, end = max(first, offset + part_start), min(last, offset + part_end)
                        bounded_end = min(offset + part_end, last + 1, duration)
                        midpoint = (offset + part_start + bounded_end) / 2
                        if not first <= midpoint < last or not text.strip() or end <= start:
                            continue
                        cues.append(Cue(start, end, text.strip(), text.strip()))
                        report(
                            f"Nhận thoại: {end:.0f} / {duration:.0f} giây",
                            0.08 + 0.32 * min(1, end / max(1, duration)),
                        )
                report(
                    f"Đã nhận thoại {last:.0f} / {duration:.0f} giây", 0.08 + 0.32 * last / max(1, duration)
                )
        if not cues:
            raise ValueError("Không nhận được lời thoại. Kiểm tra audio hoặc chọn đúng ngôn ngữ nguồn.")
        # Persist the recognized text before loading a separate model to keep CPU/RAM usage low.
        atomic_text(workspace / "source.original.srt", srt_text(cues))
        atomic_text(
            workspace / "recognition.json",
            json.dumps(
                {
                    "language": detected_language or "auto",
                    "task": "transcribe",
                    "model": model_name,
                    "translation_path": "original-to-vietnamese",
                }
            ),
        )
        del model
        gc.collect()
        if speakers and memory is not None:
            from .core.speakers import tag_speakers

            try:
                tag_speakers(audio, cues, memory, lambda msg, f: report(msg, 0.41 + 0.1 * f), max_speakers)
            except Exception as error:
                if warnings is not None:
                    warnings.append(f"Nhận người nói không hoàn thành; dùng giọng trung tính: {error}")
                for cue in cues:
                    cue.speaker, cue.confidence = "unknown", 0
                memory.ensure("unknown")
        if memory is not None:
            for cue in cues:
                memory.ensure(cue.speaker)
        return cues
    finally:
        audio.unlink(missing_ok=True)


def sentence_parts(segment):
    words = getattr(segment, "words", None)
    if not words:
        return [(segment.start, segment.end, segment.text)]
    groups, current = [], []
    for word in words:
        current.append(word)
        if word.word.strip().endswith((".", "?", "!", "。", "？", "！")) or word.end - current[0].start >= 7:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return [(g[0].start, g[-1].end, "".join(w.word for w in g)) for g in groups]


def _write_silence(output: wave.Wave_write, frames: int, rate: int) -> None:
    block = bytes(rate * 2)
    while frames:
        count = min(frames, rate)
        output.writeframesraw(block[: count * 2])
        frames -= count


def assemble_narration(
    cues: list[Cue],
    duration: float,
    target: Path,
    narrator,
    report: Report,
    warnings: list[str] | None = None,
    borrow_gaps: bool = False,
    cache_voice: bool = False,
) -> None:
    """Stream the timeline to disk; fit every utterance into its own slot without overlap."""
    validate_cues(cues)
    rate, cursor = 22050, 0
    partial = target.with_suffix(".partial.wav")
    cache = target.parent / ".narration-cache"
    if cache_voice:
        cache.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="may-voice-", dir=target.parent) as temp:
            work = Path(temp)
            with wave.open(str(partial), "wb") as output:
                output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                for i, cue in enumerate(cues):
                    start_frame = max(cursor, round(cue.start * rate))
                    end = min(
                        duration,
                        cue.end + (0.8 if borrow_gaps else 0),
                        cues[i + 1].start if i + 1 < len(cues) else duration,
                    )
                    end_frame = round(end * rate)
                    if end_frame <= start_frame:
                        raise ValueError(
                            f"Câu {i + 1} chồng lấn hoặc nằm ngoài thời lượng phim. Sửa mốc thời gian."
                        )
                    _write_silence(output, start_frame - cursor, rate)
                    raw, fitted = work / "raw.wav", work / "fitted.wav"
                    key = hashlib.sha256(
                        json.dumps(
                            {
                                "version": 1,
                                "text": cue.text,
                                "speaker": cue.speaker,
                                "emotion": cue.emotion,
                                "voice": getattr(narrator, "voice_name", type(narrator).__name__),
                            },
                            sort_keys=True,
                        ).encode()
                    ).hexdigest()
                    cached = cache / f"{key}.wav"
                    reusable = False
                    if cache_voice and cached.exists():
                        try:
                            with wave.open(str(cached), "rb") as audio:
                                reusable = (
                                    audio.getnframes() > 0
                                    and audio.getnchannels() == 1
                                    and audio.getsampwidth() == 2
                                    and len(audio.readframes(audio.getnframes())) == audio.getnframes() * 2
                                )
                        except (wave.Error, EOFError, OSError):
                            pass
                    if reusable:
                        shutil.copyfile(cached, raw)
                    else:
                        try:
                            if hasattr(narrator, "speak_cue"):
                                narrator.speak_cue(cue, raw)
                            else:
                                narrator.speak(cue.text, raw)
                        except (ValueError, RuntimeError) as error:
                            raise RuntimeError(f"Câu {i + 1}: {error}") from error
                        if cache_voice:
                            staging = cached.with_suffix(".tmp")
                            shutil.copyfile(raw, staging)
                            staging.replace(cached)
                    with wave.open(str(raw), "rb") as audio:
                        spoken = audio.getnframes() / audio.getframerate()
                    slot = (end_frame - start_frame) / rate
                    if spoken / slot > 2 and warnings is not None:
                        warnings.append(f"Câu {i + 1}: giọng đọc tăng tốc {spoken / slot:.1f}× để khớp phim.")
                    # Preserve normal speed for short lines; compress long lines to prevent drift.
                    filters = tempo_filters(max(1, spoken / slot)) + f",apad,atrim=duration={slot:.8f}"
                    pitch = narrator.pitch_for(cue) if hasattr(narrator, "pitch_for") else 1.0
                    if pitch != 1:
                        with wave.open(str(raw), "rb") as raw_audio:
                            raw_rate = raw_audio.getframerate()
                        filters = (
                            f"asetrate={round(raw_rate * pitch)},aresample={rate},"
                            + tempo_filters(1 / pitch)
                            + ","
                            + filters
                        )
                    run(
                        [
                            "ffmpeg",
                            "-nostdin",
                            "-loglevel",
                            "error",
                            "-y",
                            "-i",
                            str(raw),
                            "-af",
                            filters,
                            "-ar",
                            str(rate),
                            "-ac",
                            "1",
                            "-c:a",
                            "pcm_s16le",
                            str(fitted),
                        ],
                        timeout=180,
                    )
                    with wave.open(str(fitted), "rb") as audio:
                        remaining = end_frame - start_frame
                        while remaining > 0:
                            block = audio.readframes(min(remaining, rate))
                            if not block:
                                _write_silence(output, remaining, rate)
                                break
                            output.writeframesraw(block)
                            remaining -= len(block) // 2
                    cursor = end_frame
                    report(f"Tạo thuyết minh: {i + 1} / {len(cues)} câu", (i + 1) / len(cues))
                _write_silence(output, max(0, round(duration * rate) - cursor), rate)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def _build_translator(
    report: Report,
    *,
    translation_model: str = DEFAULT_MODEL,
    translation_device: str = DEFAULT_DEVICE,
):
    if translation_model == "api":
        return create_translator(report, model="api", device=translation_device)
    if translation_model == DEFAULT_MODEL and translation_device == DEFAULT_DEVICE:
        return ContextTranslator(report)
    return ContextTranslator(report, model_key=translation_model, device=translation_device)


def generate(config: dict, report: Report, publish) -> None:
    resume_project = Path(config["resume_project"]) if config.get("resume_project") else None
    completed = 0
    if resume_project:
        resumed_source, resumed_duration, resumed_cues = load_project(resume_project)
        completed = resume_position(resume_project, config.get("completed"))
        if resumed_source.resolve() != Path(config["source"]).resolve():
            raise ValueError("Phim không khớp dự án cần tiếp tục.")
    source = Path(config["source"]).resolve()
    info = probe(source)
    if not info["has_video"] or not info["has_audio"]:
        raise ValueError("Chọn phim có cả hình ảnh và âm thanh để nhận lời thoại.")
    workspace = create_workspace(Path(config["output"]), source)
    publish({"event": "workspace", "path": str(workspace)})
    warnings = []
    if resume_project:
        if abs(resumed_duration - info["duration"]) > 1:
            raise ValueError("Thời lượng phim đã thay đổi; không thể tiếp tục checkpoint.")
        for filename in ("recognition.json", "source.original.srt"):
            original = resume_project.parent / filename
            if original.exists():
                shutil.copy2(original, workspace / filename)
        memory, cues = load_memory(resume_project), resumed_cues
        report(f"Tiếp tục từ câu {completed + 1} / {len(cues)}; giữ các câu đã dịch.", 0.73)
    else:
        memory = FilmMemory.from_dict(config.get("memory"))
        cues = transcribe(
            source,
            workspace,
            config["model"],
            config["language"],
            report,
            memory,
            speakers=config.get("speakers", False),
            max_speakers=config.get("max_speakers", 12),
            warnings=warnings,
        )
    atomic_text(
        workspace / "job-settings.json",
        json.dumps(
            {k: v for k, v in config.items() if k not in {"resume_project", "completed"}}, ensure_ascii=False
        ),
    )
    for cue in cues:
        cue.end = min(cue.end, info["duration"])
    source_language = config["language"]
    recognition_file = workspace / "recognition.json"
    if recognition_file.exists():
        source_language = json.loads(recognition_file.read_text(encoding="utf-8"))["language"]
    save_project(workspace / "project.may.json", source, info["duration"], cues, memory)
    publish({"event": "subtitles", "project": str(workspace / "project.may.json")})
    translation_model = str(config.get("translation_model") or DEFAULT_MODEL)
    translation_device = str(config.get("translation_device") or DEFAULT_DEVICE)
    if source_language != "vi":
        context_options = {} if config.get("context", True) else {"compact": True}
        if translation_model != DEFAULT_MODEL:
            context_options["translation_model"] = translation_model
        if translation_device != DEFAULT_DEVICE:
            context_options["translation_device"] = translation_device
        if resume_project:
            refine_context(
                cues,
                memory,
                workspace,
                source,
                info["duration"],
                report,
                warnings,
                start_index=completed,
                **context_options,
            )
        else:
            refine_context(
                cues, memory, workspace, source, info["duration"], report, warnings, **context_options
            )
        publish({"event": "subtitles", "project": str(workspace / "project.may.json")})
    save_subtitles(workspace, source, info["duration"], cues, memory)
    narration = None
    if config.get("narration", True):
        repair_narration_text(
            cues,
            memory,
            workspace,
            source,
            info["duration"],
            report,
            translation_model=translation_model,
            translation_device=translation_device,
        )
        publish({"event": "subtitles", "project": str(workspace / "project.may.json")})
        report(f"Chuẩn bị một giọng {DEFAULT_VOICE} cho toàn bộ phim…", 0.91)
        narrator = SingleVoiceNarrator(lambda msg, _: report(msg, 0.91))
        narration = workspace / "narration.wav"
        assemble_narration(
            cues,
            info["duration"],
            narration,
            narrator,
            lambda msg, fraction: report(msg, 0.92 + 0.07 * fraction),
            warnings,
            borrow_gaps=True,
            cache_voice=True,
        )
        publish({"event": "narration", "path": str(narration)})
        save_voice_info(workspace)
        del narrator
        gc.collect()
    if config.get("auto_export", True):
        from .core.media import export_video

        report("Tự động xuất phim có vietsub và thuyết minh…", 0.99)
        target = workspace / "phim-vietsub.mp4"
        export_video(
            source,
            workspace / "vietsub.srt",
            target,
            narration,
            config.get("original_volume", 0.18),
            config.get("burn", True),
            cleanup=config.get("cleanup"),
            video_bitrate_mbps=config.get("video_bitrate_mbps"),
        )
        publish({"event": "exported", "path": str(target)})
    write_quality_report(workspace, cues, memory, warnings)
    publish({"event": "quality", "warnings": len(warnings), "path": str(workspace / "quality-report.json")})
    report(
        "Hoàn tất tự động. Video và phụ đề nằm trong thư mục dự án."
        + (f" Có {len(warnings)} lưu ý trong báo cáo." if warnings else ""),
        1,
    )


def resume_position(project: Path, explicit: int | None = None) -> int:
    data = json.loads(project.read_text(encoding="utf-8"))
    if explicit is None:
        state = json.loads((project.parent / "context-progress.json").read_text(encoding="utf-8"))
        if state["project_sha256"] != hashlib.sha256(project.read_bytes()).hexdigest():
            raise ValueError("Phụ đề đã thay đổi sau checkpoint; không tự bỏ qua câu.")
        explicit = state["completed"]
    if type(explicit) is not int or not 0 <= explicit <= len(data["cues"]):
        raise ValueError("Mốc tiếp tục không hợp lệ.")
    return explicit


def refine_context(
    cues,
    memory,
    workspace,
    source,
    duration,
    report,
    warnings,
    *,
    start_index=0,
    compact=False,
    translation_model: str = DEFAULT_MODEL,
    translation_device: str = DEFAULT_DEVICE,
):
    translator = None

    def checkpoint():
        save_project(workspace / "project.may.json", source, duration, cues, memory)
        atomic_text(workspace / "translation-review.json", json.dumps([
            {"cue": i + 1, "start": cue.start, "end": cue.end, "source": cue.source}
            for i, cue in enumerate(cues) if cue.text == FAILED_TRANSLATION
        ], ensure_ascii=False, indent=2))
        atomic_text(workspace / "translation-draft.srt", srt_text(cues))
        atomic_text(
            workspace / "context-progress.json",
            json.dumps(
                {
                    "completed": getattr(translator, "completed_cues", start_index),
                    "project_sha256": hashlib.sha256(
                        (workspace / "project.may.json").read_bytes()
                    ).hexdigest(),
                }
            ),
        )

    try:
        checkpoint()
        if start_index < len(cues):
            report("Dịch trực tiếp thoại gốc → tiếng Việt theo ngữ cảnh…", 0.52)
            translator = _build_translator(
                lambda msg, _: report(msg, 0.52),
                translation_model=translation_model,
                translation_device=translation_device,
            )
            translate_fn = (
                translator.translate
                if hasattr(translator, "translate")
                else lambda *args, **kwargs: ContextTranslator.translate(translator, *args, **kwargs)
            )
            extra_kwargs = {}
            if compact:
                extra_kwargs["compact"] = True
            if translation_model == "api":
                extra_kwargs["batch_size"] = default_batch_size(translation_model)
            translate_fn(
                cues,
                memory,
                lambda msg, f: report(msg, 0.53 + 0.36 * f),
                checkpoint,
                warnings,
                start_index=start_index,
                **extra_kwargs,
            )
    finally:
        if translator:
            translator.close()
        gc.collect()
    for index, cue in enumerate(cues):
        problem = translation_issue(cue.text, cue.source, memory.glossary)
        if problem:
            raise ValueError(f"Câu {index + 1}: {problem} Chưa xuất bản dịch hoặc tạo giọng.")
    save_subtitles(workspace, source, duration, cues, memory)


def write_quality_report(workspace, cues, memory, warnings):
    for index, cue in enumerate(cues):
        prefix = f"Câu {index + 1}:"
        if cue.text == FAILED_TRANSLATION and not any(w.startswith(prefix) for w in warnings):
            warnings.append(f"{prefix} chưa dịch được; giữ mốc thời gian và bỏ đọc thuyết minh.")
    unknown = sum(c.speaker == "unknown" for c in cues)
    if unknown:
        warnings.append(f"{unknown} câu chưa rõ người nói, đã dùng giọng trung tính.")
    atomic_text(
        workspace / "quality-report.json",
        json.dumps(
            {
                "cue_count": len(cues),
                "characters": len(memory.characters),
                "unknown_speaker_cues": unknown,
                "warnings": warnings,
                "speaker_method": "cue-level embedding clustering; labels are not real-world identities",
                "emotion_method": "text hints with rate/volume controls, not emotion reconstruction",
                "translation_mode": "local models; automatic checks do not guarantee semantic correctness",
            },
            ensure_ascii=False,
            indent=2,
        ),
    )


def save_voice_info(workspace: Path) -> None:
    atomic_text(
        workspace / "narration-settings.json",
        json.dumps(
            {
                "voice": DEFAULT_VOICE,
                "engine": "VieNeu-TTS v3 Turbo",
                "backend": "onnx",
                "mode": "single",
                "model_sample_rate": 48000,
                "timeline_sample_rate": 22050,
            },
            ensure_ascii=False,
            indent=2,
        ),
    )


def dub_project(config: dict, report: Report, publish) -> None:
    project = Path(config["project"])
    source, duration, cues = load_project(project)
    if any(has_untranslated_cjk(cue.text) for cue in cues):
        memory = load_memory(project)
        workspace = create_workspace(project.parent.parent, source)
        save_subtitles(workspace, source, duration, cues, memory)
        atomic_text(workspace / "job-settings.json", json.dumps(config, ensure_ascii=False))
        publish({"event": "subtitles", "project": str(workspace / "project.may.json")})
        repair_narration_text(
            cues,
            memory,
            workspace,
            source,
            duration,
            report,
            translation_model=str(config.get("translation_model") or DEFAULT_MODEL),
            translation_device=str(config.get("translation_device") or DEFAULT_DEVICE),
        )
        project = workspace / "project.may.json"
    target = project.parent / "narration.wav"
    if target.exists():
        raise ValueError("Đã có thuyết minh. Lưu phiên bản phụ đề mới trước khi tạo lại.")
    export_target = project.parent / "phim-vietsub.mp4"
    if config.get("auto_export") and export_target.exists():
        raise ValueError("Đã có phim xuất; chọn phiên bản dự án mới để giữ kết quả cũ.")
    publish({"event": "subtitles", "project": str(project)})
    memory = load_memory(project)
    for cue in cues:
        memory.ensure(cue.speaker)
    for index, cue in enumerate(cues):
        problem = translation_issue(cue.text, cue.source, memory.glossary)
        if problem:
            raise ValueError(f"Câu {index + 1}: {problem} Cần dịch lại từ thoại gốc trước khi tạo giọng.")
    narrator = SingleVoiceNarrator(lambda msg, _: report(msg, 0.02))
    warnings = []
    assemble_narration(
        cues,
        duration,
        target,
        narrator,
        lambda msg, f: report(msg, f * 0.9 if config.get("auto_export") else f),
        warnings,
        borrow_gaps=True,
        cache_voice=True,
    )
    save_voice_info(project.parent)
    write_quality_report(project.parent, cues, memory, warnings)
    publish({"event": "narration", "path": str(target)})
    if config.get("auto_export"):
        from .core.media import export_video

        del narrator
        gc.collect()
        report("Tự động xuất phim có vietsub và thuyết minh…", 0.95)
        export_video(
            source,
            project.parent / "vietsub.srt",
            export_target,
            target,
            config.get("original_volume", 0.18),
            config.get("burn", True),
            cleanup=config.get("cleanup"),
            video_bitrate_mbps=config.get("video_bitrate_mbps"),
        )
        publish({"event": "exported", "path": str(export_target)})
    report("Đã tạo xong thuyết minh.", 1)


def retranslate_project(config, report, publish):
    project = Path(config["project"])
    source, duration, cues = load_project(project)
    if any(not cue.source.strip() for cue in cues):
        raise ValueError("Dự án nhập từ SRT không có thoại nguồn để dịch lại.")
    memory = load_memory(project)
    workspace = create_workspace(Path(config["output"]), source)
    warnings = []
    refine_context(
        cues,
        memory,
        workspace,
        source,
        duration,
        report,
        warnings,
        translation_model=str(config.get("translation_model") or DEFAULT_MODEL),
        translation_device=str(config.get("translation_device") or DEFAULT_DEVICE),
    )
    write_quality_report(workspace, cues, memory, warnings)
    publish({"event": "subtitles", "project": str(workspace / "project.may.json")})
    report("Đã dịch theo hồ sơ. Bản mới lưu riêng; có thể tạo lại thuyết minh.", 1)
