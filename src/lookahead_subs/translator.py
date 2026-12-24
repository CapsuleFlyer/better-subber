from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from collections import deque
from typing import Protocol

from .config import TranslatorConfig

log = logging.getLogger(__name__)

LANGUAGE_NAMES = {"ja": "Japanese", "ko": "Korean", "zh": "Chinese", "en": "English"}

_PREFIX = re.compile(r"^translation\s*[:\uff1a]\s*", re.IGNORECASE)
_OPEN_QUOTES = "\"'\u201c\u300c"
_CLOSE_QUOTES = "\"'\u201d\u300d"


class Translator(Protocol):
    def translate(self, line: str) -> str | None: ...
    def reset_context(self) -> None: ...


def clean_translation(raw: str) -> str:
    """Strip the wrappers chatty models add around a translation."""
    text = _PREFIX.sub("", raw.strip())
    if len(text) >= 2 and text[0] in _OPEN_QUOTES and text[-1] in _CLOSE_QUOTES:
        text = text[1:-1].strip()
    return " ".join(text.split())


class OllamaTranslator:
    """Translates subtitle lines with a local Ollama model, with a rolling context window."""

    def __init__(self, cfg: TranslatorConfig, source_language: str = "ja") -> None:
        self.cfg = cfg
        self.source_name = LANGUAGE_NAMES.get(source_language, source_language)
        self._history: deque[str] = deque(maxlen=max(cfg.context_lines, 0))

    def reset_context(self) -> None:
        self._history.clear()

    def build_prompt(self, line: str) -> str:
        parts = [
            f"You are a subtitle translator. Translate the {self.source_name} subtitle line "
            f"into natural, concise {self.cfg.target_language}.",
            f"{self.source_name} often omits the subject; infer it from the previous lines. "
            "Output ONLY the translation, with no notes and no quotation marks.",
        ]
        if self.cfg.glossary:
            terms = "\n".join(f"{src} = {dst}" for src, dst in self.cfg.glossary.items())
            parts.append(f"Always translate these terms as given:\n{terms}")
        if self._history:
            parts.append("Previous lines:\n" + "\n".join(self._history))
        parts.append(f"Line: {line}")
        return "\n\n".join(parts)

    def _request(self, path: str, payload: dict | None = None) -> dict:
        url = self.cfg.url.rstrip("/") + path
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if data else {}
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as resp:
            return json.load(resp)

    def translate(self, line: str) -> str | None:
        """Translate one line. Returns None on failure so callers can fall back to the source."""
        payload = {
            "model": self.cfg.model,
            "prompt": self.build_prompt(line),
            "stream": False,
            "keep_alive": self.cfg.keep_alive,
            "options": {"temperature": 0.2},
        }
        self._history.append(line)
        try:
            result = self._request("/api/generate", payload)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            log.warning("translation failed (%s); showing source text instead", e)
            return None
        text = clean_translation(result.get("response", ""))
        return text or None

    def list_models(self) -> list[str]:
        data = self._request("/api/tags")
        return [m.get("name", "") for m in data.get("models", [])]
