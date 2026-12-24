import json
import os
import socket
import tempfile
import threading

import pytest

from lookahead_subs.players.mpv import MpvPlayer

pytestmark = pytest.mark.skipif(os.name == "nt", reason="uses a Unix socket")


class FakeMpv:
    """Tiny stand-in for mpv's JSON IPC server."""

    def __init__(self, props):
        self.props = props
        self.commands: list[list] = []
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "mpv.sock")
        self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.srv.bind(self.path)
        self.srv.listen(1)
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        conn, _ = self.srv.accept()
        buf = b""
        while True:
            data = conn.recv(4096)
            if not data:
                return
            buf += data
            while b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                req = json.loads(line)
                cmd = req["command"]
                self.commands.append(cmd)
                # An unrelated event arrives before every reply, like in real mpv.
                conn.sendall(b'{"event":"tick"}\n')
                reply = {"request_id": req["request_id"], "error": "success", "data": None}
                if cmd[0] == "get_property":
                    if cmd[1] in self.props:
                        reply["data"] = self.props[cmd[1]]
                    else:
                        reply["error"] = "property unavailable"
                conn.sendall((json.dumps(reply) + "\n").encode())


@pytest.fixture
def mpv():
    return FakeMpv(
        {
            "time-pos": 12.5,
            "duration": 1400.0,
            "path": "/videos/a.mkv",
            "aid": 2,
            "pause": False,
            "track-list": [
                {"type": "audio", "id": 1},
                {"type": "sub", "id": 3, "external-filename": "/tmp/subs/a.ja.srt"},
            ],
        }
    )


def test_reads_properties_and_skips_events(mpv):
    p = MpvPlayer(mpv.path)
    p.connect(timeout=5)
    assert p.position() == 12.5
    assert p.duration() == 1400.0
    assert p.video_path() == "/videos/a.mkv"
    assert p.audio_track_index() == 1  # aid 2 -> second audio stream
    assert p.is_paused() is False


def test_unavailable_property_gives_none():
    m = FakeMpv({})
    p = MpvPlayer(m.path)
    p.connect(timeout=5)
    assert p.position() is None
    assert p.video_path() is None
    assert p.audio_track_index() is None


def test_show_subtitles_adds_once_then_reloads_by_id(mpv):
    p = MpvPlayer(mpv.path)
    p.connect(timeout=5)
    p.show_subtitles("/tmp/subs/a.ja.srt")
    p.show_subtitles("/tmp/subs/a.ja.srt")
    names = [c[0] for c in mpv.commands if c[0] != "get_property"]
    assert names == ["sub-add", "sub-reload"]
    assert ["sub-reload", 3] in mpv.commands


def test_forget_subtitles_makes_next_call_add_again(mpv):
    p = MpvPlayer(mpv.path)
    p.connect(timeout=5)
    p.show_subtitles("/tmp/subs/a.ja.srt")
    p.forget_subtitles()
    p.show_subtitles("/tmp/subs/a.ja.srt")
    assert [c[0] for c in mpv.commands].count("sub-add") == 2
