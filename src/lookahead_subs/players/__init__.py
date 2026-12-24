from __future__ import annotations

from ..config import PlayerConfig
from .base import Player, PlayerDisconnected
from .mpv import MpvPlayer

__all__ = ["MpvPlayer", "Player", "PlayerDisconnected", "create_player"]


def create_player(cfg: PlayerConfig) -> Player:
    if cfg.kind == "mpv":
        return MpvPlayer(cfg.ipc)
    raise ValueError(f"unsupported player: {cfg.kind}")
