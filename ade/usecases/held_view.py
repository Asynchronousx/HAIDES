"""One session of a described CLI in a terminal the backend keeps open, whether a page shows it or not.

To its program it is one terminal from beginning to end. It is always read, so that the program never waits for a
reader; its questions are answered here and nowhere else, in the same step that reads them; what it says of itself is
kept (`records`, `modes`, `resumes`). To the pane it is a pty that is open already (`usecases/pane_pty`): `show` brings
a page to the state the program is in, `close` lets go of it and leaves the program running, and only `hang_up` ends
the view, with no signal, so that nothing the program has started is ended with it.

A page that comes back starts from an empty terminal. It is sent the modes in force and no old output: the program is
told sizes until it has drawn a whole screen, also one that is busy (`usecases/redraw`).
"""
from __future__ import annotations

import asyncio                                                               # what others wait for
import secrets                                                               # the terminal's own token
from typing import Callable, Iterator, Mapping                               # the listeners; the variables

from ade.adapters.clock import Clock, Timer                                  # an instant; a rest
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import MAX_SIZE, MIN_SIZE, Pty, PtyClosed       # the terminal, and the sizes it can have
from ade.model.command_line import CommandLine                               # what it runs, and where
from ade.model.held.stands import stands_for                                 # how long a word waits to be told
from ade.model.held.typed import Typed, after, begun                         # typed, and not sent
from ade.model.palette import Palette                                        # what it answers with
from ade.model.terminal import modes as switches                             # what the program has switched
from ade.model.terminal import program_resume as resume                      # how it says it can be brought back
from ade.model.terminal import program_status as status                      # what it says it does
from ade.model.terminal.answers import answers                               # to its questions
from ade.model.terminal.last_words import LastWords                          # why it ended, as it said
from ade.model.terminal.safe_text import one_line                            # its window's title, made safe
from ade.model.terminal.stream import OSC, Sequence, read                    # what it wrote, cut into sequences
from ade.usecases.redraw import Redraw                                       # the sizes it is told

TOKEN_BYTES = 24                                                             # of a terminal's token: 32 characters
_TITLES, _STATES = (b"0;", b"2;"), (b"7501;", b"9;4")                        # how the sequences begin that say one


class CannotOpen(OSError):
    """A session has no terminal and can be given none, said in words."""


