"""`--scene tests.fakes.clis.described_page`, after `tests.fakes.clis.described`: one Markdown file, `PAGE`, and one
film, `FILM`, in the folder where the session of the made-up CLI works, so that a file is opened from a session that is not
Claude Code's."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

FILM = "clip.mp4"                                                            # as such a file begins; nothing plays it
PAGE = "README.md"                                                           # at the top of its folder
TEXT = "# The garden photos\n\nSorted by **month**, the oldest first.\n"     # a heading, a paragraph


def prepare(adapters, root: Path) -> None:
    """The file on the fake disk, where that session's folder is on the real one."""
    adapters.fs.add_file(str(root / "described" / "photos" / PAGE), TEXT)    # as the scene before names the folder
    adapters.fs.add_file(str(root / "described" / "photos" / FILM), b"\0\0\0\x20ftypisom" + b"\0" * 99)  # beside it
