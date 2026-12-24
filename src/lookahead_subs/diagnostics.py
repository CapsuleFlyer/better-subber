from __future__ import annotations

import importlib.metadata
import shutil
import sys
from dataclasses import dataclass

from .config import AppConfig
from .translator import OllamaTranslator


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    required: bool = True


def run_checks(cfg: AppConfig) -> list[Check]:
    checks: list[Check] = []

    v = sys.version_info
    checks.append(Check("python", v >= (3, 11), f"{v.major}.{v.minor}.{v.micro} (need 3.11+)"))

    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        checks.append(Check(tool, bool(found), found or "not on PATH (winget install ffmpeg)"))

    try:
        ver = importlib.metadata.version("faster-whisper")
        checks.append(Check("faster-whisper", True, ver))
    except importlib.metadata.PackageNotFoundError:
        checks.append(Check("faster-whisper", False, "not installed (pip install faster-whisper)"))

    try:
        import ctranslate2

        n = ctranslate2.get_cuda_device_count()
        detail = f"{n} CUDA device(s)" if n else "no CUDA device found, will run on CPU (slow)"
        checks.append(Check("gpu", n > 0, detail, required=False))
    except Exception as e:  # noqa: BLE001
        checks.append(Check("gpu", False, f"ctranslate2 unavailable: {e}", required=False))

    if cfg.translator.enabled:
        translator = OllamaTranslator(cfg.translator, cfg.whisper.language)
        try:
            models = translator.list_models()
            wanted = cfg.translator.model
            present = any(m == wanted or m.split(":")[0] == wanted for m in models)
            detail = f"reachable at {cfg.translator.url}"
            if not present:
                detail += f", but model not pulled (ollama pull {wanted})"
            checks.append(Check("ollama", present, detail, required=False))
        except Exception as e:  # noqa: BLE001
            detail = f"not reachable at {cfg.translator.url}: {e}"
            checks.append(Check("ollama", False, detail, required=False))
    else:
        checks.append(Check("ollama", True, "translation disabled", required=False))

    return checks


def format_checks(checks: list[Check]) -> str:
    lines = []
    for c in checks:
        mark = "ok" if c.ok else ("!!" if c.required else "--")
        lines.append(f"[{mark}] {c.name:<15} {c.detail}")
    return "\n".join(lines)


def all_required_ok(checks: list[Check]) -> bool:
    return all(c.ok for c in checks if c.required)
