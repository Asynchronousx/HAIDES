"""The scene `osc_links` (`--scene osc_links`): a terminal's own links (OSC 8, the escape a program writes to make a
word a link) on the session's screen and in the shell's drawer. Every pty of the app but a launch prints links first,
then runs the fake composition's `cat -v` in raw mode: one row for each of `LEADS`, whose words say something else than
where they lead, then two on one row: one whose visible text is its address, one whose visible text is a word. The
listed rows' folders are on the fake disk, so that the shell can start in them (as the scene `shell` does). Every
address and word is made up.

    .venv/bin/python -m tests.fakes.app --scene osc_links
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends
from tests.fakes.scenes.link_reveal import INSIDE                            # a file that a row's folder holds

SHOWN = "https://made-up.invalid/osc-shown"                                  # a link that shows its address
HIDDEN = "https://made-up.invalid/osc-word"                                  # a link behind a word
WORD = "made-up-word"                                                        # the word it shows
TO = "https://made-up.invalid/to/"                                           # where the words below lead
NO_ADDRESS = {"release notes": TO + "notes", "v1.0.0": TO + "version", "README.md": TO + "readme",  # words → address
              "made-up.example/HAIDES": TO + "page", "Node.js docs": TO + "docs", INSIDE: TO + "file"}
AN_ADDRESS = {"https://made-up.example/shown": TO + "shown", "HTTPS://MADE-UP.EXAMPLE/loud": TO + "loud"}  # another one
HOLDS_ONE = "url=https://made-up.example/run"                                # words with an address, not at their start
MISREAD = {"a Cyrillic letter": "https://m\u0430de-up.invalid/x",            # an address made to be misread
           "a name before": "https://made-up.example@made-up.invalid/y"}
LEADS = {**NO_ADDRESS, **AN_ADDRESS, HOLDS_ONE: TO + "run", **MISREAD}       # every one of them, a row each
LINK = "\\033]8;;{uri}\\007{text}\\033]8;;\\007"                             # OSC 8 for printf, ended by BEL
ROWS = "".join(LINK.format(uri=uri, text=text) + "\\r\\n" for text, uri in LEADS.items())  # first: a low drawer
LINKS = " ".join((LINK.format(uri=SHOWN, text=SHOWN), LINK.format(uri=HIDDEN, text=WORD)))  # shows the last row


class LinksPty(CatPty):
    """The fake composition's pty, whose attach and shell print the links, then echo with `cat -v`."""
    CAT = ("sh", "-c", f"stty raw -echo && printf '\\033[0m{ROWS}{LINKS}\\r\\n' && exec cat -v")  # then as received


def prepare(adapters, root: Path) -> None:
    """Every listed row's folder made on the fake disk; every pty the one above."""
    for entry in adapters.cli.entries:                                       # the rows as listed now
        if isinstance(entry.get("cwd"), str):                                # a folder named
            adapters.fs.add_dir(entry["cwd"])                                # there, for the shell's start
    adapters.new_pty = lambda: LinksPty(root)                                # the session and the shell print them
