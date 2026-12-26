"""The pane's one pty: what it runs, over which row, whether its child still runs, and the number that tells it from
every pty before it. Apart from `usecases/terminal`, which decides what the pane shows, when, and who may type: here
one pty takes another's place.

Every close and every take moves the number (`gen`), so that an older pty's bytes and end are dropped, and a page that
acknowledged an older one may not write to this one (`usecases/pages`). A close that ended a pty sends every page a
numbered `reset`, and the next take another. A launch's pty is hung up, never signalled: the session must outlive it.

What the pane says and what its terminal says reach a page over two sockets, either of them first. So a pty is told of
as one that shows something (`heard`) only once the page that types has acknowledged it: that page types what it kept as
soon as the pane says that the terminal is there, and it would be dropped before.
"""
from __future__ import annotations

from typing import Callable, Mapping                                         # the two listeners; a page's news

from ade.adapters.clock import Clock                                         # what a size waits for at most
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty                                      # the pty
from ade.model.driving import PtyKind, is_view                               # an attach, a launch, a view
from ade.model.session import Row                                            # a session
from ade.model.terminal.last_words import LastWords                          # what a view said before it ended
from ade.usecases.first_screen import FirstScreen                            # whether a kept one's screen stands
from ade.usecases.pages import Pages                                         # the pages that show the pane
from ade.usecases.redraw import Redraw                                       # the sizes a line's program is told


