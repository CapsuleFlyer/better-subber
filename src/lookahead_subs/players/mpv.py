from __future__ import annotations

import json
import os
import socket
import threading
import time
from pathlib import Path

from .base import Player, PlayerDisconnected


class MpvError(RuntimeError):
    """mpv answered a command with an error (e.g. "property unavailable")."""


class MpvDisconnected(PlayerDisconnected):
    pass


class _PipeTransport:
    """Windows named pipe, e.g. \\\\.\\pipe\\mpvsocket."""

    def __init__(self, path: str) -> None:
        self._f = open(path, "r+b", buffering=0)  # noqa: SIM115

    def send(self, data: bytes) -> None:
        self._f.write(data)

    def recv(self) -> bytes:
        return self._f.read(4096)

    def close(self) -> None:
        self._f.close()


class _UnixTransport:
    def __init__(self, path: str) -> None:
        self._s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._s.settimeout(10)
        self._s.connect(path)

    def send(self, data: bytes) -> None:
        self._s.sendall(data)

    def recv(self) -> bytes:
        return self._s.recv(4096)

    def close(self) -> None:
        self._s.close()


class MpvIPC:
    """Minimal client for mpv's JSON IPC (--input-ipc-server)."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._t: _PipeTransport | _UnixTransport | None = None
        self._buf = b""
        self._req = 0
        self._lock = threading.Lock()

    def connect(self, timeout: float = 30.0) -> None:
        deadline = time.monotonic() + timeout
        while True:
            try:
                transport = _PipeTransport if os.name == "nt" else _UnixTransport
                self._t = transport(self.path)
                self._buf = b""
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise MpvDisconnected(f"could not connect to mpv at {self.path}") from None
                time.sleep(0.5)

    def close(self) -> None:
        if self._t is not None:
            try:
                self._t.close()
            except OSError:
                pass
            self._t = None

    def _read_msg(self) -> dict:
        assert self._t is not None
        while True:
            while b"\n" not in self._buf:
                chunk = self._t.recv()
                if not chunk:
                    raise MpvDisconnected("mpv closed the connection")
                self._buf += chunk
            line, _, self._buf = self._buf.partition(b"\n")
            if not line.strip():
                continue
            try:
                return json.loads(line)
            except ValueError:
                continue

    def command(self, *args):
        """Send a command and return its `data`. Events that arrive meanwhile are skipped."""
        if self._t is None:
            raise MpvDisconnected("not connected")
        with self._lock:
            self._req += 1
            rid = self._req
            payload = json.dumps({"command": list(args), "request_id": rid}) + "\n"
            try:
                self._t.send(payload.encode("utf-8"))
                while True:
                    msg = self._read_msg()
                    if msg.get("request_id") == rid:
                        break
            except OSError as e:
                self.close()
                raise MpvDisconnected(str(e)) from e
        if msg.get("error") != "success":
            raise MpvError(msg.get("error", "unknown error"))
        return msg.get("data")


class MpvPlayer(Player):
    def __init__(self, ipc_path: str) -> None:
        self.ipc = MpvIPC(ipc_path)
        self._sub_added = False
        self._sub_id: int | None = None

    def connect(self, timeout: float = 30.0) -> None:
        self.ipc.connect(timeout)

    def _prop(self, name: str):
        try:
            return self.ipc.command("get_property", name)
        except MpvError:
            return None

    def position(self) -> float | None:
        v = self._prop("time-pos")
        return float(v) if isinstance(v, (int, float)) else None

    def duration(self) -> float | None:
        v = self._prop("duration")
        return float(v) if isinstance(v, (int, float)) else None

    def is_paused(self) -> bool:
        return bool(self._prop("pause"))

    def video_path(self) -> str | None:
        path = self._prop("path")
        if not path or not isinstance(path, str):
            return None
        if "://" in path or os.path.isabs(path):
            return path
        cwd = self._prop("working-directory") or ""
        return str(Path(cwd) / path)

    def audio_track_index(self) -> int | None:
        aid = self._prop("aid")  # mpv's 1-based audio track id, or "no"/false
        if isinstance(aid, int) and not isinstance(aid, bool) and aid >= 1:
            return aid - 1
        return None

    def forget_subtitles(self) -> None:
        self._sub_added = False
        self._sub_id = None

    def _find_sub_id(self, path: str) -> int | None:
        tracks = self._prop("track-list") or []
        wanted = os.path.normcase(os.path.abspath(path))
        for t in tracks:
            ext = t.get("external-filename")
            if t.get("type") == "sub" and ext and os.path.normcase(os.path.abspath(ext)) == wanted:
                return t.get("id")
        return None

    def show_subtitles(self, path: str | Path) -> None:
        path = str(path)
        if not self._sub_added:
            self.ipc.command("sub-add", path, "select", "Lookahead")
            self._sub_added = True
            self._sub_id = self._find_sub_id(path)
            return
        try:
            if self._sub_id is not None:
                self.ipc.command("sub-reload", self._sub_id)
            else:
                self.ipc.command("sub-reload")
        except MpvError:
            # The track vanished (e.g. the user removed it): add it again.
            self._sub_added = False
            self.show_subtitles(path)
