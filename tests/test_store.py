from lookahead_subs.models import Segment
from lookahead_subs.store import SegmentStore, make_cache_key


def test_add_chunk_replaces_overlapping_segments():
    s = SegmentStore()
    s.add_chunk([Segment(0, 5, "old"), Segment(12, 15, "keep")], 0, 20)
    s.add_chunk([Segment(1, 4, "new")], 0, 10)
    assert [x.text for x in s.segments] == ["new", "keep"]
    assert s.coverage.intervals == [(0, 20)]


def test_save_load_roundtrip(tmp_path):
    s = SegmentStore()
    s.add_chunk([Segment(1, 2, "a", "A")], 0, 30)
    path = tmp_path / "c" / "x.json"
    s.save(path)
    loaded = SegmentStore.load(path)
    assert loaded.segments == s.segments
    assert loaded.coverage.intervals == [(0, 30)]


def test_load_missing_or_corrupt_gives_empty_store(tmp_path):
    assert SegmentStore.load(tmp_path / "nope.json").segments == []
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert SegmentStore.load(bad).segments == []


def test_context_before():
    s = SegmentStore()
    s.add_chunk([Segment(0, 3, "first"), Segment(4, 7, "second")], 0, 10)
    assert s.context_before(5) == "first"
    assert s.context_before(8) == "second"
    assert s.context_before(1) is None


def test_cache_key_depends_on_settings():
    a = make_cache_key("/videos/a.mkv", ["large-v3-turbo", "ja"])
    b = make_cache_key("/videos/a.mkv", ["medium", "ja"])
    assert a != b
    assert a == make_cache_key("/videos/a.mkv", ["large-v3-turbo", "ja"])
