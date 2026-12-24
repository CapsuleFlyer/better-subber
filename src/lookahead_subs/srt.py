from __future__ import annotations

import os
from pathlib import Path

from .models import Segment


def format_timestamp(t: float) -> str:
    ms = int(round(max(t, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def _lines(seg: Segment, mode: str) -> list[str]:
    source = seg.text.strip()
    target = (seg.translation or "").strip()
    if mode == "source" or not target:
        return [source]
    if mode == "target":
        return [target]
    return [target, source]  # "both": translation on top, original below


def render_srt(segments: list[Segment], mode: str = "both") -> str:
    """Render segments as SRT. mode is "source", "target" or "both"."""
    blocks = []
    for i, seg in enumerate(sorted(segments, key=lambda s: s.start), 1):
        body = "\n".join(_lines(seg, mode))
        blocks.append(
            f"{i}\n{format_timestamp(seg.start)} --> {format_timestamp(seg.end)}\n{body}\n"
        )
    return "\n".join(blocks)


def write_atomic(path: str | Path, text: str) -> None:
    """Write via a temp file + replace so a player never reads a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.replace(tmp, path)
    except PermissionError:
        # Windows can refuse to replace a file another process has open.
        path.write_text(text, encoding="utf-8")
        tmp.unlink(missing_ok=True)
