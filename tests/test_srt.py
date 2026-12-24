from lookahead_subs.models import Segment
from lookahead_subs.srt import format_timestamp, render_srt, write_atomic


def test_format_timestamp():
    assert format_timestamp(0) == "00:00:00,000"
    assert format_timestamp(61.5) == "00:01:01,500"
    assert format_timestamp(3661.234) == "01:01:01,234"
    assert format_timestamp(-3) == "00:00:00,000"


def test_render_both_puts_translation_on_top():
    segs = [Segment(1.0, 2.5, "\u3053\u3093\u306b\u3061\u306f", "Hello")]
    out = render_srt(segs, "both")
    assert out == "1\n00:00:01,000 --> 00:00:02,500\nHello\n\u3053\u3093\u306b\u3061\u306f\n"


def test_render_modes():
    segs = [Segment(0, 1, "src", "tgt")]
    assert render_srt(segs, "source").splitlines()[2] == "src"
    assert render_srt(segs, "target").splitlines()[2] == "tgt"


def test_missing_translation_falls_back_to_source():
    segs = [Segment(0, 1, "src", None)]
    assert render_srt(segs, "target").splitlines()[2] == "src"
    assert render_srt(segs, "both").splitlines()[2] == "src"


def test_blocks_separated_by_blank_line_and_sorted():
    segs = [Segment(5, 6, "b"), Segment(1, 2, "a")]
    out = render_srt(segs, "source")
    assert out == "1\n00:00:01,000 --> 00:00:02,000\na\n\n2\n00:00:05,000 --> 00:00:06,000\nb\n"


def test_empty():
    assert render_srt([], "both") == ""


def test_write_atomic_creates_dirs_and_leaves_no_tmp(tmp_path):
    target = tmp_path / "sub" / "x.srt"
    write_atomic(target, "hello")
    assert target.read_text(encoding="utf-8") == "hello"
    assert not (tmp_path / "sub" / "x.srt.tmp").exists()
