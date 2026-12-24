from pathlib import Path

from lookahead_subs.config import AppConfig
from lookahead_subs.engine import Engine
from lookahead_subs.models import Segment
from lookahead_subs.players.base import Player


class FakePlayer(Player):
    def __init__(self):
        self.pos = 0.0
        self.dur = 3600.0
        self.path = "/videos/fake.mkv"
        self.shown: list[str] = []
        self.forgot = 0

    def position(self):
        return self.pos

    def duration(self):
        return self.dur

    def video_path(self):
        return self.path

    def show_subtitles(self, path):
        self.shown.append(str(path))

    def forget_subtitles(self):
        self.forgot += 1


class FakeTranscriber:
    """Three 10 s lines per chunk; the last one runs to the chunk edge (truncated)."""

    def __init__(self):
        self.calls: list[float] = []
        self.prompts: list[str | None] = []

    def transcribe(self, audio, offset, prompt=None):
        self.calls.append(offset)
        self.prompts.append(prompt)
        return [
            Segment(offset + 0, offset + 9, f"a{offset:g}"),
            Segment(offset + 10, offset + 19, f"b{offset:g}"),
            Segment(offset + 20, offset + 29.9, f"c{offset:g}"),
        ]


class FakeTranslator:
    def __init__(self):
        self.resets = 0

    def translate(self, line):
        return f"EN:{line}"

    def reset_context(self):
        self.resets += 1


def make_engine(tmp_path, translator=None):
    cfg = AppConfig()
    cfg.output.directory = str(tmp_path / "subs")
    player = FakePlayer()
    transcriber = FakeTranscriber()
    engine = Engine(
        cfg,
        transcriber,
        translator,
        player,
        cache_dir=tmp_path / "cache",
        audio_fn=lambda *a, **k: b"",
    )
    return engine, player, transcriber


def drain(engine):
    n = 0
    while engine.step():
        n += 1
        assert n < 100, "engine never went idle"
    return n


def test_fills_lookahead_window_then_goes_idle(tmp_path):
    engine, player, tr = make_engine(tmp_path)
    drain(engine)
    # Truncated tail lines are dropped, so each chunk advances 20 s instead of 30 s.
    assert tr.calls == [0, 20, 40, 60, 80]
    assert engine.store.coverage.next_gap(0, 90) is None
    assert not engine.step()


def test_each_chunk_refreshes_the_player(tmp_path):
    engine, player, _ = make_engine(tmp_path)
    drain(engine)
    assert len(player.shown) == 5
    assert Path(player.shown[0]).name == "fake.ja.srt"
    assert Path(player.shown[0]).exists()


def test_no_duplicate_or_overlapping_lines(tmp_path):
    engine, _, _ = make_engine(tmp_path)
    drain(engine)
    starts = [s.start for s in engine.store.segments]
    assert starts == sorted(set(starts))


def test_seek_forward_jumps_to_new_position(tmp_path):
    engine, player, tr = make_engine(tmp_path)
    drain(engine)
    player.pos = 600.0
    assert engine.step()
    assert tr.calls[-1] == 600


def test_seek_back_into_covered_area_does_no_work(tmp_path):
    engine, player, tr = make_engine(tmp_path)
    drain(engine)
    calls = len(tr.calls)
    player.pos = 10.0
    assert not engine.step()
    assert len(tr.calls) == calls


def test_playing_forward_extends_the_window(tmp_path):
    engine, player, tr = make_engine(tmp_path)
    drain(engine)
    player.pos = 60.0
    drain(engine)
    assert tr.calls[-1] >= 100
    assert engine.store.coverage.next_gap(60, 150) is None


def test_whisper_gets_previous_line_as_prompt(tmp_path):
    engine, _, tr = make_engine(tmp_path)
    drain(engine)
    assert tr.prompts[0] is None
    assert tr.prompts[1] == "b0"


def test_translations_are_attached_and_rendered(tmp_path):
    engine, player, _ = make_engine(tmp_path, FakeTranslator())
    engine.step()
    assert engine.store.segments[0].translation == "EN:a0"
    assert "EN:a0\na0" in Path(player.shown[-1]).read_text(encoding="utf-8")


def test_translator_context_reset_only_on_discontinuity(tmp_path):
    tl = FakeTranslator()
    engine, player, _ = make_engine(tmp_path, tl)
    drain(engine)
    assert tl.resets == 1  # the very first chunk only
    player.pos = 600.0
    engine.step()
    assert tl.resets == 2  # a seek


def test_cache_survives_restart(tmp_path):
    engine, _, _ = make_engine(tmp_path)
    drain(engine)
    engine2, player2, tr2 = make_engine(tmp_path)
    drain(engine2)
    assert tr2.calls == []  # everything came from the cache
    assert len(engine2.store.segments) == len(engine.store.segments)
    assert player2.shown  # cached subtitles were published immediately


def test_changing_video_resets_and_forgets_subtitles(tmp_path):
    engine, player, _ = make_engine(tmp_path)
    drain(engine)
    player.path = "/videos/other.mkv"
    assert engine.step()
    assert player.forgot == 2  # once per opened video
    assert engine.video == "/videos/other.mkv"
    assert engine.store.segments[0].text == "a0"


def test_stream_urls_are_ignored(tmp_path):
    engine, player, tr = make_engine(tmp_path)
    player.path = "https://example.com/video.mp4"
    assert not engine.step()
    assert tr.calls == []
