"""The steps that a system's story takes for the number on the app's icon, for a session's own window and for one that leads
the others (`count.py`, `apart.py` and `lead.py` in `tests/native/`), taken here in the app from source, over the made-up
coding CLIs of those runs. The hands are made up: a press of theirs is one in Chrome, a window is a page, and what it is called, that it
closes and what the icon says are the backend's own lines to the program that started it. So a change of the page, of
those lines or of the made-up programs is seen here, and what a run on a rented machine says is that system's."""
import asyncio                                                               # the browser, the app
import contextlib                                                            # what is cancelled at the end
import json                                                                  # the backend's lines
import shlex                                                                 # a path in a line of the shell
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the source
from types import SimpleNamespace                                            # who stands at that window

import pytest                                                                # the `browser` marker

from tests.desktop_rig import never_left                                     # the app ends whatever happens
from tests.e2e.person import AutoPerson                                      # a person at a page
from tests.e2e.row_drag_page import Hand                                     # the browser's own mouse
from tests.e2e.switcher_page import chord                                    # the box between the sessions
from tests.e2e.test_closing_page import with_window                          # a page that has a window around it
from tests.e2e.test_packaged_steps import person_here                        # the person, their programs
from tests.native import added, apart                                        # under test
from tests.shell_rig import ended_by_eof, next_address, started              # a window's backend

TREE = Path(__file__).resolve().parents[2]                                   # the app from source
pytestmark = pytest.mark.browser                                             # only where a browser is asked for
# A window on a screen, as large as its page:
PLACE = "(() => { for (const side of ['screenX', 'screenY']) Object.defineProperty(window, side, { get: () => 0 }); " \
        "Object.defineProperty(window, 'outerWidth', { get: () => innerWidth }); " \
        "Object.defineProperty(window, 'outerHeight', { get: () => innerHeight }); " \
        "Object.defineProperty(window, 'screen', { get: () => ({ width: 1920, height: 1080 }) }); return 1; })()"


class Desk:
    """The hands of a system, over Chrome and the backend's lines; each is called in a thread, as there."""

    def __init__(self, who, app):
        """Nothing was said yet."""
        self.who, self.app, self.loop, self.own = who, app, asyncio.get_running_loop(), None  # an own page
        self.out, self.waiting, self.at = [], 0, None                        # the windows; the icon; the page last pressed

    def _on(self, act):
        """What the browser does, from the hands' thread."""
        return asyncio.run_coroutine_threadsafe(act, self.loop).result(30)   # bounded

    async def heard(self) -> None:
        """The backend's lines, as the window's program reads them."""
        while raw := await self.app.stdout.readline():                       # until it ends
            word, _, rest = raw.decode().partition(" ")                      # which kind
            if word == "APART":                                              # every window there is to be
                self.out = json.loads(rest)                                  # id, title, size
            elif word == "NEED_YOU":                                         # for the icon
                self.waiting = int(rest)                                     # so many

    # ---- what a system tells ----
    def icon_says(self, _picture) -> str:
        """The number, as the backend gave it."""
        return str(self.waiting or "")                                       # none at zero

    def called(self, title: str):
        """The window of that name, by the backend's word."""
        return next((one for one in self.out if one["title"] == title), None)  # as the shell makes them

    def windows(self) -> list:
        """All of them."""
        return self.out                                                      # said when one is missed

    def corner(self, _window) -> None:
        """The page knows it."""

    def bring(self, _window) -> None:
        """Always in front."""

    # ---- the hands ----
    def click(self, x: float, y: float) -> None:
        """A press in the page that is on top."""
        self.at = self.own or self.who.page                                  # an own window stands over the main one
        self._on(self.at.page.mouse(x, y))                                   # both begin at the screen's corner

    def type(self, text: str) -> None:
        """Keys to the page last pressed."""
        self._on(self.at.type(text, page=self.at.page))                      # one by one

    def press(self, key: str) -> None:
        """A named key to it."""
        self._on(self.at.key({"enter": "Enter"}[key], page=self.at.page))    # the only one used

    def switch(self) -> None:
        """The chord as the page receives it; Chrome keeps the real one for its own tabs."""
        self.at = self.who.page                                              # the next key is for this page
        self._on(chord(self.at.page))

    def carry(self, start, end, held) -> None:
        """The browser's mouse from `start` towards `end`, as far as the page goes: beyond it Chrome answers no event."""
        hand = Hand(self.who.page.page)                                      # on the main page
        self._on(hand.move(*start, 2)), self._on(hand.press())               # onto it, pressed
        self._on(hand.move(min(end[0], 1200), end[1], 20)), held(), self._on(hand.let_go())       # carried, looked at, let go

    def close_pressed(self, title: str) -> None:
        """Its person closes that window: what the shell says then."""
        self.app.stdin.write(f"hide {json.dumps(self.called(title)['id'])}\n".encode())  # one line

    close_by_key = close_pressed                                             # the shell says the same


