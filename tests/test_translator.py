import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from lookahead_subs.config import TranslatorConfig
from lookahead_subs.translator import OllamaTranslator, clean_translation


class _Handler(BaseHTTPRequestHandler):
    bodies: list[dict] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.bodies.append(body)
        out = json.dumps({"response": ' "Hello there." '}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    _Handler.bodies = []
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_clean_translation():
    assert clean_translation(' "Hello there." ') == "Hello there."
    assert clean_translation("Translation: Hi") == "Hi"
    assert clean_translation("two\nlines  here") == "two lines here"
    assert clean_translation("\u300chello\u300d") == "hello"


def test_prompt_contains_glossary_and_context():
    cfg = TranslatorConfig(glossary={"\u30b5\u30af\u30e9": "Sakura"}, context_lines=2)
    t = OllamaTranslator(cfg)
    t._history.extend(["line one", "line two", "line three"])  # maxlen 2 keeps the last two
    prompt = t.build_prompt("now")
    assert "\u30b5\u30af\u30e9 = Sakura" in prompt
    assert "line one" not in prompt
    assert "line two" in prompt and "line three" in prompt
    assert prompt.rstrip().endswith("Line: now")


def test_translate_against_stub_server_and_context_rolls(server):
    t = OllamaTranslator(TranslatorConfig(url=server, timeout_s=5))
    assert t.translate("first") == "Hello there."
    assert t.translate("second") == "Hello there."
    assert "first" in _Handler.bodies[1]["prompt"]
    assert _Handler.bodies[0]["stream"] is False
    t.reset_context()
    assert "first" not in t.build_prompt("third")


def test_unreachable_server_returns_none():
    t = OllamaTranslator(TranslatorConfig(url="http://127.0.0.1:1", timeout_s=1))
    assert t.translate("anything") is None
