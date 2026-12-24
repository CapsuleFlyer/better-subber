from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path

from .audio import AudioError, extract_audio
from .config import AppConfig, data_dir
from .players.base import Player, PlayerDisconnected
from .scheduler import finalize_chunk
from .srt import render_srt, write_atomic
from .store import SegmentStore, make_cache_key
from .transcriber import Transcriber
from .translator import Translator

log = logging.getLogger(__name__)


class Engine:
    """Keeps subtitles ready a fixed distance ahead of the playhead.

    Each `step()` asks the player where it is, finds the first untranscribed moment
    inside the lookahead window, and transcribes one chunk there. When the window is
    already covered it does nothing, which is what keeps GPU use bursty and low.
    """

    def __init__(
        self,
        cfg: AppConfig,
        transcriber: Transcriber,
        translator: Translator | None = None,
        player: Player | None = None,
        *,
        cache_dir: str | Path | None = None,
        audio_fn: Callable[..., object] = extract_audio,
    ) -> None:
        self.cfg = cfg
        self.transcriber = transcriber
        self.translator = translator
        self.player = player
        self.cache_dir = Path(cache_dir) if cache_dir else data_dir() / "cache"
        self.subs_dir = Path(cfg.output.directory) if cfg.output.directory else data_dir() / "subs"
        self._audio = audio_fn
        self.video: str | None = None
        self.track = 0
        self.store = SegmentStore()
        self.srt_path: Path | None = None
        self._cache_path: Path | None = None
        self._last_covered_to: float | None = None
        self._warned_stream = False

    # -- video / track bookkeeping -------------------------------------------------

    def open_video(self, video: str | Path, track: int = 0, srt_path: Path | None = None) -> None:
        video = str(video)
        cfg = self.cfg
        parts = [
            cfg.whisper.model,
            cfg.whisper.language,
            str(track),
            cfg.translator.model if self.translator else "-",
            cfg.translator.target_language,
        ]
        key = make_cache_key(video, parts)
        self.video, self.track = video, track
        self._cache_path = self.cache_dir / f"{key}.json"
        self.store = SegmentStore.load(self._cache_path)
        self.srt_path = srt_path or self.subs_dir / f"{Path(video).stem}.{cfg.whisper.language}.srt"
        self._last_covered_to = None

    def _resolve_track(self) -> int:
        configured = self.cfg.whisper.audio_track
        if configured != "auto":
            return int(configured)
        if self.player is not None:
            idx = self.player.audio_track_index()
            if idx is not None:
                return idx
        return 0

    def _sync_video(self) -> bool:
        assert self.player is not None
        path = self.player.video_path()
        if not path:
            return False
        if "://" in path:
            if not self._warned_stream:
                log.warning("streams are not supported yet (need a local file): %s", path)
                self._warned_stream = True
            return False
        track = self._resolve_track()
        if path != self.video or track != self.track:
            log.info("video: %s (audio track %d)", path, track)
            self.open_video(path, track)
            self.player.forget_subtitles()
            if self.store.segments:
                self.publish()
        return True

    # -- work ---------------------------------------------------------------------

    def process_chunk(self, start: float, duration: float | None = None) -> float:
        """Transcribe (and translate) one chunk starting at `start`. Returns covered_to."""
        assert self.video is not None
        end = start + self.cfg.lookahead.chunk_seconds
        if duration is not None:
            end = min(end, duration)
        is_last = duration is not None and end >= duration - 0.05

        audio = self._audio(self.video, start, end - start, self.track)
        prompt = self.store.context_before(start)
        segments = self.transcriber.transcribe(audio, start, prompt)
        kept, covered_to = finalize_chunk(segments, start, end, is_last)

        if self.translator is not None:
            discontinuity = self._last_covered_to is None or abs(start - self._last_covered_to) > 1
            if discontinuity:
                self.translator.reset_context()  # after a seek the old lines are misleading
            for seg in kept:
                seg.translation = self.translator.translate(seg.text)

        self.store.add_chunk(kept, start, covered_to)
        self._last_covered_to = covered_to
        if self._cache_path is not None:
            self.store.save(self._cache_path)
        self.publish()
        log.info("transcribed %.0fs-%.0fs: %d lines", start, covered_to, len(kept))
        return covered_to

    def publish(self) -> None:
        """Write the SRT and, if a player is attached, tell it to (re)load it."""
        if self.srt_path is None:
            return
        write_atomic(self.srt_path, render_srt(self.store.segments, self.cfg.output.mode))
        if self.player is not None:
            self.player.show_subtitles(self.srt_path)

    def step(self) -> bool:
        """One scheduling decision. True if a chunk was processed, False if idle."""
        if self.player is None:
            raise RuntimeError("step() needs a player")
        if not self._sync_video():
            return False
        position = self.player.position()
        if position is None:
            return False
        duration = self.player.duration()
        horizon = position + self.cfg.lookahead.seconds
        gap = self.store.coverage.next_gap(position, horizon, duration)
        if gap is None:
            return False
        self.process_chunk(gap, duration)
        return True

    def run(self) -> None:
        """Loop until the player goes away. Ctrl+C is handled by the caller."""
        failures = 0
        while True:
            try:
                worked = self.step()
                failures = 0
            except PlayerDisconnected:
                log.info("player closed, stopping")
                return
            except AudioError as e:
                failures += 1
                log.error("audio extraction failed (%d/3): %s", failures, e)
                if failures >= 3:
                    raise
                time.sleep(2)
                continue
            if not worked:
                time.sleep(self.cfg.lookahead.poll_seconds)
