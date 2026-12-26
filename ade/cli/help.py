"""What `haides --help` and `haides --version` print: the lines a person types, in the words of `docs/guide.md`. Nothing is
asked of a backend and nothing is started. The packaged app leaves out the lines that serve the run from source only.
"""
from __future__ import annotations

import sys                                                                   # a version nobody can read

from ade.adapters.product_files import ProductFileError, ProductFiles        # the app's one version number
from ade.cli import ade as client                                            # the exit codes

HELP, VERSION = ("--help", "-h", "help"), ("--version",)                     # as the first argument
_HEAD = "HAIDES keeps the sessions of your coding CLIs in one list, with the terminal of each one beside it.\n"
_SOURCE = (("haides", "opens the window"),                                   # the run from source only
           ("haides --no-window", "starts the backend without a window, apart from this terminal"),
           ("haides --stop", "ends the backend; the sessions that their CLI keeps go on"),
           ("haides --autostart on|off|status", "starts the backend with the desktop, without a window"))
_BOTH = (("haides state", "what the window shows now: every session with what it does"),
         ("haides start <folder> --prompt \"<text>\"", "a new session in that folder"),
         ("haides select <session>", "that session in the window"),
         ("haides accounts", "the CLIs and accounts that are used here, and those that can be added"),
         ("haides commands", "every command, its arguments and its kind"),
         ("haides --check-cli <cli>", "what the app can do with a coding CLI, line by line"),
         ("haides --version", "the version of HAIDES"),
         ("haides --help", "these lines"))
_OPEN = "\nThe commands without -- speak to the running app: open HAIDES first."


def asked(word: str, packaged: bool) -> int | None:
    """Answer `word`, the first argument, and give the exit code; None: it asks for neither."""
    if word in HELP:
        client.in_utf8()                                                     # a console of another code page
        print(text(packaged), flush=True)
        return client.EXIT_OK
    if word not in VERSION:
        return None                                                          # a flag, or a command
    try:
        print(f"haides {ProductFiles().read().version}", flush=True)         # the same number as «About»
    except ProductFileError as error:                                        # a copy with a file missing
        print(f"haides: the version cannot be read: {error}", file=sys.stderr)
        return client.EXIT_REFUSED
    return client.EXIT_OK


def text(packaged: bool) -> str:
    """The whole help: one line for each line a person types, the packaged app's without those it refuses."""
    lines = _BOTH if packaged else _SOURCE + _BOTH
    width = max(len(line) for line, _what in lines)                          # one column for what they do
    return "\n".join([_HEAD, *(f"  {line:<{width}}  {what}" for line, what in lines), _OPEN])
