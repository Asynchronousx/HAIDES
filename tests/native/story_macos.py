"""What a person does with the app on the second host, in order, and what they see at each step: the disk image opened,
the app put among the others, opened from there; a session started in its window and answered, by the page's own controls
and by the system's keyboard; one of another coding CLI beside it; the menu, whose entries give a field its keys; the
window closed by its red button while the app stays in the Dock, and opened again from there; the app ended by its menu's
key, opened once more, the sessions still there. Each step ends with a picture of the whole screen and one of the page; one
that fails, with a picture of the screen."""
from __future__ import annotations

import asyncio                                                               # the page is driven beside the system
import contextlib                                                            # a process that has just gone
import json                                                                  # the client's answers
import os                                                                    # a process's end
import subprocess                                                            # the system's way to open an app; its client
import sys                                                                   # this interpreter
import time                                                                  # the bounds
from dataclasses import dataclass                                            # where the app lies
from pathlib import Path                                                     # files

from tests.native import added, announced, apart, begins, closing, desk_macos, looks, other_cli, steps  # its hands, its eyes
from tests.native.desk_macos import told                                     # one of the system's programs
from tests.native.said import NotSo, Story                                   # what a step says
from tests.native.window_page import SWITCH, InWindow                        # the page in the window
from tests.native.world import World                                         # the person's things

PORT = 9333                                                                  # the page's, at the starts that are driven
LINE, SECOND, PASTED = "how are you", "and by this keyboard", "words from another app"  # said in the session
BAR = ("(() => { const o = navigator.windowControlsOverlay, r = o.getTitlebarAreaRect(); "
       "const m = document.querySelector('.tb-brand svg'); "
       "return { shown: o.visible, left: r.x, height: r.height, width: innerWidth, "
       "mark: m ? Math.round(m.getBoundingClientRect().left) : null }; })()")  # where the page's part of the bar begins
APPLICATIONS = Path("/Applications")                                         # where a person puts an app
ROOT = Path(__file__).resolve().parents[2]                                   # the checkout, which has a `haides` of its own
DRAWN_S = 0.6                                                                # a push is drawn, and the screen shows it
GONE_S = 20.0                                                                # all of the app has ended, once it is quit


@dataclass(frozen=True)
class Place:
    """The app as it lies on this machine."""
    app: Path                                                                # the bundle
    name: str                                                                # as the system names it
    client: Path                                                             # the backend's program, which is the client too
    word: str                                                                # what a session types to ask it

    @classmethod
    def of(cls, app: Path, product: dict) -> "Place":
        """The app in the bundle `app`."""
        return cls(app, product["name"], app / "Contents" / "Resources" / "backend" / "ade", product["slug"])  # as built


