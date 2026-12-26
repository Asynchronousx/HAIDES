"""The three signals that end the backend cleanly, heard by the running event loop: Ctrl+C, a kill, and the hang-up of a
closed terminal. What they do is the caller's (`launcher`): it stops, removes its files and leaves the sessions."""
from __future__ import annotations

import asyncio                                                               # the running loop
import signal                                                                # the three
from typing import Callable                                                  # what each calls


def on_stop_signal(callback: Callable[[], None]) -> None:
    """Call `callback` on the running loop at each of the three, from now on: none of them ends the process by itself."""
    loop = asyncio.get_running_loop()                                        # the backend's
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):               # Ctrl+C, a kill, a closed terminal
        loop.add_signal_handler(sig, callback)                               # on the loop, never inside the signal
