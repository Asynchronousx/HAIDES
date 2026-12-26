"""What a person does with the app on the third host, in order, and what they see at each step: the window opened, its
page ready, a session started in it and answered, by its own controls and by the system's keyboard; the window's place
among the system's (its controls, its bar, the snap menu); a session of another coding CLI beside the first; closed by
Alt+F4 while the first session goes on; opened again, both still there. Each step ends with a picture of the whole screen
and one of the page; one that fails, with a picture of the screen."""
from __future__ import annotations

import asyncio                                                               # the page is driven beside the system
import json                                                                  # the client's answers
import os                                                                    # Explorer's way to open a file
import subprocess                                                            # a terminal's way to start the app; its client
import sys                                                                   # this interpreter
import time                                                                  # the bounds
from dataclasses import dataclass                                            # where the app lies
from pathlib import Path                                                     # files

from ade.adapters.windows.process import alive                               # a process runs, asked quickly
from tests.native import added, announced, begins, closing, desk_windows, installer_windows  # the parts
from tests.native import looks, met_windows, other_cli, steps                # more of them
from tests.native.said import NotSo, Story                                   # what a step says
from tests.native.window_page import SWITCH, InWindow                        # the page in the window
from tests.native.world import World                                         # the person's things

PORT = 9333                                                                  # the page's, at the starts that are driven
LINE, SECOND = "how are you", "and by this keyboard"                         # typed in the session: by the page, by the system
AREA = ("(() => { const o = navigator.windowControlsOverlay, r = o.getTitlebarAreaRect(); "
        "return { shown: o.visible, right: r.x + r.width, height: r.height, width: innerWidth, scale: devicePixelRatio }; })()")
GONE_S = 20.0                                                                # all of the app has ended, once its window is closed
ROOT = Path(__file__).resolve().parents[2]                                   # the checkout, which has a `haides` of its own
DIALOG = "#32770"                                                            # the kind of every dialog that the system draws
DRAWN_S = 0.6                                                                # a push is drawn, and the screen shows it
BROWSER_S = 90.0                                                             # a browser's first start, on a machine that is busy


@dataclass(frozen=True)
class Place:
    """The app as it lies on this machine."""
    folder: Path                                                             # all of it
    program: Path                                                            # what a person opens
    client: Path                                                             # the backend's program, which is the client too

    @classmethod
    def of(cls, folder: Path, name: str, slug: str) -> "Place":
        """The app in `folder`."""
        return cls(folder, folder / f"{name}.exe", folder / "resources" / "backend" / f"{slug}.exe")  # as it is built


