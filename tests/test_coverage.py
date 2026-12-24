from lookahead_subs.coverage import Coverage


def test_add_merges_touching_and_overlapping():
    c = Coverage()
    c.add(0, 10)
    c.add(10, 20)
    c.add(30, 40)
    c.add(18, 32)
    assert c.intervals == [(0, 40)]


def test_add_keeps_disjoint_sorted():
    c = Coverage()
    c.add(50, 60)
    c.add(0, 10)
    c.add(20, 30)
    assert c.intervals == [(0, 10), (20, 30), (50, 60)]


def test_empty_interval_ignored():
    c = Coverage()
    c.add(5, 5)
    assert c.intervals == []


def test_next_gap_empty_returns_position():
    assert Coverage().next_gap(12.0, 102.0) == 12.0


def test_next_gap_skips_covered_prefix():
    c = Coverage([(0, 60)])
    assert c.next_gap(10.0, 100.0) == 60.0


def test_next_gap_none_when_window_full():
    c = Coverage([(0, 120)])
    assert c.next_gap(10.0, 100.0) is None


def test_next_gap_after_seek_backwards_finds_hole_before_covered_area():
    c = Coverage([(600, 700)])
    assert c.next_gap(10.0, 100.0) == 10.0


def test_next_gap_finds_hole_in_the_middle():
    c = Coverage([(0, 20), (40, 100)])
    assert c.next_gap(5.0, 95.0) == 20.0


def test_next_gap_stops_at_end_of_video():
    c = Coverage([(0, 50)])
    assert c.next_gap(10.0, 100.0, duration=50.0) is None


def test_covers():
    c = Coverage([(0, 10)])
    assert c.covers(0) and c.covers(9.99)
    assert not c.covers(10.5)
