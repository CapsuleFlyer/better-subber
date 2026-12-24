from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Protocol

from .config import WhisperConfig
from .models import Segment

log = logging.getLogger(__name__)


class Transcriber(Protocol):
    def transcribe(
        self, audio: object, offset: float, prompt: str | None = None
    ) -> list[Segment]: ...


def keep_segment(
    no_speech_prob: float | None,
    avg_logprob: float | None,
    compression_ratio: float | None,
) -> bool:
    """Heuristic filter for the usual Whisper hallucinations over music and silence."""
    if compression_ratio is not None and compression_ratio > 2.4:
        return False  # looping / repeated text
    if (
        no_speech_prob is not None
        and avg_logprob is not None
        and no_speech_prob > 0.6
        and avg_logprob < -1.0
    ):
        return False  # probably not speech
    return True


def add_nvidia_dll_dirs() -> None:
    """Make pip-installed CUDA libraries (nvidia-cublas-cu12, ...) visible on Windows."""
    if os.name != "nt":
        return
    try:
        import nvidia  # type: ignore[import-not-found]
    except ImportError:
        return
    for base in getattr(nvidia, "__path__", []):
        for sub in Path(base).glob("*/bin"):
            os.add_dll_directory(str(sub))
            os.environ["PATH"] = str(sub) + os.pathsep + os.environ.get("PATH", "")


def resolve_device(device: str) -> str:
    if device != "auto":
        return device
    try:
        import ctranslate2

        return "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
    except Exception:  # noqa: BLE001 - any failure just means "no GPU"
        return "cpu"


class FasterWhisperTranscriber:
    """faster-whisper wrapper. The model is loaded on first use."""

    def __init__(self, cfg: WhisperConfig) -> None:
        self.cfg = cfg
        self._model = None

    def _load(self):
        if self._model is None:
            add_nvidia_dll_dirs()
            from faster_whisper import WhisperModel

            device = resolve_device(self.cfg.device)
            compute = self.cfg.compute_type
            if device == "cpu" and "float16" in compute:
                compute = "int8"
            log.info("loading Whisper %s on %s (%s)", self.cfg.model, device, compute)
            self._model = WhisperModel(self.cfg.model, device=device, compute_type=compute)
        return self._model

    def transcribe(self, audio, offset: float, prompt: str | None = None) -> list[Segment]:
        model = self._load()
        segments, _info = model.transcribe(
            audio,
            language=self.cfg.language,
            beam_size=self.cfg.beam_size,
            vad_filter=self.cfg.vad_filter,
            condition_on_previous_text=False,
            initial_prompt=prompt,
        )
        out: list[Segment] = []
        for s in segments:  # lazy generator: this is where the GPU work happens
            if not keep_segment(s.no_speech_prob, s.avg_logprob, s.compression_ratio):
                continue
            text = s.text.strip()
            if text:
                out.append(Segment(offset + s.start, offset + s.end, text))
        return out
