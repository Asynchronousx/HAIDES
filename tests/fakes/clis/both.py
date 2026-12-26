"""`--scene tests.fakes.clis.both`: the scene beside it (`described`), whose sessions end with their terminal, and a second
coding CLI, the same program under another name, whose server keeps its sessions: they go on when the app ends. With
Claude Code's rows from the scene before, a window that holds every kind there is.

No server runs: the line that asks about it is answered that it does, which is all the app goes by. The run before has
left one session of it as well, `KEPT`, whose terminal is not open; what is typed in it says what it does next.
"""
from __future__ import annotations

import sys                                                                   # the interpreter the program runs with
from dataclasses import replace                                              # the scene's own parts, but one
from pathlib import Path                                                     # the app's folder

from ade.adapters.cli_lines import CliLines                                  # its short lines, run for real
from ade.adapters.pty_bridge import Pty                                      # a real terminal
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended
from ade.model.held.entry import Entry                                       # a session of the run before
from ade.model.source_list import AddedSource                                # an account a person added
from tests.fakes.clis import described                                       # the one that nothing keeps

NAME, LABEL, OWN = "keeper", "Keeper", "0000000b"                            # its id, its name; the session's own key
KEPT, CALLED = f"{NAME}/{OWN}", "label the seed tins"                        # as the app holds it; the person's words
SERVER = """[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"
[lines]"""
TEXT = (described.TEXT.replace(f'"{described.NAME}"', f'"{NAME}"').replace(described.LABEL, LABEL)
        .replace("[lines]", SERVER))                                         # its file: the other's, with a server
ASKED = "import sys\nif sys.argv[1:2] == ['server']:\n    print('is running')\n    sys.exit(0)\n"  # before the program's own


class HereLines(CliLines):
    """A CLI's short lines, run for real in a folder that is there: the made-up person has no home on the disk."""

    def __init__(self, folder: str):
        """`folder`: where each runs."""
        super().__init__()
        self._folder = folder

    async def run(self, line: CommandLine, *rest) -> CliResult:
        """As the real one, elsewhere."""
        return await super().run(replace(line, cwd=self._folder), *rest)


def prepare(adapters, root: Path) -> None:
    """The scene beside it; then the second program, its file, its account, its session, its terminals."""
    described.prepare(adapters, root)                                        # its folders are made
    folder = root / "described"
    (folder / "clis" / f"{NAME}.toml").write_text(TEXT, encoding="utf-8")
    program = folder / "bin" / NAME                                          # found as the other is
    source = described.PROGRAM.read_text(encoding="utf-8")
    first = source.index("\nimport ") + 1                                    # after its words and its `__future__` line
    program.write_text(f"#!{sys.executable} -I\n{source[:first]}{ASKED}{source[first:]}", encoding="utf-8")
    program.chmod(0o755)
    store = adapters.held.store                                              # what the app kept of the others
    store.files[NAME] = (Entry(OWN + "0" * 24, str(folder / "photos"), 1, OWN, CALLED, "done", at=described.AT, begun=True),)
    adapters.held = replace(adapters.held, lines=HereLines(str(folder)))
    adapters.added.sources = (*adapters.added.sources, AddedSource(NAME, NAME, LABEL, None))
    before = adapters.new_pty                                                # the scene's beside it

    def new_pty() -> Pty:
        """A terminal as before, but a real one for this program's own lines."""
        pty = before()
        others = pty.open

        async def open_(argv, *rest) -> None:
            """The program itself, or as before."""
            await (Pty.open(pty, argv, *rest) if argv[0] == str(program) else others(argv, *rest))
        pty.open = open_
        return pty
    adapters.new_pty = new_pty
