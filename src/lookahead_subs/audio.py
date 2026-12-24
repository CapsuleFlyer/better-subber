from __future__ import annotations

import subprocess

import numpy as np

SAMPLE_RATE = 16_000  # what Whisper expects


class AudioError(RuntimeError):
    pass


def build_ffmpeg_cmd(
    video: str, start: float, duration: float, track: int, ffmpeg: str = "ffmpeg"
) -> list[str]:
    """ffmpeg command that writes `duration` seconds of mono 16 kHz s16le PCM to stdout."""
    return [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(video),
        "-map",
        f"0:a:{track}",
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-f",
        "s16le",
        "-",
    ]


def extract_audio(video: str, start: float, duration: float, track: int = 0) -> np.ndarray:
    """Decode one chunk of audio as float32 samples in [-1, 1]. No temp files."""
    cmd = build_ffmpeg_cmd(video, start, duration, track)
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False)
    except FileNotFoundError as e:
        raise AudioError("ffmpeg not found on PATH (try: winget install ffmpeg)") from e
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip() or f"exit code {proc.returncode}"
        raise AudioError(f"ffmpeg failed: {msg}")
    pcm = np.frombuffer(proc.stdout, dtype=np.int16)
    return pcm.astype(np.float32) / 32768.0


def probe_duration(video: str, ffprobe: str = "ffprobe") -> float:
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False)
    except FileNotFoundError as e:
        raise AudioError("ffprobe not found on PATH (it ships with ffmpeg)") from e
    try:
        return float(proc.stdout.decode().strip())
    except ValueError:
        raise AudioError(f"could not read duration of {video}") from None