async def page_of(who, tmp_path) -> AutoPerson:
    """A person at the page of the session that is out, as its window would load it."""
    own = AutoPerson("", tmp_path / "evidence", tmp_path / "none")           # no browser of its own
    href = await who.page.page.eval("location.href")                         # the main page's address
    own.chrome = who.page.chrome                                             # the same browser
    own.page = await own.chrome.new_page(f"{href}?apart={who.desk.out[0]['id']}")  # the shell's own address
    assert await own.wait_ready()                                            # drawn
    await own.page.eval(PLACE)                                               # at the screen's corner

    async def stop() -> None:
        """That window has gone."""
        await own.chrome.close_page(own.page)                                # its page with it
        who.desk.own = None                                                  # the main one is on top
    own.stop, who.desk.own = stop, own                                       # on top from now on
    return own                                                               # there


def test_the_icons_number_and_a_sessions_own_window_by_the_packaged_apps_own_steps(tmp_path, monkeypatch):
    # Catches: a control of an own window, of the row's menu or of the history renamed or moved; a session that comes
    # back from the history without its words, or under another name; a number that stays when nobody waits;
    # a setting or a sign that moved; a round that a session's own shell cannot do.
    async def told(who) -> None:
        """One life of the app with one window: the part of `lab_packaged.py --added`."""
        app = await started(who.env, "-m", "ade", "--shell")                 # as a window starts it
        who.page = AutoPerson(await next_address(app.stdout), tmp_path / "evidence", tmp_path / "profile")  # its page
        who.desk, who.both, who.pictures = Desk(who, app), who.page.shot, tmp_path  # what a system's person has
        who.window, who.seen = lambda: SimpleNamespace(), lambda _name: None  # the main window; no screen
        monkeypatch.setattr(apart, "page_of", lambda one: page_of(one, tmp_path))  # no debugging port
        hears = asyncio.create_task(who.desk.heard())                        # from now on

        async def opens() -> None:
            """The page, in a window on a screen."""
            await who.page.start()                                           # Chrome
            assert await who.page.wait_ready()                               # drawn
            await with_window(who.page), await who.page.page.eval(PLACE)     # it can open others
        try:
            await added.alone(who, opens)                                    # every step
        finally:
            await who.page.stop(), hears.cancel()                            # Chrome; the lines
            with contextlib.suppress(asyncio.CancelledError):                # as asked
                await hears                                                  # over
            code, _out, err = await ended_by_eof(app)                        # the backend's end
            await never_left(app)                                            # whatever happened
        assert (code, err) == (0, "")                                        # whole
    with person_here(tmp_path, monkeypatch) as who:                          # the made-up programs
        client = who.world.other.parent / "haides"                           # what the packaged app gives its sessions
        client.write_text(f"#!/bin/sh\nPYTHONPATH={shlex.quote(str(TREE))} exec {shlex.quote(sys.executable)} -m ade \"$@\"\n")
        client.chmod(0o755)                                                  # a command
        asyncio.run(told(who))                                               # each step that fails is said
    assert who.story.whole and len(who.story.rows) == 21, who.story.rows     # one to begin, 3 for the icon, 5 windows, 6 to lead, 4 to move, 2 looks
    facts = dict(who.story.facts)                                            # what was found
    assert [facts[f"the app's icon, with {n} waiting"] for n in (2, 1, 0)] == ["2", "1", "nothing"]  # as the backend counts
