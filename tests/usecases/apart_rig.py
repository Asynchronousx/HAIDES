"""What the tests of sessions in windows of their own share: the app's rig with a window process that is a list, a page
of such a window, and a watch on every terminal: one session is never attached twice."""
from __future__ import annotations

from pathlib import Path                                                     # the test's folder

from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.held_view import HeldView                                  # a terminal the app keeps open
from tests.fakes.parent_link import FakeParentLink                           # the window's process, a list
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two sessions that run


class AttachedOnce(FakePty):
    """A terminal that refuses to open on a session that another one is still open on."""

    def __init__(self, all_of_them: "list[FakePty]"):
        """Beside every other of the app's."""
        super().__init__()                                                   # as ever
        self._all = all_of_them                                              # every one made

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Opened only where no other one is on the same session."""
        others = [one.opened.argv for one in self._all if one is not self and one.opened and not one.closed]
        assert "attach" not in argv or tuple(argv) not in others, f"attached twice: {argv}"  # the one rule
        await super().open(argv, cwd, env, cols, rows)


class ApartRig(Rig):
    """The app with two sessions of Claude Code, and somebody who makes windows."""

    def __init__(self, root: Path, entries: "list[dict] | None" = None, **more):
        """Built, not started."""
        super().__init__(root, [entry(A), entry(B)] if entries is None else entries, parent=FakeParentLink(), **more)
        self.parent, self.apart = self.adapters.parent, self.backend.apart   # who makes the windows; who is out

    def _new_pty(self) -> FakePty:
        """One that is never the second on a session."""
        self.ptys.append(one := AttachedOnce(self.ptys))                     # in order
        return one

    async def begin(self) -> "ApartRig":
        """The first read, the main window's page there, the first session in the pane."""
        await self.sessions.poll_once()                                      # the rows
        self.page, self.sink = self.join()                                   # the main window
        await do(self, "select", session=A, open=True)                       # attached at once
        return self


async def do(rig: Rig, name: str, **args) -> object:
    """A command of the main window's page, which must work."""
    answer = await rig.table.call(name, args, PAGE_CALLER)
    assert answer["ok"] is True, (name, args, answer)                        # said why
    return answer["result"]


async def refused(rig: Rig, name: str, **args) -> str:
    """The words a command is refused in."""
    answer = await rig.table.call(name, args, PAGE_CALLER)
    assert answer["ok"] is False, (name, args, answer)                       # it must be
    return answer["error"]


class Window:
    """A page in the window `id`: what it was sent, what it types."""

    def __init__(self, rig: Rig, id: str, size: "tuple[int, int]" = (90, 30), front: bool = True):
        """Its socket opened, its size told, shown, with the keyboard in its terminal."""
        self.pane, self.sink = rig.backend.apart.pane(rig.backend.apart.key_of(id)), Sink()  # its pane alone
        self.page = self.pane.join(self.sink)                                # its number
        self.sink.attach(self.pane, self.page)                               # acknowledges from now on
        self.pane.resize(self.page, *size)                                   # its grid
        for report, value in (("visible", True), ("on_screen", True), ("front", front), ("input", True)):
            self.pane.report(self.page, report, value)                       # as a page does

    def types(self, data: bytes) -> None:
        """The person types there."""
        self.pane.send_input(self.page, data)

    async def shut(self) -> None:
        """Its socket closes."""
        await self.pane.leave(self.page)

    def got(self) -> bytes:
        """Every byte it was given."""
        return b"".join(self.sink.out)


def entry_of(rig: Rig, key: str) -> "dict | None":
    """What the pages are told of the session `key`'s own window; None: it has none."""
    return next((one for one in rig.hub.state().get("apart", []) if one["key"] == key), None)


def card(rig: Rig) -> "str | None":
    """The card in the main window's pane, by its kind."""
    return (rig.hub.state()["terminal"]["card"] or {}).get("kind")


def one_page_each(monkeypatch) -> None:
    """A terminal that the app keeps open is never given to a second pane before the first let go."""
    real = HeldView.on_output                                                # the pane's

    def on_output(self, callback):
        """As ever, unless a page shows it."""
        assert not self.shown, "shown twice"                                 # the one rule
        real(self, callback)
    monkeypatch.setattr(HeldView, "on_output", on_output)