class PanePty:
    """One pty at a time. `Terminal` alone reads it, and types into `pty`."""

    def __init__(self, pages: Pages, log: Log, clock: Clock, heard: Callable[[], None],
                 ended: Callable[[int | None], None]):
        """No pty. `heard` is told after each output of the current pty (of one that its source keeps open, once its
        first screen stands: `usecases/first_screen`) that the page that types may answer (`Pages.cleared`), `ended`
        after its child's own end, with the exit code."""
        self._pages, self._log, self._clock = pages, log, clock              # who draws its bytes; its ends, said
        self._heard, self._ended = heard, ended                              # the two listeners
        self.pty: Pty | None = None                                          # the one pty, open or ended
        self.kind: PtyKind | None = None                                     # what it runs; None: no pty
        self.row: Row | None = None                                          # the row it is over
        self.alive, self.code = False, None                                  # its child runs; how the last one ended
        self.held = False                                                    # its source keeps it open: it can `show`
        self.gen = 0                                                         # bumped at every close and every take
        self.screen: Redraw | Pty | None = None                              # what is told the pages' size, and asked
                                                                             # for a whole screen
        self._words = LastWords()                                            # of the view that runs, or ran last
        self._first: FirstScreen | None = None                               # asked until a kept one's screen stands
        self._stands = False                                                 # it shows something, told or not yet

    @property
    def ran_s(self) -> float | None:
        """How long the program of one that its source keeps open has run; None for a line, which starts here."""
        return self._clock.monotonic() - self.pty.began if self.held else None

    def live(self, kind: PtyKind) -> bool:
        """Whether its child runs and is a `kind`."""
        return self.alive and self.kind is kind                              # never an ended one

    def failure(self) -> str | None:
        """Why the view that ended by itself did so with an error, in its program's last words, "" where it said none;
        None: it ended in order, or as nobody can say. Its screen goes with it, and so its words would."""
        return self._words.why if is_view(self.kind) and not self.alive and self.code else None

    def take(self, pty: Pty, kind: PtyKind, row: Row | None, more: Mapping[str, object] | None = None) -> None:
        """The one place where something that shows bytes and takes them becomes the pane's. It is heard while it is
        current; every page is told to clear its widget and acknowledge it, with a number no reset carried before (the
        number moves here too: a page that acknowledged the close's reset may not write to this one).

        It is a new pty, which its caller then opens on a line; or one that its source keeps open (`model.source.HELD`,
        `usecases/pane_held`), taken as it is, with `more` for the pages: its caller then has it `show` itself."""
        self._told_no_more()                                                 # the one before, if it is there still
        self.gen += 1                                                        # this one's own number
        gen = self.gen                                                       # kept by its two listeners
        pty.on_output(lambda data: self._output(gen, data))                  # its bytes, while it is current
        pty.on_exit(lambda code: self._exited(gen, code))                    # its end, while it is current
        self._pages.reset(gen, more)                                         # numbered: clears the old screen
        self.pty, self.kind, self.row, self.alive, self.code = pty, kind, row, True, None  # current now
        self._words = LastWords()
        self.held = more is not None                                         # open before, and after
        self.screen = pty                                                    # one that is kept open sees to it itself
        self._first = FirstScreen(self._pages.size, self.ran_s, self._clock, self._stood) if self.held else None
        if not self.held:                                                    # it is opened at the size of now
            self.screen = Redraw(pty, self._clock)
            self.screen.opened(*self._pages.size)

    def show(self) -> None:
        """A pty that was open before the page had it: the page is brought to the state its program is in, and the
        program draws. Nothing for any other, which draws when it starts."""
        if self.held:                                                        # taken as it was; one that ended says no more
            self.pty.show(*self._pages.size)                                 # at the size the pages hold

    def drop(self) -> None:
        """What was taken did not start, or is let go: the pane runs nothing."""
        self._told_no_more()
        self.screen = None
        self.pty, self.kind, self.row, self.alive, self.held = None, None, None, False, False  # as with none

    async def close(self) -> int | None:
        """Close the pty, if any: older output and ends are dropped from now on, and its screen is cleared from every
        page at once (a numbered `reset`). A launch's pty is hung up only (never signalled); another is hung up, then
        signalled while it lives. Its exit code; None with no pty."""
        self.gen += 1                                                        # everything older is stale
        pty, kind = self.pty, self.kind                                      # what runs
        self.drop()                                                          # nothing from now on
        if pty is None:                                                      # nothing was open
            return None                                                      # no reset: no page shows one
        self._pages.reset(self.gen)                                          # its screen goes: no pty takes this number
        code = await (pty.hang_up() if kind is PtyKind.LAUNCH else pty.close())  # a launch is never signalled
        self._log.event("pty.close", code=code)                              # how it ended
        return code                                                          # for a start that waits

    def _output(self, gen: int, data: bytes) -> None:
        """Bytes of the pty numbered `gen`: to every page, unless a newer one replaced it."""
        if gen == self.gen:                                                  # the current pty
            self._pages.output(data)                                         # every page draws them
            if is_view(self.kind):
                self._words.read(data)
            if not self.held:
                self.screen.read(data)                                       # its answer to a size, where one waits
            if self._first is not None and not self._first.read(data):       # a loader stays, up to its bound
                return
            self._stood()

    def _stood(self) -> None:
        """What runs has its screen: from here on it is heard, and the loader over it may go, at once or as soon as the
        page that types is clear for it (`acknowledged`)."""
        self._first, self._stands = None, True
        if self._pages.cleared(self.gen):
            self._heard()

    def acknowledged(self) -> None:
        """A page is clear for a pty: one whose screen stands already waited for that."""
        if self._stands:
            self._stood()

    def _exited(self, gen: int, code: int | None) -> None:
        """The child of the pty numbered `gen` ended by itself; an older one's end says nothing."""
        if gen == self.gen:                                                  # the current pty
            self.alive, self.code = False, code                              # ended: its screen stays
            self._told_no_more()
            self._log.event("pty.exit", code=code)                           # how
            self._ended(code)                                                # what the pane says of it

    def _told_no_more(self) -> None:
        """No size waits for the program of a line any more, and nobody for a kept one's first screen. One that is kept
        open runs on, and sees to its size itself."""
        if self._first is not None:
            self._first.end()
        self._first, self._stands = None, False
        if self.screen is not None and not self.held:
            self.screen.end()
