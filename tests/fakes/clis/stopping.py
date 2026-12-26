"""`--scene tests.fakes.clis.stopping`, after another scene: Claude Code's usual account stops a session when asked, so
that one of its own can be hidden (the fake app refuses a stop by itself)."""
from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """Every stop answers as one that worked."""
    adapters.cli.outcomes["stop"] = (0, "", "")                              # exit 0, nothing said
