from pathlib import Path

import pytest

from lookahead_subs.config import EXAMPLE_TOML, AppConfig, ConfigError, load_config


def write(tmp_path, text):
    p = tmp_path / "config.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_defaults_validate():
    AppConfig().validate()


def test_override_merges_over_defaults(tmp_path):
    cfg = load_config(write(tmp_path, '[whisper]\nmodel = "small"\n[lookahead]\nseconds = 120\n'))
    assert cfg.whisper.model == "small"
    assert cfg.whisper.language == "ja"  # untouched default
    assert cfg.lookahead.seconds == 120


def test_glossary_table(tmp_path):
    cfg = load_config(write(tmp_path, '[translator.glossary]\n"A" = "B"\n'))
    assert cfg.translator.glossary == {"A": "B"}


def test_unknown_option_rejected(tmp_path):
    with pytest.raises(ConfigError, match="whisper.modle"):
        load_config(write(tmp_path, '[whisper]\nmodle = "x"\n'))


def test_invalid_toml_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "[whisper\n"))


def test_validation_errors(tmp_path):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '[output]\nmode = "nope"\n'))
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, "[lookahead]\nseconds = 10\nchunk_seconds = 30\n"))
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, '[whisper]\naudio_track = "left"\n'))


def test_example_toml_loads_and_equals_defaults(tmp_path):
    loaded = load_config(write(tmp_path, EXAMPLE_TOML))
    assert loaded.player.ipc == r"\\.\pipe\mpvsocket"  # the example shows the Windows path
    expected = AppConfig()
    expected.player.ipc = loaded.player.ipc  # the real default is OS-dependent
    assert loaded == expected


def test_config_example_file_in_sync_with_embedded_copy():
    path = Path(__file__).resolve().parents[1] / "config.example.toml"
    assert path.read_text(encoding="utf-8") == EXAMPLE_TOML
