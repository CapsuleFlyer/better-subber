from __future__ import annotations

from .models import Segment


def finalize_chunk(
    segments: list[Segment],
    chunk_start: float,
    chunk_end: float,
    is_last: bool,
    tail_margin: float = 0.35,
    min_progress: float = 5.0,
) -> tuple[list[Segment], float]:
    """Decide which segments of a chunk to keep and how far the chunk "covers".

    Fixed-length chunks cut speech mid-sentence. If the final segment runs right up
    to the chunk edge it is probably truncated, so it is dropped and the next chunk
    starts where it began. Always makes progress: the covered range grows by at
    least `min_progress` seconds unless this is the last chunk.

    Returns (kept_segments, covered_to).
    """
    segs = sorted(segments, key=lambda s: s.start)
    if is_last or not segs:
        return segs, chunk_end
    tail = segs[-1]
    if tail.end >= chunk_end - tail_margin and tail.start >= chunk_start + min_progress:
        return segs[:-1], tail.start
    return segs, chunk_end
