# Contributing

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
ruff check .
pytest
```

The tests need no GPU, ffmpeg, mpv or Ollama: those are replaced by fakes and small local stub servers. If you add behaviour to the engine, scheduler, store or a player driver, add a test next to the existing ones.

`config.example.toml` is generated from the `EXAMPLE_TOML` string in `src/lookahead_subs/config.py` and a test checks they match. After editing the string, regenerate the file:

```bash
python -c "from lookahead_subs.config import EXAMPLE_TOML; open('config.example.toml','w',encoding='utf-8',newline='\n').write(EXAMPLE_TOML)"
```

Bug reports are most useful with the output of `lookahead-subs check` and a `-v` log.
