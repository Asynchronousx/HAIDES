"""The scene `kinds`: the scene `whole` (eight rows, «write the api guide» in `~/guide` with its Diff, Files, pages
and strip), and made-up files of every kind the page draws a glyph for, written by the guide's session (untracked): on
the fake disk (the Files tree), in git's status and in the transcript (the Diff tab's list). Grouped in few folders so
that one tree, five folders open, shows every kind. Every name is made up; the files' text is `diff_many`'s made-up
Python, whatever the extension: only names are drawn.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import diff_many, whole                              # the composed window; the adder

MIXED = {                                                                    # path → made-up lines
    "src/app.ts": 12, "src/index.js": 8, "src/render.rs": 10, "src/fast.cpp": 6, "src/main.go": 9,
    "src/deploy.sh": 5, "docs/notes.txt": 4, "docs/guide.pdf": 3, "assets/diagram.svg": 3, "assets/shot.jpg": 2,
    "config/site.yaml": 6, "config/theme.toml": 4, "pages.csv": 5, "package.json": 7, "dist/guide-1.2.tar.gz": 2,
    "dist/librender.so": 2, "LICENSE": 3, "Makefile": 4, "notes.unknownext": 1,
}


def prepare(adapters, root: Path) -> None:
    """The scene `whole`, then the files of every kind."""
    whole.prepare(adapters, root)                                            # the window, composed
    diff_many.add(adapters, MIXED)                                           # disk, status, transcript
