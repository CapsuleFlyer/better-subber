from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class Segment:
    """One subtitle line, in absolute video time (seconds)."""

    start: float
    end: float
    text: str
    translation: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Segment:
        return cls(float(d["start"]), float(d["end"]), d["text"], d.get("translation"))
