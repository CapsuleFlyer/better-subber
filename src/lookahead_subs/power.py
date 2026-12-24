from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)

_BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def lower_process_priority() -> None:
    """Run below normal priority so games and other apps win when they need the machine.

    This affects CPU scheduling. GPU contention is mostly controlled by how rarely
    we transcribe (the lookahead buffer), not by process priority.
    """
    try:
        if os.name == "nt":
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.SetPriorityClass(
                kernel32.GetCurrentProcess(), _BELOW_NORMAL_PRIORITY_CLASS
            )
        else:
            os.nice(5)
    except Exception as e:  # noqa: BLE001 - priority is best effort
        log.debug("could not lower priority: %s", e)