class Person:
    """One person at this machine, the app at one place."""

    def __init__(self, story: Story, place: Place, world: World, pictures: Path):
        """Nothing is started."""
        self.story, self.place, self.world, self.pictures = story, place, world, pictures  # what it works with
        self.desk, self.page, self.number = desk_windows.Desk(), None, 0     # no page yet, no picture
        self.key, self.other, self.alone = "", "", ""                        # its sessions: Claude Code's, two of other CLIs
        story.looks = lambda: self.seen("failed")                            # what is there when a step fails
        self.data = Path(os.environ["LOCALAPPDATA"], place.client.stem)      # the app's own folder of this account

    # ---- what is seen -------------------------------------------------------------------------------------------
    def seen(self, name: str) -> None:
        """The whole screen, as the next picture."""
        self.number += 1                                                     # in order
        self.desk.picture(self.pictures / f"{self.number:02d}-{name}-screen.png")  # the system's own drawing

    async def both(self, name: str) -> None:
        """The whole screen, and the page as the window draws it."""
        await asyncio.sleep(DRAWN_S)                                         # what was done last is on it
        self.seen(name)                                                      # the screen first: nothing has moved
        (self.pictures / f"{self.number:02d}-{name}-page.png").write_bytes(await self.page.page.screenshot())  # the page

    # ---- the app's life -----------------------------------------------------------------------------------------
    def started(self, *words: str) -> subprocess.Popen:
        """The app started as a terminal that stands in the person's checkout starts it."""
        return subprocess.Popen([str(self.place.program), *words], cwd=self.world.folder, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # its own window says it all

    def window(self, bound_s: float = 60.0) -> desk_windows.Window:
        """The app's window, once it is drawn."""
        end = time.monotonic() + bound_s                                     # bounded
        while time.monotonic() < end:                                        # until then
            own = {process.pid for process in self.desk.processes(self.place.folder)}  # the app's
            for window in self.desk.windows(own):                            # those that are drawn
                if window.title and window.box[2] - window.box[0] > 300:     # a window a person works in
                    return window                                            # this one
            time.sleep(0.3)                                                  # a pause
        raise NotSo(f"no window of the app: {self.desk.windows()}")          # what there is instead

    def all_gone(self) -> float:
        """Wait until nothing of the app runs; how long that took."""
        begun, own = time.monotonic(), self.desk.processes(self.place.folder)  # what ran
        while left := [process for process in own if alive(process.pid)]:    # still there
            if time.monotonic() - begun > GONE_S:                            # too long
                raise NotSo(f"still running: {left}")                        # by name
            time.sleep(0.1)                                                  # a pause
        return round(time.monotonic() - begun, 1)                            # said

    def client(self, *words: str) -> dict:
        """What the packaged client says to a command, asked from the person's checkout."""
        ran = subprocess.run([str(self.place.client), *words], cwd=self.world.folder, capture_output=True, text=True,
                             encoding="utf-8", stdin=subprocess.DEVNULL, timeout=60)  # as a script asks it
        return {"code": ran.returncode, "out": ran.stdout.strip(), "err": ran.stderr.strip()}  # whole


async def opened(person: Person, name: str) -> desk_windows.Window:
    """The app opened with its page reachable; its window, once the page is ready."""
    person.started(f"{SWITCH}{PORT}")                                        # as from a terminal
    window = person.window()                                                 # drawn
    person.seen(f"{name}-first")                                             # the first a person sees
    person.page = InWindow(PORT, person.pictures)                            # its page
    await person.page.start()                                                # loaded
    if not await person.page.wait_ready(60.0):                               # no first state
        raise NotSo(f"the page is not ready: {await person.page.page.eval('document.body.innerText')}")  # what it says
    person.desk.bring(window)                                                # it has the keys
    return window                                                            # to be looked at


async def closed_by_keys(person: Person, window: desk_windows.Window) -> None:
    """Alt+F4 while the session has the keys: the window closes and nothing of the app is left; the session goes on."""
    await steps.pressed(person.page, "#term")                                # the keys are the session's
    person.desk.bring(window)                                                # and the window has the system's
    await person.page.stop()                                                 # nobody reads the page any more
    person.desk.press("alt", "F4")                                           # as a person closes a window there
    person.story.fact("ended after Alt+F4, in seconds", person.all_gone())   # all of it
    person.story.fact("the other CLI, once the window is closed", [process.line for process in person.desk.processes()
                                                                   if "fake_cli.py" in process.line])  # its window was its life
    if person.key.rpartition("/")[2] not in listed(person):                  # the session's own program goes on
        raise NotSo(f"the session is gone: {listed(person)}")                # said


def listed(person: Person) -> str:
    """The sessions that the made-up program knows, asked without the app."""
    return subprocess.run([str(person.world.claude), "agents", "--json", "--all"], capture_output=True, text=True,
                          timeout=30).stdout                                 # its list


def bar_looked_at(person: Person, window: desk_windows.Window, area: dict) -> "tuple[int, int]":
    """What the window says it has at the places of its bar; the middle of its «maximise»."""
    left, top = person.desk.corner(window)                                   # where the page begins
    one, high = (area["width"] - area["right"]) / 3, top + area["height"] / 2  # a control's width; the bar's middle
    places = {"minimise": area["right"] + one / 2, "maximise": area["right"] + one * 1.5,
              "close": area["right"] + one * 2.5, "the bar": area["width"] / 2}  # what must be there
    found = {name: person.desk.part(window, left + x, high) for name, x in places.items()}  # what is
    person.story.fact("the controls' area", area), person.story.fact("the places of the bar", found)  # both said
    if any(name != said for name, said in found.items()):                    # another part there
        raise NotSo(f"the bar is not as the system's: {found}")              # said
    return round(left + places["maximise"]), round(high)                     # where the snap menu opens


def snapped(person: Person, place: "tuple[int, int]") -> None:
    """The system's own menu of places for a window: over its «maximise», and by its keys; then over the same control of
    one of the system's own programs, which says what this machine shows at all."""
    rested(person, *place), person.seen("snap-by-mouse")                     # the menu, where this system has it
    person.desk.point(place[0] - 600, place[1] + 300), time.sleep(0.6)       # away
    person.desk.press("win", "Z"), time.sleep(1.2)                           # by the keys
    person.seen("snap-by-keys")                                              # the same menu
    person.desk.press("esc"), time.sleep(0.4)                                # closed
    os.startfile("notepad.exe"), time.sleep(4.0)                             # the system's own
    other = next((window for window in person.desk.windows() if "notepad" in window.title.lower()), None)  # its window
    if other:                                                                # it is on this machine
        rested(person, other.box[2] - 72, other.box[1] + 16), person.seen("snap-by-mouse-of-the-systems-own")  # the second
        person.desk.bring(other), person.desk.press("alt", "F4"), time.sleep(1.0)  # closed: nothing was written in it


def rested(person: Person, x: int, y: int) -> None:
    """The mouse kept over a place for three seconds, as a hand keeps it: never quite still."""
    for step in range(12):                                                   # small steps
        person.desk.point(x - 6 + step, y), time.sleep(0.25)                 # over it


def grown(person: Person, window: desk_windows.Window, place: "tuple[int, int]") -> None:
    """The window made as large as the screen by its own control, and small again by the bar's."""
    person.desk.bring(window), person.desk.click(*place), time.sleep(1.2)    # pressed
    large = person.desk.maximised(window)                                    # it fills the screen
    person.seen("maximised")                                                 # as it is drawn
    now = next(w for w in person.desk.windows() if w.handle == window.handle)  # where it stands now
    person.story.fact("maximised", {"it is": large, "its box": now.box, "the screen": person.desk.size()})  # said
    person.desk.press("win", "down"), time.sleep(0.8)                        # as it was
    if not large or person.desk.maximised(window):                           # one of the two did nothing
        raise NotSo("the window's own control does not make it large and small")  # said


async def dialog_answered(person: Person) -> None:
    """The system's own dialog for a folder over the app's window: seen, and its «Select Folder» pressed by its key."""
    end, own = time.monotonic() + 20.0, {process.pid for process in person.desk.processes(person.place.folder)}  # the app's
    while not (drawn := [one for one in person.desk.windows(own) if one.kind == DIALOG]):  # until it is there
        if time.monotonic() > end:                                           # it never came
            raise NotSo(f"no dialog: {person.desk.windows(own)}")            # what there is
        await asyncio.sleep(0.3)                                             # a pause
    await asyncio.sleep(1.5), person.seen("folder-dialog")                   # its list is drawn
    person.desk.bring(drawn[0]), person.desk.press("enter")                  # with nothing else chosen: the folder it is at


async def typed_by_the_system(person: Person, window: desk_windows.Window) -> None:
    """A press of the real mouse in the terminal, a line by the real keyboard, its answer."""
    x, y = await steps.middle(person.page, "#term")                          # in the page
    left, top = person.desk.corner(window)                                   # on the screen
    person.desk.bring(window), person.desk.click(left + x, top + y)          # pressed
    person.desk.type(SECOND), person.desk.press("enter")                     # typed and sent
    await steps.reply_read(person.page, SECOND)                              # answered


def folders_looked_at(person: Person) -> None:
    """The folder each process of the app stands in: the backend's is the app's own, and what it starts for itself stands
    there or where it is installed; none of them where the window was opened from, whose programs a session may write."""
    rows = {}                                                                # process → its folder
    for process in person.desk.processes(person.place.folder):               # each
        kind = process.line.partition("--type=")[2].partition(" ")[0] or process.program.rpartition("\\")[2]  # which it is
        rows[f"{process.pid} {kind}"] = person.desk.folder_of(process.pid)   # where it stands
    person.story.fact("where each process stands", rows)                     # all of them
    own = [where.rstrip("\\").lower() for name, where in rows.items() if person.place.program.name not in name
           and not name.endswith(("gpu-process", "utility", "renderer"))]    # the backend's and its helpers', not the window's
    if str(person.data).lower() not in own or any(not where.startswith((str(person.data).lower(), str(person.place.folder).lower()))
                                                  for where in own):         # another folder
        raise NotSo(f"the backend does not stand in the app's own folder {person.data}: {own}")  # said


async def used(person: Person) -> None:
    """The first life of the window."""
    story, window = person.story, None                                       # what is said; the window
    with story.step("the window opens and its page is ready"):               # everything after it needs this
        window = await opened(person, "opened")                              # drawn, ready
        await person.both("ready"), story.fact("the window", window)         # as the system lists it
        newer = await announced.looked_for(person.page, person.world.feed, person.world.release)  # as it was built
        story.fact("asked about a newer version", newer)                     # what, of the test's own feed
    if window is None:                                                       # there is nothing to look at
        return                                                               # said above
    with story.step("a session is started by the page's own form and answered"):  # attached, drawn
        person.key = await steps.session_started(person.page, person.world.folder)  # its row's
        await person.both("session")                                         # its first words
        await steps.line_answered(person.page, LINE)                         # typed in the page
        person.desk.bring(window)                                            # the keys are the window's
        await steps.list_shown(person.page, lambda: person.desk.press("ctrl", "Q"))  # by the real keyboard
        await person.both("whole-window")                                    # with the list beside it
    with story.step("the change in the folder is read with this system's git"):  # the file, the line
        story.fact("the Diff tab", await steps.change_read(person.page))     # what it says
    with story.step("the folder of a new session is chosen in the system's own dialog"):  # by the form's button
        said = await steps.folder_chosen(person.page, person.world.folder, lambda: dialog_answered(person))  # opened there
        story.fact("chosen in the dialog", said)                             # as a person reads it
        if Path(said).name != person.world.folder.name:                      # it opened elsewhere
            raise NotSo(f"the dialog gave {said}")                           # said
    with story.step("a line typed with the system's own keyboard is answered"):  # the same, from outside
        await typed_by_the_system(person, window)                            # by the real mouse and keys
        await person.both("answered")                                        # both lines
    with story.step("the bar has the system's own controls"):                # none is drawn by the page
        place = bar_looked_at(person, window, await person.page.page.eval(AREA))  # asked of the window
        snapped(person, place), grown(person, window, place)                 # the system's menu; its control
    with story.step("the full screen by F11, and back"):                     # the app's own key
        person.desk.bring(window)                                            # the keys are the window's
        found = await steps.whole_screen(person.page, (("F11", lambda: person.desk.press("F11")),), AREA,
                                         lambda: person.both("full-screen"))  # the controls away, and there again
        story.fact("the controls' area and the full screen", found)          # three answers
        if found["after"] != found["before"]:                                # not given back as it was
            raise NotSo(f"the controls' area and the full screen: {found}")  # said
    if person.key:                                                           # there is a session
        await asked(person)                                                  # what else the app can do
        await other_cli.lived(person)                                        # another CLI beside it
        await met_windows.met(person, window)                                # what people met on theirs
        await added.lived(person), await begins.asks(person), await looks.light_next(person)  # a start that asks
    with story.step("Alt+F4 in a session closes the window and ends the app; the session goes on"):  # none is left
        await closed_by_keys(person, window)                                 # by the system's keys


async def asked(person: Person) -> None:
    """The app's Shell tab, its folder, its client, and the client of a checkout beside it."""
    story, word = person.story, person.place.client.stem                     # what is said; `haides`
    with story.step("the Shell tab runs this person's shell, which finds the client by its name"):  # `haides` there
        said = await steps.shell_says(person.page, f"(Get-Command {word}).Source; {word} --stop")  # typed
        story.fact("the shell", said)                                        # its screen
        if "not in the packaged app" not in said:                            # another answer than the client's own
            raise NotSo(f"the client is not found by its name: {said}")      # said
    with story.step("the backend stands in the app's own folder"):           # not where the person stood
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


async def used_again(person: Person) -> None:
    """Opened from Explorer, closed by its own control; then opened once more: the session is still there."""
    with person.story.step("opened from Explorer, closed by the control of its bar"):  # with nothing of these checks
        os.startfile(person.place.program)                                   # as a double press does
        window = person.window()                                             # drawn
        time.sleep(6.0)                                                      # the page is loaded: nobody asks it
        person.desk.bring(window), person.seen("from-explorer")              # what a person sees
        its_close_pressed(person, window)                                    # by the mouse
        person.story.fact("ended after its own close, in seconds", person.all_gone())  # all of it
    with person.story.step("opened again: the session is there with what was said in it"):  # a new life
        window = await opened(person, "again")                               # ready
        await looks.in_light(person)                                         # its first screen
        how = await steps.found_again(person.page, person.key, LINE)         # its row, its words
        person.story.fact("the session after a new start was", how)          # by itself, or on the start card
        await person.both("found-again")                                     # as it was
    await other_cli.there(person), await begins.again(person)                # and the other CLIs'
    if person.world.feed:                                                    # no package that a person is given
        with person.story.step("«download» opens the page of the newer version in the browser, and fetches nothing"):
            await newer_opened(person, window)                               # as a person presses it
    with person.story.step("and closed"):                                    # as a person leaves it
        await closed_by_keys(person, window)                                 # by the system's keys


def its_close_pressed(person: Person, window: desk_windows.Window) -> None:
    """A press on the control that the system draws in the window's bar."""
    _left, top, right, _bottom = window.box                                  # its frame
    person.desk.bring(window), person.desk.click(right - 30, top + 20)       # its «close»


async def asks(person: Person) -> None:
    """The window asks before it ends work, whichever way a person closes it; the end of the desktop's session does not
    ask. It ends with nothing of the app left."""
    story, window = person.story, None                                       # what is said; the window
    with story.step("the control of the window's bar asks before it ends a session that waits; Esc keeps it open"):
        window = await opened(person, "asks")                                # a new life
        await closing.begun(person), its_close_pressed(person, window)       # a session that nothing keeps
        story.fact("the question", await closing.asked(person, "asks"))      # its words
        person.desk.press("esc"), await closing.kept(person)                 # by the real keyboard
    with story.step("Alt+F4 asks as well, and a second press on the control closes"):  # somebody who means it
        person.desk.press("alt", "F4"), await closing.asked(person, "asks-by-key")  # the same box
        await person.page.stop(), its_close_pressed(person, window)          # nobody reads the page any more
        story.fact("ended after the second press, in seconds", person.all_gone())  # all of it
    with story.step("the session is there again and runs; «Close» by the keyboard ends the app"):  # a new life
        window = await opened(person, "asks-later")                          # ready
        await closing.back(person), person.desk.bring(window)                # it waits again
        person.desk.press("alt", "F4"), await closing.asked(person, "asks-later")  # once more
        await person.page.stop(), person.desk.press("tab"), person.desk.press("enter")  # the other button
        story.fact("ended after «Close», in seconds", person.all_gone())     # all of it
    with story.step("the end of the desktop's session asks nothing"):        # as when a person signs out
        window = await opened(person, "signed-out")                          # ready
        await closing.back(person), await person.page.stop()                 # it waits again
        story.fact("the window's answers", person.desk.session_over(window))  # it may end, and it does
        story.fact("ended with the desktop's session, in seconds", person.all_gone())  # all of it


async def asks_alone(person: Person) -> None:
    """That one part, in an app that has not been used: a session of Claude Code first, which the window never asks about."""
    window = None                                                            # not drawn yet
    with person.story.step("the window opens, a session of Claude Code is started and answered"):  # by the page's form
        window = await opened(person, "opened")                              # drawn, ready
        person.key = await steps.session_started(person.page, person.world.folder)  # its row's
    if person.key:                                                           # it is there
        with person.story.step("Alt+F4 in it closes the window and asks nothing; the session goes on"):  # as ever
            await closed_by_keys(person, window)                             # by the system's keys
    await asks(person)                                                       # the rest


async def met_alone(person: Person) -> None:
    """That one part, in an app that has not been used: a session of each CLI first."""
    window = None                                                            # not drawn yet
    with person.story.step("the window opens, a session of each CLI is started"):  # by the page's form; by a command
        window = await opened(person, "opened")                              # drawn, ready
        await other_cli.beside(person)                                       # both
    if person.key:                                                           # there is something to work with
        await met_windows.met(person, window)                                # the part
    await person.page.stop()                                                 # nobody reads the page any more


async def added_alone(person: Person) -> None:
    """That one part, in an app that has not been used."""
    await added.alone(person, lambda: opened(person, "opened"))              # opened, used


async def begins_alone(person: Person) -> None:
    """That one part, in an app that has not been used: two lives, and the two folders looked at in turns."""
    with person.story.step("the window opens, a session of each CLI is started"):
        window = await opened(person, "opened")
        await other_cli.beside(person)
    await begins.asks(person), await closed_by_keys(person, window)
    await opened(person, "again"), await steps.session_shown(person.page, person.key)
    await begins.again(person)
    for turn in range(1, 9):                                                 # eight times more
        with person.story.step(f"another folder looked at and back, {turn}"):
            await steps.session_shown(person.page, person.asks), await asyncio.sleep(0.3 * turn)
            await steps.session_shown(person.page, person.key), await begins.files_read(person)


ALONE = {"closing": asks_alone, "met": met_alone, "added": added_alone, "begins": begins_alone}      # a part of the story, told by itself


async def newer_opened(person: Person, window: desk_windows.Window) -> None:
    """The line's one control pressed, the browser that comes looked at and closed; the app has the keys again."""
    before, began = {one.handle for one in person.desk.windows()}, time.monotonic()  # what is drawn now
    await announced.page_opened(person.page, person.world.feed)              # the line says so
    came = []                                                                # its windows: a first start takes its time
    while not came and time.monotonic() - began < BROWSER_S:                 # until one is drawn
        time.sleep(1.0)                                                      # a pause
        rows = {process.pid: process for process in person.desk.processes()}  # every program
        given = {process.program: process.line for process in rows.values() if announced.PAGE in process.line}  # with the address
        new = [one for one in person.desk.windows() if one.handle not in before and one.pid in rows]  # who came: some have no title
        came = [one for one in new if rows[one.pid].program in given]        # its own
    time.sleep(5.0), person.seen("newer-version")                            # with the page
    person.story.fact("the browser that «download» opened", {"started as": list(given.values()), "the new windows": [
        f"{rows[one.pid].program}: {one.title}" for one in new], "seconds": round(time.monotonic() - began, 1)})  # what it was given
    if not came:                                                             # nobody was given the address, or it shows nothing
        raise NotSo("no browser came")                                       # said
    person.desk.bring(came[0]), person.desk.press("alt", "F4"), time.sleep(1.5)  # closed
    person.desk.bring(window)                                                # as a press in the taskbar does


def run(story: Story, place: Place, world: World, pictures: Path, part: str = "") -> None:
    """The whole of it, on the app at `place`; `part`: one of `ALONE` and nothing else."""
    person = Person(story, place, world, pictures)                           # at this machine
    story.fact("the screen", {"was": person.desk.size(), "is": person.desk.larger()})  # as large as it gets
    if part:                                                                 # one of them
        return asyncio.run(ALONE[part](person))                              # with a beginning of its own
    asyncio.run(used(person))                                                # the first life
    if person.key:                                                           # there is a session to find
        asyncio.run(used_again(person))                                      # two more
        asyncio.run(asks(person))                                            # and three with something to lose


def run_installed(story: Story, packages: Path, product: dict, world: World, pictures: Path) -> None:
    """The installer opened, the app used where it was put, opened from the Start menu, removed."""
    name, setup, place = product["name"], next(packages.glob("*-setup.exe")), None  # what a person is given
    desk = desk_windows.Desk()                                               # the screen
    with story.step("nobody has signed it, and the system says so"):         # before it is opened
        story.fact("the signature of the installer", desk_windows.signature(setup))  # nobody's
    desk.larger()                                                            # a person's screen
    with story.step("the installer puts the app in the person's own folder and starts it"):  # no question is asked
        folder = installer_windows.installed(story, desk, setup, pictures, name)  # there
        place = Place.of(folder, name, product["slug"])                      # the app
        first = Person(story, place, world, pictures)                        # at this machine
        time.sleep(6.0), first.seen("installed")                             # its first window, as it is left there
        window = first.window()                                              # that one
        desk.bring(window), desk.press("alt", "F4"), story.fact("ended after, in seconds", first.all_gone())  # closed
    if place is None:                                                        # nothing was installed
        return                                                               # said above
    with story.step("what the installer made"):                              # asked of the system
        installer_windows.looked_at(story, desk, place.folder, name)         # its folder, its entries
        story.fact("the signature of the app", desk_windows.signature(place.program))  # nobody's
    run(story, place, world, pictures)                                       # used, as a person does
    with story.step("opened from the Start menu"):                           # its own entry
        person = Person(story, place, world, pictures)                       # once more
        installer_windows.from_the_menu(name), time.sleep(8.0)               # pressed; loaded
        window = person.window()                                             # drawn
        desk.bring(window), person.seen("from-the-start-menu"), folders_looked_at(person)  # where it stands then
        desk.press("alt", "F4"), person.all_gone()                           # closed
    with story.step("the app is removed, and what it wrote stays"):          # by the list of programs
        installer_windows.left_behind(story, name, product["appId"])         # before it goes
        installer_windows.removed(story, desk, place.folder, name, person.data)  # said whole
        installer_windows.left_behind(story, name, product["appId"])         # and after
    with story.step("the archive holds the same app, file by file"):         # for a person who installs nothing
        installer_windows.archive_looked_at(story, next(packages.glob("*.zip")), packages / "win-unpacked")  # read
    with story.step("opened as something downloaded"):                       # the unsigned app's welcome: last
        installer_windows.welcomed(story, desk, setup, pictures)             # the system's own words
