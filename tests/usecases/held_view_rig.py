"""One terminal kept by the backend, over a pty that runs nothing, with what happened around it in order. The tests of
`usecases/held_view` share it.
"""
import asyncio                                                               # the calls that wait

from ade.model.command_line import CommandLine                               # what is run
from ade.model.palette import BUILTIN, from_file                             # the colours it answers with
from ade.usecases.held_view import HeldView                                  # under test
from tests.fakes.clock import FakeClock                                      # a clock that waits
from tests.fakes.log import FakeLog                                          # what is said
from tests.fakes.pty_bridge import FakePty                                   # a pty that runs nothing

LINE = CommandLine(("/made/bin/madeup", "--session", "ses_1"), "/made/w")    # a line of a described CLI


def says(body: str) -> bytes:
    """A report of the program's."""
    return f"\x1b]7501;{body}\x1b\\".encode()


class World:
    """One view that is open, and what happened around it, in order."""

    def __init__(self, size=(120, 40)):
        """Opened at `size`; `done` holds every write, every byte a page was given and every change told."""
        self.pty, self.clock, self.log, self.done = FakePty(), FakeClock(), FakeLog(), []
        self.view = HeldView("0a", self.pty, self.clock, self.log, lambda: from_file(BUILTIN["haides"]), self.changed)
        feed = self.pty.feed_pty                                             # the made-up pty's own
        self.pty.feed_pty = lambda data: (feed(data), self.done.append(("write", bytes(data))))  # noted in order
        asyncio.run(self.view.start(LINE, {"A": "1"}, *size))

    def changed(self):
        """The row of the view is to be read again."""
        self.done.append(("changed", self.view.said and self.view.said.state))

    def show(self, cols=120, rows=40):
        """A page shows it, as the pane does: first heard, then shown."""
        self.view.on_output(lambda data: self.done.append(("page", data)))
        self.view.on_exit(lambda code: self.done.append(("over", code)))
        self.view.show(cols, rows)

    def advance(self, seconds):
        """Time passes."""
        asyncio.run(self.clock.advance(seconds))
