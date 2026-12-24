# Architecture

## Data flow

```
Player ──position/duration/path/aid──▶ Engine.step()
                                          │
                       Coverage.next_gap(position, position + lookahead)
                                          │ gap start (or None → idle)
                                          ▼
                              audio.extract_audio(ffmpeg)
                                          ▼
                              Transcriber (faster-whisper)
                                          ▼
                              scheduler.finalize_chunk
                                          ▼
                              Translator (Ollama), per line
                                          ▼
                       SegmentStore.add_chunk → JSON cache
                                          ▼
                       render_srt → write_atomic → Player.show_subtitles
```

## Modules

| Module | Role | Needs hardware? |
| --- | --- | --- |
| `engine.py` | The loop: poll the player, pick work, run the pipeline, publish. | no (dependencies are injected) |
| `coverage.py` | Merged time ranges already done; finds the first gap in the window. | no |
| `scheduler.py` | Decides what a chunk "covers" and drops truncated tail lines. | no |
| `store.py` | Segments + coverage, JSON persistence, cache keys. | no |
| `srt.py` | SRT rendering and atomic writes. | no |
| `audio.py` | ffmpeg decoding of one chunk to float32 PCM, ffprobe duration. | ffmpeg |
| `transcriber.py` | faster-whisper wrapper, hallucination filter. | GPU |
| `translator.py` | Ollama client with rolling context and glossary. | GPU |
| `players/` | `Player` interface and the mpv JSON IPC driver. | mpv |
| `config.py` | Typed TOML config with validation. | no |
| `diagnostics.py` | `lookahead-subs check`. | no |

The engine only depends on the `Player`, `Transcriber` and `Translator` interfaces, which is why `tests/test_engine.py` can run the whole scheduling logic with fakes.

## Key behaviours

**Lookahead.** Each step finds the first uncovered moment in `[position, position + lookahead.seconds)`. If there is none, the engine sleeps. If there is one, it processes exactly one chunk starting there, then re-reads the player position, so a seek is handled by the very next step with no special casing.

**Chunk edges.** Fixed-length chunks cut sentences. If the last line of a chunk runs to within a fraction of a second of the edge it is assumed truncated: it is dropped, the chunk is recorded as covering only up to where that line began, and the next chunk starts there. Each chunk is guaranteed to advance by at least a few seconds so the loop cannot stall.

**Context.** The previous line is passed to Whisper as `initial_prompt`; the previous few Japanese lines are passed to the translator. The translator's context is cleared after a discontinuity (a seek) because the old lines would mislead it.

**Caching.** Results are stored per video, keyed on path, size, mtime, Whisper model, language, audio track and translator model, so changing any of those starts clean while re-watching is free.

**Publishing.** The SRT is rewritten atomically after every chunk. mpv gets `sub-add` the first time and `sub-reload` afterwards. When the played file changes, the player driver forgets its subtitle track and re-adds it for the new file.

## Adding a player

Implement `players.base.Player` (`position`, `duration`, `video_path`, `show_subtitles`, optionally `audio_track_index`) and register it in `players/__init__.py`. Players that cannot load external subtitles live need a different `show_subtitles`, such as an overlay window.
