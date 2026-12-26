"""The scene `stops` (`--scene stops`, after another one): that scene's `claude` stops the session it is asked to, where
the fake app's own refuses each, so that what a session's own window does as its person closes it is seen to its end."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """No stop is refused."""
    adapters.cli.outcomes.pop("stop", None)                                  # unscripted: a plain success
