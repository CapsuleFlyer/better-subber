from lookahead_subs.models import Segment
from lookahead_subs.scheduler import finalize_chunk


def seg(a, b, t="x"):
    return Segment(a, b, t)


def test_empty_chunk_covers_whole_range():
    kept, covered = finalize_chunk([], 0, 30, is_last=False)
    assert kept == [] and covered == 30


def test_truncated_tail_is_dropped_and_next_chunk_restarts_there():
    segs = [seg(0, 9), seg(10, 19), seg(20, 29.9)]
    kept, covered = finalize_chunk(segs, 0, 30, is_last=False)
    assert [s.start for s in kept] == [0, 10]
    assert covered == 20


def test_clean_tail_keeps_everything():
    segs = [seg(0, 9), seg(10, 19), seg(20, 25)]
    kept, covered = finalize_chunk(segs, 0, 30, is_last=False)
    assert len(kept) == 3 and covered == 30


def test_last_chunk_keeps_tail():
    segs = [seg(0, 9), seg(20, 29.9)]
    kept, covered = finalize_chunk(segs, 0, 30, is_last=True)
    assert len(kept) == 2 and covered == 30


def test_always_makes_progress_when_one_segment_spans_chunk():
    segs = [seg(0.5, 29.9)]  # starts within min_progress of the chunk start
    kept, covered = finalize_chunk(segs, 0, 30, is_last=False)
    assert len(kept) == 1 and covered == 30


def test_segments_returned_sorted():
    kept, _ = finalize_chunk([seg(10, 12), seg(1, 3)], 0, 30, is_last=False)
    assert [s.start for s in kept] == [1, 10]
