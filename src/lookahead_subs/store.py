from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .coverage import EPS, Coverage
from .models import Segment

CACHE_VERSION = 1


def make_cache_key(video: str, parts: list[str]) -> str:
    """Stable key for a video plus the settings that change its subtitles."""
    try:
        st = os.stat(video)
        size, mtime = st.st_size, int(st.st_mtime)
    except OSError:
        size, mtime = 0, 0
    raw = "|".join([os.path.abspath(video), str(size), str(mtime), *parts])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class SegmentStore:
    """Transcribed segments plus the time ranges they cover. Persisted as JSON."""

    def __init__(self) -> None:
        self.segments: list[Segment] = []
        self.coverage = Coverage()

    def add_chunk(self, segments: list[Segment], start: float, covered_to: float) -> None:
        """Replace anything previously stored in [start, covered_to) with `segments`."""
        self.segments = [s for s in self.segments if not (start - EPS <= s.start < covered_to)]
        self.segments.extend(segments)
        self.segments.sort(key=lambda s: s.start)
        self.coverage.add(start, covered_to)

    def context_before(self, t: float, max_chars: int = 200) -> str | None:
        """Text of the closest segment that ended before `t` (used as a Whisper prompt)."""
        prev = [s for s in self.segments if s.end <= t + EPS]
        if not prev:
            return None
        return prev[-1].text[-max_chars:]

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "version": CACHE_VERSION,
            "coverage": self.coverage.to_list(),
            "segments": [s.to_dict() for s in self.segments],
        }
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: str | Path) -> SegmentStore:
        store = cls()
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return store
        if data.get("version") != CACHE_VERSION:
            return store
        store.segments = [Segment.from_dict(d) for d in data.get("segments", [])]
        store.coverage = Coverage([(a, b) for a, b in data.get("coverage", [])])
        return store