class Person:
    """One person at this machine, the app at one place."""

    def __init__(self, story: Story, place: Place, world: World, pictures: Path):
        """Nothing is started."""
        self.story, self.place, self.world, self.pictures = story, place, world, pictures  # what it works with
        self.desk, self.page, self.number = desk_macos.Desk(place.name), None, 0  # no page yet, no picture
        self.key, self.other, self.alone = "", "", ""                        # its sessions: Claude Code's, two of other CLIs
        self.stood: "list[tuple[str, tuple | str]]" = []                     # where the window stood, moment by moment
        story.looks = lambda: self.seen("failed")                            # what is there when a step fails

    # ---- what is seen -------------------------------------------------------------------------------------------
    def seen(self, name: str) -> None:
        """The whole screen, as the next picture; that it may not be taken is said once and stops nothing."""
        self.number += 1                                                     # in order
        try:
            self.desk.picture(self.pictures / f"{self.number:02d}-{name}-screen.png")  # the system's own drawing
        except OSError as error:                                             # this machine does not allow it
            self.story.fact(f"no picture of the screen at «{name}»", str(error))  # said

    async def both(self, name: str) -> None:
        """The whole screen, and the page as the window draws it."""
        await asyncio.sleep(DRAWN_S)                                         # what was done last is on it
        self.seen(name), self.stands(name)                                   # the screen first: nothing has moved
        (self.pictures / f"{self.number:02d}-{name}-page.png").write_bytes(await self.page.page.screenshot())  # the page

    def stands(self, moment: str) -> None:
        """Where the window stands at this moment, as the system tells it."""
        try:
            self.stood.append((moment, self.desk.box()))                     # left, top, width, height
        except (OSError, ValueError) as error:                               # it may not be asked now
            self.stood.append((moment, str(error)[:80]))                     # its words

    # ---- the app's life -----------------------------------------------------------------------------------------
    def running(self) -> "list[desk_macos.Process]":
        """The app's processes."""
        return self.desk.processes(self.place.app)                           # by where their program lies

    def opened(self, *words: str) -> None:
        """The app opened as the system opens it, from Finder or the Dock."""
        said = told("open", "-a", str(self.place.app), *(["--args", *words] if words else []))  # its own way
        if said:                                                             # it complains
            raise NotSo(said)                                                # its words

    def window(self, bound_s: float = 60.0) -> "tuple[int, int, int, int]":
        """Where the app's window stands, once it is drawn."""
        end, why = time.monotonic() + bound_s, ""                            # bounded
        while time.monotonic() < end:                                        # until then
            try:
                return self.desk.box()                                       # there
            except (OSError, ValueError) as error:                           # none yet, or not allowed to ask
                why = str(error)                                             # its words
            time.sleep(0.4)                                                  # a pause
        raise NotSo(f"no window of the app: {why}")                          # said

    def all_gone(self) -> float:
        """Wait until nothing of the app runs; how long that took."""
        begun = time.monotonic()                                             # from here
        while left := self.running():                                        # still there
            if time.monotonic() - begun > GONE_S:                            # too long
                raise NotSo(f"still running: {left}")                        # by name
            time.sleep(0.2)                                                  # a pause
        return round(time.monotonic() - begun, 1)                            # said

    def client(self, *words: str) -> dict:
        """What the packaged client says to a command, asked from the person's checkout."""
        ran = subprocess.run([str(self.place.client), *words], cwd=self.world.folder, capture_output=True, text=True,
                             encoding="utf-8", stdin=subprocess.DEVNULL, timeout=60)  # as a script asks it
        return {"code": ran.returncode, "out": ran.stdout.strip(), "err": ran.stderr.strip()}  # whole


async def ready(person: Person) -> None:
    """The page of the window that is there, once it is ready."""
    person.page = InWindow(PORT, person.pictures)                            # its page
    await person.page.start()                                                # loaded
    if not await person.page.wait_ready(60.0):                               # no first state
        raise NotSo(f"the page is not ready: {await person.page.page.eval('document.body.innerText')}")  # what it says


async def lived(person: Person) -> None:
    """All of the app's lives, on one loop: the page goes on from the first to the second."""
    await used(person)                                                       # the first
    if person.key:                                                           # its page is there, with a session in it
        await asked(person)                                                  # what else it can do
        await other_cli.lived(person)                                        # another CLI beside it
        with person.story.step("the window has kept its place and its size"):  # nobody has moved it
            place_kept(person)                                               # moment by moment
    with person.story.step("the menu has what a person looks for"):          # its keys work through it
        menu_looked_at(person)                                               # asked of the system
    if person.key:                                                           # there is something to work with
        await added.lived(person), await begins.asks(person), await looks.light_next(person)  # a start that asks
        await closed_and_opened(person)                                      # two more
        await asks(person)                                                   # and three with something to lose


async def used(person: Person) -> None:
    """The first life of the app."""
    story, there = person.story, False                                       # what is said; a window
    with story.step("the app is opened and its page is ready"):              # everything after it needs this
        person.opened(f"{SWITCH}{PORT}")                                     # the switch is for these checks alone
        await ready(person)                                                  # loaded
        await person.both("ready")                                           # as a person sees it
        newer = await announced.looked_for(person.page, person.world.feed, person.world.release)  # as it was built
        story.fact("asked about a newer version", newer)                     # what, of the test's own feed
        there = True                                                         # to be used
    if not there:                                                            # nothing to look at
        return                                                               # said above
    with story.step("a session is started by the page's own form and answered"):  # attached, drawn
        person.key = await steps.session_started(person.page, person.world.folder)  # its row's
        await person.both("session")                                         # its first words
        await steps.line_answered(person.page, LINE)                         # typed in the page
        person.stands("a line typed in the page")                            # as the window was opened
        await steps.list_shown(person.page, lambda: person.desk.press("q", "ctrl"))  # by the real keyboard
        await person.both("whole-window")                                    # with the list beside it
    with story.step("the change in the folder is read with this system's git"):  # the file, the line
        story.fact("the Diff tab", await steps.change_read(person.page))     # what it says
    with story.step("the bar leaves the system's three buttons clear"):      # none is drawn by the page
        await bar_looked_at(person)                                          # their places, the mark's
    with story.step("the full screen by the menu's key, and back"):          # Control, Command and F
        await whole_screen_seen(person)                                      # the buttons away, and there again
    with story.step("a line typed with the system's own keyboard is answered"):  # the same, from outside
        await typed_by_the_system(person)                                    # by the real mouse and keys
        await person.both("answered")                                        # both lines


