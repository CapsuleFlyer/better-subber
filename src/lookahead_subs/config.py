from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path


class ConfigError(ValueError):
    pass


def data_dir() -> Path:
    """Where caches and generated subtitles live."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "lookahead-subs"
    return Path.home() / ".cache" / "lookahead-subs"


def default_config_path() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "lookahead-subs" / "config.toml"
    return Path.home() / ".config" / "lookahead-subs" / "config.toml"


def _default_ipc() -> str:
    return r"\\.\pipe\mpvsocket" if os.name == "nt" else "/tmp/mpvsocket"


@dataclass
class WhisperConfig:
    model: str = "large-v3-turbo"
    device: str = "auto"  # "auto", "cuda" or "cpu"
    compute_type: str = "int8_float16"  # downgraded to int8 automatically on CPU
    language: str = "ja"
    beam_size: int = 5
    vad_filter: bool = True
    audio_track: int | str = "auto"  # "auto" follows the player's selected audio track


@dataclass
class TranslatorConfig:
    enabled: bool = True
    backend: str = "ollama"
    url: str = "http://localhost:11434"
    model: str = "qwen2.5:7b"
    target_language: str = "English"
    context_lines: int = 4
    timeout_s: float = 60.0
    keep_alive: str = "10m"
    glossary: dict[str, str] = field(default_factory=dict)


@dataclass
class LookaheadConfig:
    seconds: float = 90.0  # how far ahead of the playhead to keep subtitles ready
    chunk_seconds: float = 30.0  # audio transcribed per Whisper call
    poll_seconds: float = 1.0  # how often to check the player when idle


@dataclass
class OutputConfig:
    mode: str = "both"  # "source", "target" or "both"
    directory: str = ""  # empty = <data dir>/subs


@dataclass
class PlayerConfig:
    kind: str = "mpv"
    ipc: str = field(default_factory=_default_ipc)


@dataclass
class PowerConfig:
    low_priority: bool = True  # run below normal priority so games and apps win


@dataclass
class AppConfig:
    whisper: WhisperConfig = field(default_factory=WhisperConfig)
    translator: TranslatorConfig = field(default_factory=TranslatorConfig)
    lookahead: LookaheadConfig = field(default_factory=LookaheadConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    player: PlayerConfig = field(default_factory=PlayerConfig)
    power: PowerConfig = field(default_factory=PowerConfig)

    def validate(self) -> None:
        if self.output.mode not in ("source", "target", "both"):
            raise ConfigError('output.mode must be "source", "target" or "both"')
        if self.lookahead.chunk_seconds <= 0:
            raise ConfigError("lookahead.chunk_seconds must be positive")
        if self.lookahead.seconds < self.lookahead.chunk_seconds:
            raise ConfigError("lookahead.seconds must be >= lookahead.chunk_seconds")
        if self.translator.backend != "ollama":
            raise ConfigError('translator.backend must be "ollama" (only backend so far)')
        if self.player.kind != "mpv":
            raise ConfigError('player.kind must be "mpv" (only player so far)')
        if self.whisper.audio_track != "auto":
            try:
                int(self.whisper.audio_track)
            except (TypeError, ValueError):
                raise ConfigError('whisper.audio_track must be "auto" or a number') from None


def _apply(obj: object, data: dict, path: str) -> None:
    known = {f.name for f in fields(obj)}  # type: ignore[arg-type]
    for key, val in data.items():
        if key not in known:
            raise ConfigError(f"unknown option: {path}{key}")
        current = getattr(obj, key)
        if is_dataclass(current):
            if not isinstance(val, dict):
                raise ConfigError(f"[{path}{key}] must be a table")
            _apply(current, val, f"{path}{key}.")
        elif isinstance(current, dict):
            setattr(obj, key, dict(val))
        else:
            setattr(obj, key, val)


def load_config(path: str | Path | None = None) -> AppConfig:
    """Defaults, overridden by the TOML file at `path` (or the default location if it exists)."""
    cfg = AppConfig()
    if path is None:
        candidate = default_config_path()
        path = candidate if candidate.exists() else None
    if path is not None:
        try:
            data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        except OSError as e:
            raise ConfigError(f"cannot read config {path}: {e}") from e
        except tomllib.TOMLDecodeError as e:
            raise ConfigError(f"invalid TOML in {path}: {e}") from e
        _apply(cfg, data, "")
    cfg.validate()
    return cfg


EXAMPLE_TOML = r"""# lookahead-subs configuration.
# Copy to the default location (run `lookahead-subs init-config`) or pass with -c.
# Every option is optional; the values below are the defaults.
# Tip: use single-quoted strings for Windows paths so backslashes stay literal.

[whisper]
model = "large-v3-turbo"
device = "auto"               # "auto", "cuda" or "cpu"
compute_type = "int8_float16" # lighter on VRAM and power; auto-downgraded to int8 on CPU
language = "ja"
beam_size = 5
vad_filter = true             # skip silence and music instead of transcribing them
audio_track = "auto"          # "auto" follows the player's audio track, or give 0, 1, ...

[translator]
enabled = true
backend = "ollama"
url = "http://localhost:11434"
model = "qwen2.5:7b"         # on an 8 GB GPU try "gemma3:4b" if VRAM gets tight
target_language = "English"
context_lines = 4             # previous lines sent along for context
timeout_s = 60.0
keep_alive = "10m"            # how long Ollama keeps the model in VRAM when idle

# Keep names consistent across the whole video:
[translator.glossary]
# "\u30b5\u30af\u30e9" = "Sakura"

[lookahead]
seconds = 90.0                # keep subtitles ready this far ahead of the playhead
chunk_seconds = 30.0          # audio per Whisper call
poll_seconds = 1.0

[output]
mode = "both"                 # "source", "target" or "both" (translation above original)
directory = ""                # empty = <data dir>/subs

[player]
kind = "mpv"
ipc = '\\.\pipe\mpvsocket'    # on Linux/macOS use '/tmp/mpvsocket'

[power]
low_priority = true
"""
