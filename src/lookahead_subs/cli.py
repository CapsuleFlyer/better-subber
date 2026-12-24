from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .audio import AudioError, probe_duration
from .config import EXAMPLE_TOML, ConfigError, default_config_path, load_config
from .diagnostics import all_required_ok, format_checks, run_checks
from .engine import Engine
from .players.base import PlayerDisconnected
from .players.mpv import MpvPlayer
from .power import lower_process_priority
from .srt import render_srt, write_atomic
from .transcriber import FasterWhisperTranscriber
from .translator import OllamaTranslator

log = logging.getLogger("lookahead_subs")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lookahead-subs",
        description="Local subtitles that stay a little ahead of your video player.",
    )
    p.add_argument("-c", "--config", help="path to a config.toml")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="attach to a running mpv and keep subtitles ahead of it")
    run.add_argument("--ipc", help="mpv IPC path (overrides player.ipc)")
    run.add_argument("--no-translate", action="store_true", help="transcribe only")

    once = sub.add_parser("once", help="transcribe a whole file to an .srt (no player needed)")
    once.add_argument("video")
    once.add_argument("-o", "--output", help="output .srt (default: next to the video)")
    once.add_argument("--audio-track", type=int, default=0, help="audio stream index (default 0)")
    once.add_argument("--no-translate", action="store_true", help="transcribe only")

    sub.add_parser("check", help="check ffmpeg, GPU, faster-whisper and Ollama")
    sub.add_parser("init-config", help="write an example config to the default location")
    return p


def _make_translator(cfg) -> OllamaTranslator | None:
    if not cfg.translator.enabled:
        return None
    return OllamaTranslator(cfg.translator, cfg.whisper.language)


def cmd_run(args, cfg) -> int:
    if args.ipc:
        cfg.player.ipc = args.ipc
    if args.no_translate:
        cfg.translator.enabled = False
    if cfg.power.low_priority:
        lower_process_priority()

    player = MpvPlayer(cfg.player.ipc)
    print(f"Waiting for mpv on {cfg.player.ipc}")
    print(f"Start it with:  mpv --input-ipc-server={cfg.player.ipc} <video>")
    try:
        player.connect(timeout=600)
    except PlayerDisconnected as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print("Connected. Press Ctrl+C to stop.")

    engine = Engine(cfg, FasterWhisperTranscriber(cfg.whisper), _make_translator(cfg), player)
    try:
        engine.run()
    except KeyboardInterrupt:
        print("\nStopped.")
    except AudioError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_once(args, cfg) -> int:
    if args.no_translate:
        cfg.translator.enabled = False
    if cfg.power.low_priority:
        lower_process_priority()

    video = Path(args.video)
    if not video.is_file():
        print(f"error: no such file: {video}", file=sys.stderr)
        return 1
    out = Path(args.output) if args.output else video.with_suffix(f".{cfg.whisper.language}.srt")

    engine = Engine(cfg, FasterWhisperTranscriber(cfg.whisper), _make_translator(cfg))
    engine.open_video(video, args.audio_track, srt_path=out)
    try:
        duration = probe_duration(str(video))
        pos = 0.0
        while pos < duration - 0.05:
            pos = engine.process_chunk(pos, duration)
            print(f"\r{min(pos / duration, 1.0):6.1%} of {duration:.0f}s", end="", flush=True)
    except AudioError as e:
        print(f"\nerror: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted; partial subtitles were kept.")
    write_atomic(out, render_srt(engine.store.segments, cfg.output.mode))
    print(f"\nWrote {out}")
    return 0


def cmd_check(cfg) -> int:
    checks = run_checks(cfg)
    print(format_checks(checks))
    return 0 if all_required_ok(checks) else 1


def cmd_init_config() -> int:
    path = default_config_path()
    if path.exists():
        print(f"{path} already exists; not overwriting.")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(EXAMPLE_TOML, encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.command == "init-config":
        return cmd_init_config()
    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    if args.command == "run":
        return cmd_run(args, cfg)
    if args.command == "once":
        return cmd_once(args, cfg)
    return cmd_check(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
