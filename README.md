# lookahead-subs

Local subtitles that stay a little ahead of your video player.

Running Whisper over a whole movie pins your GPU at 100% until it finishes. This tool does something different: it asks your player where it is, transcribes only the next minute or two of audio, translates it with a local LLM, and then goes idle until the playhead gets close to the edge again. Everything runs on your machine.

```
 ┌────────┐  position, path,     ┌──────────────────────────────┐
 │  mpv   │  audio track         │  lookahead-subs              │
 │        │ ───────────────────▶ │                              │
 │        │   (JSON IPC)         │  1. find first gap in the    │
 │        │                      │     next N seconds           │
 │        │                      │  2. ffmpeg → 30 s of audio   │
 │        │                      │  3. faster-whisper (GPU)     │
 │        │                      │  4. Ollama translate (GPU)   │
 │        │ ◀─────────────────── │  5. write .srt, sub-reload   │
 └────────┘   sub-add/sub-reload └──────────────────────────────┘
```

Seeking just works: the next step looks at wherever the playhead is now, and anything already transcribed is cached on disk, so rewinding and re-watching is free.

## Status

Early scaffold (v0.1). The core logic (lookahead scheduling, chunk-edge handling, SRT output, caching, the mpv IPC client against a fake server, the Ollama client against a stub) has unit tests. **Not yet verified end to end on real hardware**, in particular:

- the Windows named-pipe path to mpv,
- faster-whisper on CUDA under Windows,
- translation quality and latency with real models.

Treat the first run as a shakedown and open issues for whatever breaks.

## Requirements

- Python 3.11 to 3.13 (3.12 recommended; very new Python versions may lack wheels for some dependencies)
- [ffmpeg](https://ffmpeg.org/) on `PATH` (`winget install ffmpeg`)
- [mpv](https://mpv.io/) as the player
- [Ollama](https://ollama.com/) for translation (optional; `--no-translate` skips it)
- An NVIDIA GPU is strongly recommended. CPU works but will not keep up with `large-v3-turbo`.

## Quick start (Windows / PowerShell)

```powershell
git clone <your-repo-url> lookahead-subs
cd lookahead-subs
.\scripts\setup.ps1                  # creates .venv, installs everything (add -Cpu to skip CUDA libs)
.\.venv\Scripts\Activate.ps1

lookahead-subs check                 # ffmpeg, GPU, faster-whisper, Ollama
ollama pull qwen2.5:7b               # the default translation model

mpv --input-ipc-server=\\.\pipe\mpvsocket "C:\path\to\video.mkv"
lookahead-subs run                   # in a second terminal
```

To always expose the IPC socket, put `input-ipc-server=\\.\pipe\mpvsocket` in `%APPDATA%\mpv\mpv.conf`.

Other commands:

```powershell
lookahead-subs once "C:\path\to\video.mkv"        # whole file to an .srt, no player needed
lookahead-subs once video.mkv --audio-track 1     # pick a different audio stream
lookahead-subs run --no-translate                 # Japanese only
lookahead-subs init-config                        # write an editable config.toml
```

The first run downloads faster-whisper's own copy of the model (CTranslate2 format). It cannot reuse the `.pt` file the original `openai-whisper` package cached.

## Configuration

`lookahead-subs init-config` writes [config.example.toml](config.example.toml) to your config folder. Every option is optional. The ones you are most likely to touch:

| Option | Default | What it does |
| --- | --- | --- |
| `lookahead.seconds` | `90` | How far ahead of the playhead subtitles are kept ready. |
| `lookahead.chunk_seconds` | `30` | Audio per Whisper call. |
| `whisper.model` | `large-v3-turbo` | Any faster-whisper model name. |
| `whisper.compute_type` | `int8_float16` | Lower VRAM and power than `float16`. |
| `whisper.audio_track` | `auto` | Follows mpv's selected audio track. |
| `translator.model` | `qwen2.5:7b` | Any Ollama model. |
| `translator.glossary` | empty | Force consistent names and terms. |
| `output.mode` | `both` | `source`, `target` or `both` (translation above original). |

## Keeping GPU use low

- **Lookahead window.** The GPU only works when the buffer is short. Once 90 s are ready it idles, so load arrives in short bursts instead of one long run.
- **VAD filter.** Silence and music are skipped rather than transcribed.
- **`int8_float16`.** Smaller and cheaper than full `float16`.
- **Below-normal process priority** (`power.low_priority`), so a game or browser wins when it needs the CPU.
- A smaller `lookahead.seconds` means less work done speculatively if you tend to skip around.

### 8 GB GPUs

`large-v3-turbo` in `int8_float16` plus a 7B model at Q4 is roughly 7 to 8 GB together (rough figures, check yours with Task Manager), which is tight once the desktop takes its share. If you run out of VRAM:

- switch `translator.model` to something smaller such as `gemma3:4b`,
- lower `translator.keep_alive` so Ollama unloads its model sooner,
- or use `whisper.model = "medium"`.

## Limitations

- Local files only. Streams and browser tabs cannot be read ahead; see the roadmap for a live-capture mode.
- mpv only for now (VLC and others are on the roadmap).
- The Whisper model stays loaded in VRAM while the tool runs, even when idle.
- Translation is line by line with a few lines of context, so it can miss longer-range context.

## Troubleshooting

- **`CUDA` errors or `cublas`/`cudnn` DLL not found.** faster-whisper needs CUDA 12 runtime libraries. `scripts\setup.ps1` installs them from pip; run `lookahead-subs check` to see whether a GPU is detected.
- **Subtitles never appear.** Confirm mpv was started with `--input-ipc-server` using the same path as `player.ipc`, and watch the log with `-v`.
- **Wrong language or gibberish.** The file probably has several audio tracks; set `whisper.audio_track` or switch tracks in mpv.
- **Ollama errors.** `ollama list` should show your model; `lookahead-subs check` reports whether the server is reachable.
- **Half-downloaded models.** Delete the folder under `%USERPROFILE%\.cache\huggingface\hub` and let it download again. `scripts\check_whisper_models.ps1` shows what you have and flags suspiciously small ones.

## Docs

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md)

## License

MIT, see [LICENSE](LICENSE).