async def asked(person: Person) -> None:
    """The app's Shell tab, a field's keys, its folder, its client, and the client of a checkout beside it."""
    story, word = person.story, person.place.word                            # what is said; `haides`
    with story.step("the Shell tab runs this person's shell, which finds the client by its name"):  # `haides` there
        said = await steps.shell_says(person.page, f"command -v {word}; {word} --stop")  # typed
        story.fact("the shell", said)                                        # its screen
        if "not in the packaged app" not in said:                            # another answer than the client's own
            raise NotSo(f"the client is not found by its name: {said}")      # said
    with story.step("the menu gives a field its keys: select all, copy, paste"):  # through the system's clipboard
        await copied_and_pasted(person)                                      # as every app there does
    with story.step("the backend stands in the app's own folder"):           # not where the app was opened from
        folders_looked_at(person)                                            # each process
    with story.step("the packaged client answers, and says why it does not stop a window's app"):  # as a script asks
        story.fact("haides state", {**(state := person.client("state")), "out": state["out"][:200]})  # its first words
        story.fact("haides --stop", person.client("--stop"))                 # its refusal
        if state["code"] or not json.loads(state["out"])["ok"]:              # no answer
            raise NotSo(state["err"] or state["out"][:300])                  # said
    with story.step("a run from source is told that the backend is the app's, and the app goes on"):  # a person may have both
        ran = subprocess.run([sys.executable, "-m", "ade", "--stop"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        story.fact("haides --stop of a checkout", {"code": ran.returncode, "says": (ran.stderr or ran.stdout).strip()})  # its words
        if ran.returncode != 1 or "quit the app to end it" not in ran.stderr or person.client("state")["code"]:  # ended, or
            raise NotSo(ran.stderr or ran.stdout or "the app does not answer any more")  # called somebody else's


async def bar_looked_at(person: Person) -> None:
    """Where the system's buttons are, and where the page's part of the bar begins."""
    area, box = await person.page.page.eval(BAR), person.window()            # in the page; on the screen
    person.story.fact("the bar", {**area, "the window": box})                # said
    person.story.fact("the system's buttons", person.desk.buttons())         # close, minimise, the full screen
    if not area["shown"] or area["left"] < 50 or area["mark"] is None or area["mark"] < area["left"]:  # over them
        raise NotSo(f"the page's bar does not leave the buttons clear: {area}")  # said


def place_kept(person: Person) -> None:
    """The window stood where it was opened, whatever was typed in it: the system, too, moves and sizes a window, by keys
    and by entries that it puts in the app's own menu."""
    person.story.fact("where the window stood", person.stood)                # every moment
    places = {where for moment, where in person.stood if moment != "full-screen"}  # there it is meant to be another
    if len(places) != 1:                                                     # moved, sized, or not told
        raise NotSo(f"the window stood at {len(places)} places: {person.stood}")  # when it began


async def whole_screen_seen(person: Person) -> None:
    """The window over the whole screen, where the system takes its buttons away, and as it was before."""
    ways = (("Control, Command and F", lambda: person.desk.press("f", "cmd", "ctrl")),  # the key of every version
            ("the menu's entry", lambda: person.desk.choose("Window", "Toggle Full Screen")))  # which may name another
    found = await steps.whole_screen(person.page, ways, BAR, lambda: person.both("full-screen"))  # by either
    person.story.fact("the bar and the full screen", found)                  # three answers
    if found["after"] != found["before"] or not (found["in full screen"]["mark"] or 0) > 0:  # not given back, or no bar
        raise NotSo(f"the bar and the full screen: {found}")                 # said


async def typed_by_the_system(person: Person) -> None:
    """A press of the real mouse in the terminal, a line by the real keyboard, its answer."""
    await into_the_terminal(person)                                          # pressed
    person.desk.type(SECOND), person.desk.press("enter")                     # typed and sent
    await steps.reply_read(person.page, SECOND)                              # answered


async def into_the_terminal(person: Person) -> None:
    """A press of the real mouse in the middle of the terminal: the keys are the session's."""
    x, y = await steps.middle(person.page, "#term")                          # in the page
    left, top = await steps.corner(person.page)                              # on the screen
    person.desk.click(left + x, top + y)                                     # pressed


async def copied_and_pasted(person: Person) -> None:
    """A field's text taken by Command with A and C, and words of another app put in the session by Command with V."""
    await person.page.key("q", 2)                                            # Control and q: to the list
    await person.page.page.type_text("n")                                    # a new session's form
    await steps.pressed(person.page, steps.FIRST)                            # its first words
    person.desk.type(LINE), person.desk.press("a", "cmd"), person.desk.press("c", "cmd")  # typed, taken
    taken = told("pbpaste")                                                  # what the system has now
    await person.page.key("Escape")                                          # the form closed: the keys are the list's
                                                                             # again, which had them before it
    await into_the_terminal(person)                                          # as a person puts them in the session
    subprocess.run(["pbcopy"], input=PASTED, text=True, check=True)          # another app's words
    person.desk.press("v", "cmd"), person.desk.press("enter")                # put there, and sent
    person.story.fact("taken from a field", taken)                           # said
    await steps.reply_read(person.page, PASTED)                              # answered
    if taken != LINE:                                                        # the field gave something else, or nothing
        raise NotSo(f"Command with C took {taken!r}")                        # said


def folders_looked_at(person: Person) -> None:
    """The folder each process of the app stands in."""
    rows = {f"{one.pid} {one.line.partition('--type=')[2].partition(' ')[0] or one.line.rpartition('/')[2][:40]}":
            person.desk.folder_of(one.pid) for one in person.running()}      # process → its folder
    person.story.fact("where each process stands", rows)                     # all of them
    wanted = person.world.home / "Library" / "Application Support" / "haides"  # the app's own
    backend = [where for name, where in rows.items() if "--shell" in name or name.split(" ", 1)[1].startswith("ade")]  # its
    if not backend or any(where != str(wanted) for where in backend):        # another folder
        raise NotSo(f"the backend does not stand in the app's own folder {wanted}: {backend}")  # said


async def closed_and_opened(person: Person) -> None:
    """The red button closes the window and not the app; the Dock's icon opens it again; Command with Q ends it all."""
    story = person.story                                                     # what is said
    with story.step("the red button closes the window; the app stays in the Dock and opens from there"):  # one app
        place = person.desk.closer()                                         # the first of the three
        await person.page.stop()                                             # nobody reads the page any more
        person.desk.click(*place), time.sleep(2.0)                           # pressed
        windows, docked, alive = person.desk.windows(), person.desk.in_dock(), bool(person.running())  # what is left
        story.fact("after the red button", {"windows": windows, "in the Dock": docked, "running": alive})  # said
        person.seen("closed")                                                # the screen without it
        person.desk.press_in_dock()                                          # its icon there
        await ready(person)                                                  # another window, another life of the page
        how = await steps.found_again(person.page, person.key, LINE)         # the same session
        story.fact("the session in the new window was", how)                 # by itself, or on the start card
        await person.both("opened-again")                                    # as it was
        if windows.strip(", ") or not (docked and alive):                    # the app ended, or the window stayed
            raise NotSo(f"the red button did something else: {windows!r}, in the Dock {docked}, running {alive}")  # said
    await other_cli.there(person)                                            # the other CLI's too
    with story.step("Command with Q ends the app; the session goes on"):     # its menu's own key
        await person.page.stop()                                             # nobody reads the page any more
        story.fact("in front", person.desk.in_front()), person.desk.press("q", "cmd")  # as in every app there
        story.fact("ended after, in seconds", person.all_gone())             # all of it
        listed = told(str(person.world.claude), "agents", "--json", "--all")  # asked without the app
        story.fact("the other CLI's own list", told(str(person.world.other), "list"))  # its server's
        if person.key.rpartition("/")[2] not in listed:                      # the session's own program goes on
            raise NotSo(f"the session is gone: {listed}")                    # said
    with story.step("opened again: the session is there with what was said in it"):  # a new life
        person.opened(f"{SWITCH}{PORT}")                                     # once more
        await ready(person), await looks.in_light(person)                    # its page
        story.fact("the session after a new start was", await steps.found_again(person.page, person.key, LINE))  # its words
        await person.both("found-again")                                     # as it was
    await other_cli.there(person), await begins.again(person)                # and the other CLIs'
    if person.world.feed:                                                    # no package that a person is given
        with story.step("«download» opens the page of the newer version in the browser, and fetches nothing"):  # its line
            await newer_opened(person)                                       # as a person presses it
    with story.step("and ended"):                                            # as a person leaves it
        await person.page.stop()                                             # nobody reads the page any more
        person.desk.press("q", "cmd"), person.all_gone()                     # by its menu's key


async def opened_again(person: Person) -> None:
    """A new life of the app, its page ready."""
    ended(person), person.all_gone()                                         # a step that failed may have left one
    person.opened(f"{SWITCH}{PORT}"), await ready(person)                    # from where it lies


def main_program(person: Person) -> int:
    """The app's own process, not those it has started."""
    return next(one.pid for one in person.running() if one.line.startswith(f"{person.place.app}/Contents/MacOS/"))  # there


def quit_in_dock(person: Person) -> str:
    """«Quit» chosen in the Dock; where its menu does not open, by the key, so that the steps after it can be taken. What
    went wrong, in words."""
    try:
        person.desk.quit_in_dock()                                           # as a person does
    except OSError as error:                                                 # nothing to choose there
        person.desk.press("esc"), person.desk.press("q", "cmd")              # its menu away; the same question
        return f"no «Quit» in the Dock: {error}"                             # said
    return ""                                                                # chosen


async def asks(person: Person) -> None:
    """The app asks before «Quit» ends work, by its key and from the Dock; the red button, a signal and a logout do not
    ask. It ends with nothing of the app left."""
    story = person.story                                                     # what is said
    with story.step("Command with Q asks before it ends a session that waits; Esc keeps the app"):  # its menu's own key
        await opened_again(person), await closing.begun(person)              # a session that nothing keeps
        person.desk.press("q", "cmd")                                        # as in every app there
        story.fact("the question", await closing.asked(person, "asks"))      # its words
        person.desk.press("esc"), await closing.kept(person)                 # by the real keyboard
    with story.step("the red button closes the window and asks nothing; «Quit» in the Dock makes one to ask in"):
        place = person.desk.closer()                                         # the first of the three
        await person.page.stop(), person.desk.click(*place), time.sleep(2.0)  # pressed
        windows, wrong = person.desk.windows(), quit_in_dock(person)         # none; another one is made
        await ready(person), await closing.asked(person, "asks-from-the-dock")  # the session went on until now
        story.fact("in front as it asks", person.desk.in_front())            # who has the keys
        if windows.strip(", ") or wrong:                                     # it stayed; or nothing was chosen
            raise NotSo(wrong or f"the red button left a window: {windows!r}")  # said
    with story.step("«Close» ends the app"):                                 # by the mouse
        left, top = await steps.corner(person.page)                          # on the screen
        x, y = await steps.middle(person.page, closing.CLOSE)                # in the page
        await person.page.stop(), person.desk.click(left + x, top + y)       # pressed
        story.fact("ended after «Close», in seconds", person.all_gone())     # all of it
    with story.step("the session is there again and runs; a signal asks nothing"):  # a new life
        await opened_again(person), await closing.back(person), await person.page.stop()  # it waits again
        os.kill(main_program(person), 15)                                    # as the system ends what does not go
        story.fact("ended after the signal, in seconds", person.all_gone())  # all of it
    with story.step("a logout asks nothing"):                                # as near to one as a machine of the lab allows
        await opened_again(person), await closing.back(person), await person.page.stop()  # it waits again
        story.fact("«quit», with the reason of a logout", person.desk.logout_told(main_program(person)))  # the event
        story.fact("ended with the logout, in seconds", person.all_gone())   # all of it


async def asks_alone(person: Person) -> None:
    """That one part, in an app that has not been used: a session of Claude Code first, which is never asked about."""
    with person.story.step("the app opens, a session of Claude Code is started and answered"):  # by the page's form
        await opened_again(person)                                           # drawn, ready
        person.key = await steps.session_started(person.page, person.world.folder)  # its row's
    with person.story.step("Command with Q ends the app and asks nothing"):  # as ever
        await person.page.stop(), person.desk.press("q", "cmd")              # nobody reads the page any more
        person.story.fact("ended after, in seconds", person.all_gone())      # all of it
    await asks(person)                                                       # the rest


async def newer_opened(person: Person) -> None:
    """The line's one control pressed, the browser that comes looked at and ended; the app has the keys again."""
    await announced.page_opened(person.page, person.world.feed)              # the line says so
    time.sleep(8.0), person.seen("newer-version")                            # the browser, with the page
    front = person.desk.in_front()                                           # who came
    try:
        shown = person.desk.title(front)                                     # the page's name
    except OSError as error:                                                 # no window with a name yet
        shown = f"not told: {error}"                                         # a fact: who came decides
    person.story.fact("in front after «download»", {front: shown})           # both said
    if front == person.place.name:                                           # nobody
        raise NotSo("no browser came")                                       # said
    person.desk.press("q", "cmd"), time.sleep(1.5)                           # the browser's own end
    person.opened(), time.sleep(1.5)                                         # as a press in the Dock does


def menu_looked_at(person: Person) -> None:
    """The menu of the application, as the system tells it: the entries a person looks for, with their keys."""
    said = person.desk.menus()                                               # every one
    person.story.fact("the menu", said)                                      # whole
    missing = [word for word in ("Copy", "Paste", "Cut", "Select All", "Undo", "Redo", "Hide", "Quit", "Minimize", "Close")
               if word not in said]                                          # by the system's own words
    if missing:                                                              # a person would look in vain
        raise NotSo(f"not in the menu: {missing}")                           # said


def opened_volume(name: str, bound_s: float = 60.0) -> Path:
    """Where the disk image is, once the system has opened it."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end:                                            # until then
        for place in Path("/Volumes").iterdir():                             # every disk
            if place.name.startswith(name) and (place / f"{name}.app").is_dir():  # with the app in it
                return place                                                 # this one
        time.sleep(0.5)                                                      # a pause
    raise NotSo(f"the image was not opened: {[place.name for place in Path('/Volumes').iterdir()]}")  # what there is


def installed(story: Story, image: Path, name: str, desk: desk_macos.Desk, pictures: Path) -> Path:
    """The disk image opened as a double press opens it, the app copied among the others, the image put away."""
    told("open", str(image))                                                 # as a double press does
    volume = opened_volume(name)                                             # where it is
    time.sleep(3.0)                                                          # Finder draws its window
    try:
        desk.picture(pictures / "00-image-screen.png")                       # as a person sees it
    except OSError as error:                                                 # this machine does not allow it
        story.fact("no picture of the disk image", str(error))               # said
    story.fact("the image holds", sorted(entry.name for entry in volume.iterdir()))  # the app, the way to the others
    target = APPLICATIONS / f"{name}.app"                                    # among the others
    said = told("ditto", str(volume / f"{name}.app"), str(target))           # whole, as Finder copies
    story.fact("put away", told("hdiutil", "detach", "-force", str(volume)))  # the image, its window still open
    if said or not target.is_dir():                                          # not copied
        raise NotSo(said or f"{target} is not there")                        # said
    return target                                                            # to be opened


def signed(story: Story, app: Path) -> None:
    """What the system says of the app's signature, and of opening it; and who may write in it."""
    inside = [app / "Contents" / part for part in ("MacOS", "Resources/app.asar", "Resources/backend/ade")]  # what runs
    story.fact("who may write in it", told("ls", "-lde", str(app.parent), str(app), *map(str, inside)))  # and beside it
    story.fact("and who this person is", told("id"))                         # their account, its groups
    story.fact("spctl --status", told("spctl", "--status"))                  # whether it is asked at all
    story.fact("spctl --global-enable", told("sudo", "-n", "spctl", "--global-enable"))  # as on a person's machine
    story.fact("and then", told("spctl", "--status"))                        # asked from now on
    story.fact("spctl", told("spctl", "--assess", "--type", "execute", "--verbose=4", str(app)))  # Gatekeeper's answer
    story.fact("codesign -dv", told("codesign", "--display", "--verbose=4", str(app)))  # who signed, and how
    whole = told("codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app))  # each file against it
    story.fact("codesign --verify", whole)                                   # whole, or not
    if whole.startswith("[code"):                                            # a file changed after it was signed
        raise NotSo(whole)                                                   # its words


def downloaded(story: Story, person: Person) -> None:
    """The app marked as a browser marks what it brings, and opened: what the system says to the person."""
    copy = person.world.home / "Downloads" / person.place.app.name           # another copy: the first is left as it is
    copy.parent.mkdir(exist_ok=True), told("ditto", str(person.place.app), str(copy))  # whole
    told("xattr", "-w", "-r", "com.apple.quarantine", f"0081;{int(time.time()):x};Safari;", str(copy))  # a browser's mark
    story.fact("spctl, once marked", told("spctl", "--assess", "--type", "execute", "--verbose=4", str(copy)))  # its answer
    asked = subprocess.Popen(["open", str(copy)], stdin=subprocess.DEVNULL)  # as a double press does
    time.sleep(8.0), person.seen("downloaded")                               # what it says
    story.fact("it runs", [one.line[:120] for one in person.desk.processes(copy)])  # or not
    person.desk.press("esc")                                                 # its answer that changes nothing
    if asked.poll() is None:                                                 # still waiting for a person
        asked.terminate()                                                    # this run's own


def run(story: Story, packages: Path, product: dict, world: World, pictures: Path) -> None:
    """The whole of it, from the disk image to the last end."""
    name, desk = product["name"], desk_macos.Desk(product["name"])           # the app's; the screen
    pictures.mkdir(parents=True, exist_ok=True)                              # their folder
    place = None                                                             # nothing is installed yet
    with story.step("the app is put among the others from its disk image"):  # as a person does
        place = Place.of(installed(story, next(packages.glob("*.dmg")), name, desk, pictures), product)  # there
    if place is None:                                                        # nothing to open
        return                                                               # said above
    person = Person(story, place, world, pictures)                           # at this machine
    with story.step("the signature is whole"):                               # nobody's, and unbroken
        signed(story, place.app)                                             # the system's own words
    asyncio.run(lived(person))                                               # used, closed, opened again
    with story.step("opened as something downloaded"):                       # the unsigned app's welcome
        downloaded(story, person)                                            # the system's own words
    ended(person)                                                            # a step that failed left it open


def run_short(story: Story, app: Path, product: dict, world: World, pictures: Path, part: str) -> None:
    """One `part` alone, in the bundle as it was built: what the app asks before it ends work, or what was added."""
    pictures.mkdir(parents=True, exist_ok=True)                              # their folder
    person = Person(story, Place.of(app, product), world, pictures)          # at this machine
    asyncio.run(asks_alone(person) if part == "closing" else added_alone(person))  # told
    ended(person)                                                            # a step that failed left it open


async def added_alone(person: Person) -> None:
    """What was added, and the two lives after it: a start on the light ground, one that still asks."""
    await added.alone(person, lambda: opened_again(person))                  # its page is left
    await ready(person), await steps.session_shown(person.page, person.key)
    await asyncio.sleep(apart.ATTACHES_S)                                    # keys typed while it attaches are lost
    await steps.line_answered(person.page, LINE)
    await begins.asks(person), await looks.light_next(person), await closed_and_opened(person)  # as in the whole story


def ended(person: Person) -> None:
    """Whatever is left of the app, ended: it is this run's own."""
    for left in person.running():                                            # each
        with contextlib.suppress(ProcessLookupError):                        # it went with another one
            os.kill(left.pid, 15)                                            # as the system does
