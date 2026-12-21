"""Experimental cue-level speaker tagging. Identities are local labels, never face recognition."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from .characters import FilmMemory
from .engines import Report, download, model_dir
from .subtitles import Cue

SPEAKER_MODEL = "3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx"
SPEAKER_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/" + SPEAKER_MODEL
)


class SpeakerEncoder:
    def __init__(self, report: Report):
        import onnxruntime as ort

        path = model_dir() / "speakers" / SPEAKER_MODEL
        download(SPEAKER_URL, path, report)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(path), sess_options=options, providers=["CPUExecutionProvider"]
        )

    def encode(self, samples: np.ndarray) -> np.ndarray | None:
        import kaldi_native_fbank as knf

        options = knf.FbankOptions()
        options.frame_opts.samp_freq = 16000
        options.frame_opts.dither = 0
        options.mel_opts.num_bins = 80
        options.mel_opts.high_freq = 0
        features = knf.OnlineFbank(options)
        features.accept_waveform(16000, (samples * 32768).tolist())
        features.input_finished()
        if features.num_frames_ready < 10:
            return None
        frames = np.stack([features.get_frame(i) for i in range(features.num_frames_ready)])
        frames = frames - frames.mean(axis=0, keepdims=True)
        vector = np.asarray(
            self.session.run(
                None, {self.session.get_inputs()[0].name: frames[np.newaxis].astype(np.float32)}
            )[0]
        ).reshape(-1)
        norm = np.linalg.norm(vector)
        return vector / norm if norm > 1e-8 else None


def cluster_speakers(
    vectors: list[np.ndarray | None], max_speakers: int = 12, threshold: float = 0.65
) -> list[tuple[str, float]]:
    if not 1 <= max_speakers <= 20:
        raise ValueError("Số người nói cần nằm trong 1–20.")
    centers: list[np.ndarray] = []
    counts: list[int] = []
    labels = []
    for vector in vectors:
        if vector is None:
            labels.append(("unknown", 0.0))
            continue
        vector = np.asarray(vector, dtype=np.float32)
        if not np.all(np.isfinite(vector)) or np.linalg.norm(vector) < 1e-8:
            labels.append(("unknown", 0.0))
            continue
        vector = vector / np.linalg.norm(vector)
        scores = [float(np.dot(vector, center)) for center in centers]
        index = int(np.argmax(scores)) if scores else -1
        similarity = scores[index] if scores else -1
        if similarity < threshold and len(centers) < max_speakers:
            centers.append(vector.copy())
            counts.append(1)
            index, similarity = len(centers) - 1, 1.0
        elif similarity >= threshold:
            center = centers[index] * counts[index] + vector
            centers[index] = center / np.linalg.norm(center)
            counts[index] += 1
        else:
            # Reaching the user limit is not evidence for assigning an unrelated voice.
            labels.append(("unknown", max(0, similarity)))
            continue
        labels.append((f"speaker_{index + 1}", min(1.0, max(0.0, similarity))))
    return labels


def tag_speakers(
    audio: Path, cues: list[Cue], memory: FilmMemory, report: Report, max_speakers: int = 12, encoder=None
) -> None:
    encoder = encoder or SpeakerEncoder(lambda msg, _: report(msg, 0))
    vectors = []
    with wave.open(str(audio), "rb") as source:
        if source.getframerate() != 16000 or source.getnchannels() != 1 or source.getsampwidth() != 2:
            raise ValueError("Nhận người nói cần WAV mono 16 kHz, PCM16.")
        for i, cue in enumerate(cues):
            # Use up to eight seconds per cue; never load a full-length movie into RAM.
            start = max(0, round(cue.start * 16000))
            length = min(round((cue.end - cue.start) * 16000), 8 * 16000)
            source.setpos(min(start, source.getnframes()))
            samples = np.frombuffer(source.readframes(length), dtype="<i2").astype(np.float32) / 32768
            if len(samples) < 0.65 * 16000 or np.sqrt(np.mean(samples * samples)) < 0.003:
                vectors.append(None)
            else:
                vectors.append(encoder.encode(samples))
            report(f"Phân biệt người nói: {i + 1} / {len(cues)} câu", (i + 1) / max(1, len(cues)))
    labels = cluster_by_quality(vectors, [cue.end - cue.start for cue in cues], max_speakers)
    for cue, (speaker, confidence) in zip(cues, labels, strict=True):
        cue.speaker, cue.confidence = speaker, confidence
        memory.ensure(speaker)


def cluster_by_quality(vectors, durations, max_speakers=12):
    """Discover profiles from longer utterances before assigning short interjections."""
    anchors = [
        i for i, (v, d) in enumerate(zip(vectors, durations, strict=True)) if v is not None and d >= 1.2
    ]
    if not anchors:
        return cluster_speakers(vectors, max_speakers)
    anchors.sort(key=lambda i: -durations[i])
    anchor_labels = cluster_speakers([vectors[i] for i in anchors], max_speakers)
    groups = {}
    for index, (speaker, _) in zip(anchors, anchor_labels, strict=True):
        if speaker != "unknown":
            groups.setdefault(speaker, []).append(vectors[index])
    centers = {speaker: np.mean(samples, axis=0) for speaker, samples in groups.items()}
    centers = {key: value / np.linalg.norm(value) for key, value in centers.items()}
    result, names = [], {}
    for vector in vectors:
        if vector is None or not centers:
            result.append(("unknown", 0.0))
            continue
        scores = {key: float(np.dot(vector, center)) for key, center in centers.items()}
        best = max(scores, key=scores.get)
        similarity = max(0, min(1, scores[best]))
        if similarity < 0.5:
            result.append(("unknown", similarity))
            continue
        if best not in names:
            names[best] = f"speaker_{len(names) + 1}"
        result.append((names[best], similarity))
    return result
