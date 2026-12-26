"""The scene `paste_keys` (`--scene paste_keys`): the app told that it runs on the third system, whose terminals paste
at Ctrl+V themselves, and a session whose program asks for a paste as one piece, as the coding CLIs do.

- The launcher's word for the system is the only thing changed: the key map, the paths and what pastes in a session's
  terminal are what the app makes of it.
- The attach's stand-in asks for bracketed pastes (`?2004h`), then echoes with `cat -v`: a paste comes back between
  `^[[200~` and `^[[201~`, a control key as `^V`.

    .venv/bin/python -m tests.fakes.app --scene paste_keys
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.path_form import WINDOWS                                      # the third system
from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

PASTE_CAT = ("sh", "-c", "stty raw -echo && printf '\\033[?2004h' && exec cat -v")  # pastes asked for; as received


class PastePty(CatPty):
    """The fake composition's pty, whose attached program takes a paste as one piece."""
    CAT = PASTE_CAT                                                          # every line but a launch


def prepare(adapters, root: Path) -> None:
    """The launcher's word for the system, and the terminal of the scene."""
    adapters.host = WINDOWS                                                  # its paths, its keys
    adapters.new_pty = lambda: PastePty(root)                                # in every terminal
