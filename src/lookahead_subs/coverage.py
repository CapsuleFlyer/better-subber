from __future__ import annotations

EPS = 0.01


class Coverage:
    """Sorted, merged set of time ranges that have already been transcribed."""

    def __init__(self, intervals: list[tuple[float, float]] | None = None) -> None:
        self._iv: list[tuple[float, float]] = []
        for start, end in intervals or []:
            self.add(start, end)

    @property
    def intervals(self) -> list[tuple[float, float]]:
        return list(self._iv)

    def add(self, start: float, end: float) -> None:
        if end - start <= 0:
            return
        merged: list[tuple[float, float]] = []
        new_start, new_end = start, end
        placed = False
        for s, e in self._iv:
            if e < new_start - EPS:
                merged.append((s, e))
            elif s > new_end + EPS:
                if not placed:
                    merged.append((new_start, new_end))
                    placed = True
                merged.append((s, e))
            else:
                new_start = min(new_start, s)
                new_end = max(new_end, e)
        if not placed:
            merged.append((new_start, new_end))
        self._iv = merged

    def covers(self, t: float) -> bool:
        return any(s - EPS <= t < e for s, e in self._iv)

    def next_gap(
        self, position: float, horizon: float, duration: float | None = None
    ) -> float | None:
        """First uncovered time at or after `position`, or None if the buffer is full.

        None means everything from `position` up to `horizon` (or the end of the
        video) is already covered, so there is nothing to do right now.
        """
        t = max(position, 0.0)
        for s, e in self._iv:
            if e <= t:
                continue
            if s <= t + EPS:
                t = e
            else:
                break
        if t >= horizon - EPS:
            return None
        if duration is not None and t >= duration - EPS:
            return None
        return t

    def to_list(self) -> list[list[float]]:
        return [[s, e] for s, e in self._iv]
