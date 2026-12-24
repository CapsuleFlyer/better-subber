# Roadmap

## Done (v0.1 scaffold)

- [x] mpv JSON IPC driver (Unix socket and Windows named pipe)
- [x] Lookahead scheduler with seek handling and coverage tracking
- [x] Chunk-edge handling so sentences are not cut in half
- [x] faster-whisper transcriber with hallucination filter
- [x] Ollama translator with rolling context and glossary
- [x] Per-video JSON cache
- [x] `run`, `once`, `check`, `init-config` commands
- [x] Unit tests for scheduling, caching, SRT, config, translator and the mpv client

## Next: make it real

- [ ] Verify the Windows named-pipe path against a real mpv
- [ ] Verify CUDA under Windows with the pip-installed cuBLAS/cuDNN libraries
- [ ] Measure real GPU duty cycle and tune default lookahead and chunk sizes
- [ ] Unload the Whisper model after a long idle period to free VRAM

## Quality

- [ ] Translate a whole chunk in one request (better context, fewer round trips)
- [ ] Optional second pass that re-times lines against VAD boundaries
- [ ] Glossary suggestions from proper nouns seen so far
- [ ] Dedicated Japanese backends (SakuraLLM, PLaMo-translate) and any OpenAI-compatible local server (llama.cpp, LM Studio)

## Players and inputs

- [ ] VLC driver (HTTP interface)
- [ ] MPC-HC / PotPlayer drivers
- [ ] Overlay window for players that cannot load subtitles live
- [ ] Live mode for streams and browser tabs: capture system audio (WASAPI loopback) with a few seconds of delay
- [ ] YouTube helper (`yt-dlp` download, or fetch existing captions first)

## Packaging

- [ ] `pipx` install and a tray app with a GPU usage cap
- [ ] Prebuilt Windows release
