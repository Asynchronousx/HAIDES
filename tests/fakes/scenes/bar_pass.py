"""The scene `bar_pass` (`--scene bar_pass`): the left bar with one short section and one long one,
and a long menu of pages, every value made up, so that its split can be seen and measured.

- Sessions: the default fixture's three rows, all in `/home/user/project-1`: a short list.
- Files: that checkout as the scene `files` makes it, with forty more files at its top: a tree longer than the bar.
- Artifacts: row `00000002`'s transcript as the scene `files` writes it (seven pages), with thirty-three pages more:
  more than its menu shows at once.

With `--scene bar_pass_crowd` after this one, the list holds twelve rows more: both sections long.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import files                                         # the checkout, its git, its pages

MORE_FILES = 40                                                              # files added at the checkout's top
MORE_PAGES = 33                                                              # pages added to row 00000002's


def _page(n: int) -> bytes:
    """One published page of row 00000002's conversation, as Claude Code writes its line."""
    line = {"type": "frame-link", "cwd": files.CHECKOUT, "sessionId": files.SESSION, "artifactCount": 1,
            "frameUrl": f"https://claude.ai/made-up-page-{n}", "title": f"made-up page {n}"}  # a link and its title
    return json.dumps(line).encode() + b"\n"                                 # one JSON line


def prepare(adapters, root: Path) -> None:
    """The scene `files`, then the files that make the tree long, and the pages."""
    files.prepare(adapters, root)                                            # the checkout, its git, the transcript
    for n in range(1, MORE_FILES + 1):                                       # a long tree
        adapters.fs.add_file(f"made-up-{n:02d}.txt", f"made-up content {n}\n")  # at the checkout's top
    path = next(p for p in adapters.transcripts.files if p.name == f"{files.SESSION}.jsonl")  # its transcript
    first = files.PAGES + 1                                                  # after the scene's own pages
    adapters.transcripts.append(path, b"".join(_page(n) for n in range(first, first + MORE_PAGES)))  # a long list