class HeldView:
    """One terminal, used once: `start`, then `hang_up`."""

    def __init__(self, key: str, pty: Pty, clock: Clock, log: Log, palette: Callable[[], Palette],
                 changed: Callable[[], None], windows: bool = False, name_in: Callable[[str], str] | None = None):
        """Nothing runs yet. `key` names it in the log; `palette` gives the colours of now; `changed` is told when what
        a row needs of it is another: what it says, how to bring it back, its end. `windows`: whose paths it writes;
        `name_in` finds a session's name in a window's title, for a CLI that tells it there and not in its reports."""
        self.key, self._pty, self._clock, self._log = key, pty, clock, log   # its name; the outside world
        self._palette, self._changed, self._name_in = palette, changed, name_in  # its colours; who hears of it
        self.name = ""                                                       # its session's, as it tells it now
        self.left = 0                                                        # how often such a name has gone: what it
                                                                             # shows since may be another session
        self.begun = False                                                   # and it worked before it had a name again
        self.records, self.modes = status.Records(), switches.Modes()        # what the program has said so far
        self.named: tuple[str, ...] = ()                                     # the ids by which it named, the last time
                                                                             # it did, what goes on in it
        self.said: status.Record | None = None                               # what a row says of it: nothing yet, or
                                                                             # it says nothing at all
        self._wait: Timer | None = None                                      # until its last word has stood long enough
        self._stands = 0.0                                                   # how long that is; 0: none waits
        self.resumes, self._token = resume.Resumes(), ""                     # and how it comes back; proves who says it
        self._windows = windows                                              # which paths are whole, in what it says
        self._sizes = Redraw(pty, clock)                                     # what it is told of its size, and when
        self.alive, self.code = False, None                                  # it runs; how it ended
        self.words: LastWords | None = LastWords()                           # and why, as it said; None: a page has
                                                                             # shown its screen, which says it
        self.news, self.over = asyncio.Event(), asyncio.Event()              # it has said something, or ended; it ended
        self.place, self.began = ("", ""), 0.0                               # its program and folder; when it started
        self.used = clock.monotonic()                                        # when something last happened to it: a
                                                                             # page on it, a key, another state
        self.kept = False                                                    # its session goes on without it and can
                                                                             # be opened again: its source says so
        self.passing = False                                                 # it shows no session of the list yet
        self.prompted = False                                                # its line held a person's first message:
                                                                             # its source says so
        self.spoken = False                                                  # a row has said a word of it since it runs
        self.hung = False                                                    # the app has ended it, not its program
        self.deaf = False                                                    # the reading failed: bytes go on
        self._typed = Typed()                                                # what a person typed in it
        self.works = 0                                                       # how many times it has begun to work
        self._cut = b""                                                      # the start of a sequence, its end to come
        self._page: Callable[[bytes], None] | None = None                    # who draws its bytes; None: nobody
        self._told_end: Callable[[int | None], None] | None = None           # and hears of its end

    async def start(self, line: CommandLine, variables: Mapping[str, str], cols: int, rows: int) -> None:
        """Run `line` with `variables` and the terminal's token, a new one for each. Raises as the pty's own open does;
        nothing runs then."""
        self._pty.on_output(self._read)                                      # both before it starts
        self._pty.on_exit(self._ended)
        self._sizes.opened(cols, rows)
        self.alive = True                                                    # an end may come before the open returns
        self.place, self.began = (line.argv[0], line.cwd), self._clock.monotonic()  # the others there wait for it
        self._token = secrets.token_urlsafe(TOKEN_BYTES)                     # known to this program and what it starts
        try:
            await self._pty.open(line.argv, line.cwd, {**variables, resume.TOKEN_NAME: self._token}, cols, rows)
        except BaseException:                                                # it did not start
            self.alive = False                                               # nothing runs
            self.news.set()                                                  # and nobody waits for a word of it
            raise                                                            # the caller says why
        self._log.event("held.open", session=self.key, pid=self.pid, cols=cols, rows=rows)  # never its line

    @property
    def pid(self) -> int | None:
        """Its program's, while it runs."""
        return getattr(self._pty, "pid", None) if self.alive else None       # a made-up pty has none

    @property
    def size(self) -> tuple[int, int]:
        """The columns and rows that its page has, or had last; none before it was started."""
        return self._sizes.size                                              # the program has them too, or soon will

    @property
    def unsent(self) -> bool:
        """Something a person typed in it waits to be sent."""
        return self._typed.waiting                                           # known by its kind alone

    @property
    def stirred(self) -> bool:
        """A menu of the program's own may stand open since the person's last key."""
        return self._typed.stirred

    @property
    def steers(self) -> int:
        """How many lines that may have opened one were entered since its program began to work; 0: none; -1: not known."""
        return self._typed.steers

    @property
    def sent(self) -> bool:
        """A person has sent something in it since it was opened: a line, or the message that it was started with."""
        return self.prompted or self._typed.sent                             # whatever has become of it

    @property
    def doing(self) -> status.Record | None:
        """What its program says now that it does, also when no row says it yet; None while it says nothing. One that
        has ended says no more that it works or waits."""
        return status.most_urgent(self.records)

    @property
    def shown(self) -> bool:
        """A page shows it now."""
        return self._page is not None                                        # the pane is on it

    # ---- what the pane asks of a pty ------------------------------------------------------------------------------
    def on_output(self, callback: Callable[[bytes], None]) -> None:
        """Its bytes from now on, to the pane: one at a time, the last one that asked."""
        self._page = callback                                                # until `close`

    def on_exit(self, callback: Callable[[int | None], None]) -> None:
        """Told once its program has ended by itself."""
        self._told_end = callback                                            # until `close`

    def show(self, cols: int, rows: int) -> None:
        """The pane shows it from now on, at this size: the page, just cleared, is put in the state the program is in,
        and the program is made to draw its screen."""
        self._use()                                                          # the last one used
        self.words = None                                                    # they are read there from here on
        again = switches.replay(self.modes)                                  # the other screen, the mouse, the paste …
        if again and self._page is not None:                                 # something is not as in a new terminal
            self._page(again)                                                # before anything the program draws
        self.repaint(*((cols, rows) if self.can_be(cols, rows) else self.size))  # a hidden box has none: the last one

    def repaint(self, cols: int, rows: int) -> None:
        """The page has this size and an empty screen, or one with pieces missing: a whole one is to reach it."""
        self._sizes.repaint(cols, rows)

    def resize(self, cols: int, rows: int) -> None:
        """The page's size, from now on. One that no terminal has, as a hidden box gives, changes nothing."""
        if self.can_be(cols, rows):                                          # a size
            self._sizes.resize(cols, rows)                                   # kept when the page goes

    def feed_pty(self, data: bytes) -> None:
        """What a person typed, unchanged. `PtyClosed` when the program has ended."""
        self._pty.feed_pty(data)                                             # refused first: nothing was typed then
        self._use()                                                          # they have to do with it now
        if self.said is None or self.said.state != status.BLOCKED:           # an answer to its question is no text of
            works = self.doing is not None and self.doing.state == status.WORKING  # theirs, and its Enter sends none
            waited, self._typed = self.unsent, after(self._typed, data, works)
            if self.unsent != waited:                                        # closing the app would throw it away, or no more
                self._changed()                                              # who asks about that is told

    def press(self, text: str) -> None:
        """What a stop types in it (`usecases/held_stop`), and nobody else does: no words of a person's."""
        try:
            self._pty.feed_pty(text.encode())
        except PtyClosed:                                                    # its program has ended meanwhile
            pass                                                             # who presses sees that it has

    def type_line(self, keys: str) -> None:
        """A line of HAIDES's own in one write, with its Enter, or on Windows without it and then the keys that send it
        (`usecases/typing_rule`, and nobody else does). `PtyClosed` when the program has ended."""
        self._pty.feed_pty(keys.encode())
        self._use()

    async def close(self) -> int | None:
        """The pane lets go: no page shows it, and it runs on, read and answered as before. None: it has not ended."""
        self._page, self._told_end = None, None                              # nobody draws it
        self._sizes.let_go()                                                 # and no screen is waited for
        self._use()                                                          # it was in use until now
        return self.code                                                     # of a program that ended before

    # ---- its end --------------------------------------------------------------------------------------------------
    async def hang_up(self) -> int | None:
        """End the view as a closed window does, and never by a signal: what the CLI's server runs goes on. Its code;
        None when the program has not ended yet."""
        self._sizes.end()
        self._take()                                                         # its last word, however short it stood
        self.hung = True                                                     # which stands from here on
        return await self._pty.hang_up()                                     # it is told of the end as of any other

    def settle(self) -> None:
        """What the program said last is told now: it has stood long enough, or nobody will wait for more."""
        if self._take():                                                     # the row is another
            self._use()
            self._changed()

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _read(self, data: bytes) -> None:
        """What the program wrote. Its questions are answered before anything else is done with the bytes: some wait a
        quarter of a second and no longer, and take what comes later for typed keys. Then the page draws them, as they
        are. A fault in the reading ends the reading and nothing else: the session goes on, and says only «open»."""
        before, name = (self.said, self.named, self.resumes.kept, self.deaf), (self.name, self.left, self.begun)
        if self.words is not None:
            self.words.read(data)
        try:
            if not self.deaf:                                                # as long as it works
                self._hear(data)                                             # answered, then kept
                self._weigh()                                                # and told, now or in a moment
                self._sizes.read(data)                                       # last: a size may follow at once
        except Exception as error:                                           # any: never the program's bytes in it
            self.deaf, self.records = True, status.Records()                 # a state nobody follows is not shown
            self._take()
            self._sizes.unread()                                             # a page is given its screen all the same
            self._log.event("held.deaf", session=self.key, error=type(error).__name__)  # its kind alone
        if self._page is not None:                                           # someone shows it
            self._page(data)                                                 # unchanged
        another = (self.said, self.named, self.resumes.kept, self.deaf) != before
        if another:
            self._use()                                                      # it did something
            self.news.set()                                                  # its first word, for who waits
        if another or (self.name, self.left, self.begun) != name:            # the row is another
            self._changed()                                                  # the rows are read again

    def _hear(self, data: bytes) -> None:
        """One read: the answers in one piece, at once; then what the program said of itself."""
        found, self._cut = read(self._cut, data)                             # whole sequences; one cut waits
        self._answer(found)                                                  # nothing before this
        self._entitle(found)                                                 # what it shows, and what it switched
        self._follow(found)                                                  # what it does
        said = resume.apply(self.resumes, found, self._token, self._clock.now(), self._windows)  # its way back
        self.resumes = said if said is self.resumes else self._own(said)     # looked at when there is something new

    def _entitle(self, found: list[Sequence]) -> None:
        """The name of the session it shows, after each word of its own: one read can hold a name, none, and the same
        again. Where one goes a person has begun another session there, or gone to an older one, a copy, or back. One
        that has begun works before it has a name; any other has its name first (Codex 0.179.0, `agy` 1.6.2)."""
        records = self.records                                               # as they were before this read
        for part, reports in _by_word(found):
            title, self.modes = self.modes.title, switches.apply(self.modes, part)  # what it switched
            records, name = status.apply(records, part), self.name
            said = status.most_urgent(records)
            if self._name_in is not None:                                    # ten times a second, where a sign turns
                name = self._name_in(one_line(self.modes.title)) if self.modes.title != title else name
            elif said is not None:                                           # a part of it may have a name of its own
                name = one_line(next((one for one in records.kept if not one.id), said).title or "")  # made safe first
            if self.name and not name:
                self.left, self.begun = self.left + 1, False
            self.name = name                                                 # it stays the same while the sign turns
            if self.left and not name and reports and said is not None and said.state == status.WORKING:
                self.begun = True                                            # on the first words of a new one

    def _follow(self, found: list[Sequence]) -> None:
        """What it does now, and by which ids it names that. Some name a session only while it works: the name stands
        until there is another. Where a whole turn comes in one read, on a computer that had no time to read before,
        it is the one from its beginning."""
        names = lambda records: tuple(part.id for part in records.kept if part.id)
        said, self.records = self.records, status.apply(self.records, found)
        self._typed = self._begun(said, found)
        named = names(self.records)
        for one in () if named or names(said) else found:                    # neither before nor after: in between?
            said = status.apply(said, (one,))
            if named := names(said):                                         # the one that was at work there
                break
        self.named = named or self.named

    def _begun(self, records: status.Records, found: list[Sequence]) -> Typed:
        """What is known of the person's line after this read: a turn may begin and end in it."""
        typed, was = self._typed, status.most_urgent(records)                # what it did until now
        for one in found:
            records = status.apply(records, (one,))
            now = status.most_urgent(records)
            if now is not None and now.state == status.WORKING:
                anew = was is None or was.state not in (status.WORKING, status.BLOCKED)
                typed, self.works = begun(typed, anew), self.works + anew
            was = now
        return begun(typed, False) if was is not None and was.state == status.WORKING else typed  # it goes on

    def _own(self, said: resume.Resumes) -> resume.Resumes:
        """What the terminal's own program says of itself, and nobody else: a command it runs has the token too. Where
        that program is a small script and says nothing, the one it started stands in its place."""
        own = getattr(self._pty, "pid", None)                                # also of one that has just ended
        speaks = any(one.pid == own for one in said.kept)                    # it needs nobody in its place
        for one in said.kept:
            if one.pid != own and (speaks or not self._pty.is_child(one.pid)):  # a command, or gone
                said = resume.gone(said, one.pid)
        return said

    def _weigh(self) -> None:
        """What a row says of it from now on: what most wants to be seen of all it says, unless that has to stand first
        (`model/held/stands`)."""
        seconds = stands_for(self.said, status.most_urgent(self.records))
        if not seconds:                                                      # work, a question, a failure
            self._take()
        elif seconds != self._stands:                                        # from its first word of this kind on
            self._stand(seconds)

    def _stand(self, seconds: float) -> None:
        """Its last word is told after so many seconds; 0: nothing waits any more. What waited before does not."""
        if self._wait is not None:
            self._wait.cancel()
        self._stands = seconds
        self._wait = self._clock.call_later(seconds, self.settle) if seconds else None

    def _take(self) -> bool:
        """What it says last is its word, and nothing is waited for; once the app has ended it, the word from before
        that stays. Whether it is another one."""
        self._stand(0)                                                       # another word came, or the time is over
        if self.hung:                                                        # what it said of a session that goes on
            return False
        before, self.said = self.said, status.most_urgent(self.records)      # the one that most wants to be seen
        self.spoken = self.spoken or self.said is not None                   # from the first word that a row says
        return self.said != before

    def _answer(self, found: list[Sequence]) -> None:
        """The answers to one read, as one write. But for a stop the app writes nothing else of its own to a program."""
        said = answers(found, self._palette())                               # empty for nearly every read
        if not said:                                                         # nothing asked
            return
        try:
            self._pty.feed_pty(said)                                         # in one piece
        except PtyClosed:                                                    # it asked, and ended
            pass                                                             # nobody is there to hear

    def _ended(self, code: int | None) -> None:
        """Its program ended: what only a running one can say goes with it."""
        self.alive, self.code = False, code                                  # over
        self._sizes.end()                                                    # no size reaches it any more
        self.news.set()                                                      # nobody waits for a word of it any more
        self.over.set()                                                      # another one may be started on its session
        self.records = status.ended(self.records)                            # not working, waiting for nothing
        self._take()                                                         # it says nothing else any more
        self._log.event("held.exit", session=self.key, code=code)            # how
        told = self._told_end                                                # the pane may let go when it hears it
        if told is not None:                                                 # a page shows it
            told(code)
        self._changed()                                                      # its row is another

    def _use(self) -> None:
        """Something happened to it: it has not been at rest until now."""
        self.used = self._clock.monotonic()                                  # by the clock that never goes back

    @staticmethod
    def can_be(cols: int, rows: int) -> bool:
        """Whether a terminal can have this size."""
        return MIN_SIZE <= cols <= MAX_SIZE and MIN_SIZE <= rows <= MAX_SIZE  # a box that is not laid out has none


def _by_word(found: list[Sequence]) -> Iterator[tuple[list[Sequence], bool]]:
    """What was read, in parts that each end with a title or a state, and whether it is a state; the rest at the end."""
    start = 0                                                                # of the part
    for end, one in enumerate(found, 1):
        reports = one.kind == OSC and one.body.startswith(_STATES)
        if reports or one.kind == OSC and one.body.startswith(_TITLES):
            yield found[start:end], reports
            start = end
    if found[start:]:                                                        # nearly always: colours, the cursor
        yield found[start:], False
