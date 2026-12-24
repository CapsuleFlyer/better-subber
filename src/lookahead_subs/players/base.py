from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class PlayerDisconnected(Exception):
    """The player went away (closed, crashed or lost its IPC connection)."""


class Player(ABC):
    """What the engine needs from a video player."""

    @abstractmethod
    def position(self) -> float | None:
        """Current playback position in seconds, or None if nothing is playing."""

    @abstractmethod
    def duration(self) -> float | None:
        """Length of the current video in seconds, if known."""

    @abstractmethod
    def video_path(self) -> str | None:
        """Absolute path of the file being played, or None."""

    @abstractmethod
    def show_subtitles(self, path: str | Path) -> None:
        """Load (first call) or refresh (later calls) an external subtitle file."""

    def audio_track_index(self) -> int | None:
        """Zero-based index of the selected audio track among audio streams, if known."""
        return None

    def forget_subtitles(self) -> None:  # noqa: B027 - optional hook, no-op by default
        """Called when the video changes; the player has dropped our subtitle track."""

    def is_paused(self) -> bool:
        return False
