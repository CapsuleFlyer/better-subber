from lookahead_subs.transcriber import keep_segment


def test_keeps_normal_speech():
    assert keep_segment(0.05, -0.3, 1.4)


def test_drops_repetition_loops():
    assert not keep_segment(0.05, -0.3, 3.1)


def test_drops_probable_non_speech():
    assert not keep_segment(0.9, -1.6, 1.2)


def test_quiet_but_confident_segment_is_kept():
    assert keep_segment(0.7, -0.4, 1.2)


def test_missing_stats_are_kept():
    assert keep_segment(None, None, None)
