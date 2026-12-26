"""The second host's folder dialog on a real desktop, opened by the app's own adapter over a program that has the screen, and
answered by the keyboard alone: which folder it gives and how it spells it, Esc, who has the keys afterwards, a folder made
in it, whether the system tells its window to a program that reads the screen, and that it goes with the backend. With
`--packaged` the app is built first, its own program is the helper, and the folder button of its window is pressed too.

    python -m tests.macos.lab_dialog [--packaged]

It takes the screen and the keyboard: on a machine of the lab alone, which is thrown away afterwards. What it says and
its pictures are in `out/`. Exit code 0 when every step went."""
from __future__ import annotations

import asyncio                                                               # the adapter is async
import json                                                                  # the product's names
import os                                                                    # whether this is such a machine; the folders
import re                                                                    # a window's place among the words
import subprocess                                                            # the helper alone; the build
import sys                                                                   # this interpreter; the flag
import tempfile                                                              # a folder of its own
import time                                                                  # the bounds
import unicodedata                                                           # an accent written in two ways
from pathlib import Path                                                     # files
from typing import Callable                                                  # what the hands do

from ade.adapters import hosted                                              # the folders of the app there
from ade.adapters.macos import _folder_dialog_osascript as helper            # its script
from ade.adapters.macos.folder_dialog import MacFolderDialog                 # under test
from ade.adapters.self_exec import helper_argv                               # how the app starts it
from tests.e2e.test_window import until                                      # a page's condition
from tests.fakes.log import FakeLog                                          # what was logged
from tests.macos import on_screen                                            # the windows, by the window server
from tests.native import steps, story_macos, world                           # the packaged app and its person
from tests.native.desk_macos import Desk, Process, script, told              # the hands and the eyes
from tests.native.said import NotSo, Story                                   # what a run says

ROOT, OUT = Path(__file__).resolve().parents[2], Path("out").resolve()       # the repository; what is brought back
SHOWN_S, ANSWER_S = 12.0, 8.0                                                # until its window is there; until it answers
OTHER = "TextEdit"                                                           # a program that has the screen before it
WINDOWS = 'tell application "System Events" to tell (first process whose unix id is {pid}) to get {{name, position, size}} of windows'
WRITTEN = ('tell application "System Events" to tell process "' + OTHER
           + '" to get value of text area 1 of scroll area 1 of window 1')   # what was typed into that program
SHEET = 'tell application "System Events" to tell process "{name}" to get count of sheets of window 1'  # over its window
NEW_FOLDER = (234, 32)                                                       # its button: from the dialog's left edge, from its foot
BROWSE = ".panel-new .other-box .browse"                                     # the folder button, in the form's list
NAMES = {"plain": "made up", "one letter with its accent": unicodedata.normalize("NFC", "Città"),
         "a letter and its accent": unicodedata.normalize("NFD", "Città"), "quoted": 'a "quoted" \\ name'}  # each a folder


class Used:
    """One dialog, opened through the app's adapter while somebody sits at the keyboard."""

    def __init__(self, desk: Desk, line: "tuple[str, ...] | None" = None):
        """`line`: the helper's, when it is not the app's own."""
        self.desk, self.log = desk, FakeLog()                                # what the adapter says
        self.dialog = MacFolderDialog(self.log, line, max_s=90.0)            # bounded: nobody is there
        self.seen: "dict[str, object]" = {}                                  # what was on the screen before a key was pressed

    def shown(self, over: "Callable[[], bool]" = lambda: False) -> None:
        """Wait for its window, or until `over` says that it has ended by itself, or for the bound: then the keys are
        pressed all the same, since what they do is the answer."""
        begun, pid, drawn = time.monotonic(), 0, []                          # from here
        while not drawn and not over() and time.monotonic() - begun < SHOWN_S:  # until then
            time.sleep(0.2)                                                  # a pause
            pid = next(iter(left(self.desk)), 0)                             # `osascript`, by its script
            drawn = [window for window in on_screen.windows(pid) if window[3] > 300] if pid else []  # one as large as a dialog
        took = time.monotonic() - begun                                      # how long a person waits
        time.sleep(1.0)                                                      # it has settled
        self.seen = {"its process": pid, "after s": round(took, 2), "layer and place": drawn[:1], "told": told_of(pid),
                     "in front": or_why(self.desk.in_front)}                 # who has it, who reads it

    async def answered(self, start: str, hands: "Callable[[], object]") -> "tuple[str | None, str]":
        """Opened at `start`, `hands` used once it is there: the app's answer, and how it came: «answered»; «by itself»
        when it ended before a key was pressed; «closed» when the hands did not reach it and the backend had to end it."""
        choosing = asyncio.create_task(self.dialog.choose(start))            # as `pick-folder` asks it
        try:
            await asyncio.to_thread(self.shown, choosing.done)               # its window
            if choosing.done():                                              # its script failed
                return await choosing, "by itself"                           # its words are in the log
            await asyncio.to_thread(hands)                                   # what a person does
            return await asyncio.wait_for(asyncio.shield(choosing), ANSWER_S), "answered"  # its answer
        except TimeoutError:                                                 # the keys went to somebody else
            await self.dialog.close()                                        # as the backend's stop does
            return await choosing, "closed"                                  # nothing
        finally:
            await self.dialog.close()                                        # whatever happened: none is left


def or_why(asked: "Callable[[], str]") -> str:
    """What the system says, or that it does not."""
    try:
        return asked()                                                       # its words
    except OSError as error:                                                 # refused, or nothing there
        return f"not told: {error}"                                          # and why


def told_of(pid: int) -> bool:
    """Whether the system tells the window of `pid`, with its place, to a program that reads the screen for a person."""
    return len(re.findall(r"-?\d+", or_why(lambda: script(WINDOWS.format(pid=pid))).split("not told")[0])) >= 4  # four numbers


def ours(process: Process) -> bool:
    """A dialog's own process: `osascript` with a script that speaks of a folder."""
    return process.line.startswith(helper.OSASCRIPT) and " folder" in process.line  # by its words


def left(desk: Desk) -> "list[int]":
    """The dialogs that are still there."""
    return [process.pid for process in desk.processes() if ours(process)]    # by their numbers


def picture(desk: Desk, name: str) -> None:
    """The whole screen, as a person sees it."""
    desk.picture(OUT / "pictures" / f"dialog-{name}.png")                    # by the step's name


def before(desk: Desk) -> None:
    """Another program has the screen and the keys, as the browser has them when the folder button is pressed."""
    told("open", "-a", OTHER), time.sleep(2.0)                               # its window, in front
    for _ in range(20):                                                      # ten seconds at most
        if desk.in_front() == OTHER:                                         # it has them
            return                                                           # as wanted
        time.sleep(0.5)                                                      # a pause
    raise NotSo(f"{OTHER} never came to the front: {desk.in_front()}")       # said


# ---- from source ------------------------------------------------------------------------------------------------------
def reached(story: Story, desk: Desk) -> bool:
    """Whether Return, with no press on the dialog first, chooses the folder it was opened at, and the system tells its window
    to a program that reads the screen aloud."""
    with story.step("the keys reach the dialog as it opens, and the system tells its window"):  # before all the rest
        before(desk)                                                         # another program has the keys
        used = Used(desk)                                                    # as the app opens it
        answer, how = asyncio.run(used.answered(str(Path.home()), lambda: (picture(desk, "as it opens"), desk.press("enter"))))
        story.fact("as it opens", {**used.seen, "answer": answer, "how": how, "said": used.log.events[-1:]})  # as it went
        if answer != str(Path.home()):                                       # the keys went elsewhere, or were read wrongly
            raise NotSo(f"Return chose {answer!r}, {how}")                   # said
        if not used.seen["told"]:                                            # not read aloud
            raise NotSo("the system does not tell its window")               # said
        return True                                                          # the rest is worth its minute
    return False                                                             # said above


def folders_chosen(story: Story, desk: Desk, names: "dict[str, str]", line: "tuple[str, ...] | None" = None, of: str = "") -> None:
    """Return, with no press on the dialog first, gives the folder it was opened at, spelled as the disk spells it."""
    for what, name in names.items():                                         # each in a folder of its own
        with story.step(f"the dialog opens at a folder and Return chooses it: {what}{of}"):
            made = Path(os.path.realpath(tempfile.mkdtemp(prefix="haides-dialog-"))) / name  # by its true path
            made.mkdir(), (made / "inside").mkdir(), before(desk)            # something to be seen in it
            used = Used(desk, line)                                          # the app's own way
            answer, how = asyncio.run(used.answered(str(made), lambda: (picture(desk, what), desk.press("enter"))))
            story.fact(what, {**used.seen, "answer": ascii(answer), "how": how,
                              "the disk's": ascii(os.listdir(made.parent)[0]), "said": used.log.events[-1:]})  # as it went
            if answer is None or not os.path.samefile(answer, made):         # another folder
                raise NotSo(f"chosen: {answer!r}, wanted {str(made)!r}")     # said
            if answer != str(made.parent / os.listdir(made.parent)[0]):      # the same folder, written otherwise
                raise NotSo("the folder is spelled otherwise than the disk spells it")  # said


def cancelled(story: Story, desk: Desk) -> None:
    """Esc, with no press first, gives nothing; what is typed next goes to the program that had the keys before."""
    with story.step("Esc cancels the dialog, and the keys go back"):         # as in a browser
        before(desk)                                                         # another program has the keys
        used = Used(desk)                                                    # as the app opens it
        answer, how = asyncio.run(used.answered(str(Path.home()), lambda: desk.press("esc")))  # changed their mind
        time.sleep(1.0), desk.type("back"), picture(desk, "cancelled")       # the next word they type
        written = script(WRITTEN)                                            # where it went
        story.fact("cancelled", {"answer": answer, "how": how, "written after it": written, "said": used.log.events[-1:]})
        if (answer, how) != (None, "answered") or not written.endswith("back"):  # a person would wait, or type into nothing
            raise NotSo("Esc does not cancel it, or the keys do not go back")  # said


def made_in_it(story: Story, desk: Desk) -> None:
    """A folder made in the dialog itself, by its button, is the one it gives."""
    with story.step("a folder made in the dialog is the one chosen"):        # a new project's
        home = Path(os.path.realpath(tempfile.mkdtemp(prefix="haides-dialog-")))  # where it opens
        before(desk)                                                         # another program has the keys
        used = Used(desk)                                                    # as the app opens it

        def hands() -> None:
            """The dialog's own button for a new folder, its name, Return for the name; then Return for the folder."""
            _layer, left, top, _width, height = used.seen["layer and place"][0]  # where the dialog stands
            desk.click(left + NEW_FOLDER[0], top + height - NEW_FOLDER[1]), time.sleep(1.5)  # it asks for the name
            picture(desk, "a name asked for")                                # as a person sees it
            desk.type("made new"), desk.press("enter"), time.sleep(1.5)      # made
            picture(desk, "a folder made"), desk.press("enter")              # chosen
        answer, how = asyncio.run(used.answered(str(home), hands))           # what the app gets
        story.fact("made in it", {"answer": answer, "how": how, "on the disk": os.listdir(home)})  # as it went
        if answer != str(home / "made new"):                                 # another, or none
            raise NotSo(f"chosen: {answer!r}")                               # said


def gone_with_the_backend(story: Story, desk: Desk) -> None:
    """The dialog goes when the backend closes it, and when the backend is killed."""
    with story.step("the backend closes the dialog: its window goes"):       # its stop, or the bound
        used = Used(desk)                                                    # as the app opens it
        answer, how = asyncio.run(used.answered(str(Path.home()), lambda: None))  # nobody answers
        time.sleep(1.0), picture(desk, "closed by the backend")              # the screen without it
        story.fact("closed by the backend", {"answer": answer, "how": how, "left": left(desk)})  # none
        if answer is not None or how != "closed" or left(desk):              # something stayed
            raise NotSo(f"left on the screen: {left(desk)}")                 # said
    with story.step("the backend is killed: the dialog goes"):               # only the helper's input ends then
        child = subprocess.Popen([*helper_argv("folder-dialog"), str(Path.home())], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)  # as the adapter starts it
        Used(desk).shown(lambda: child.poll() is not None)                   # its window is there
        out, err = child.communicate(timeout=20)                             # the input closes
        story.fact("its backend killed", {"code": child.returncode, "out": out, "err": err, "left": left(desk)})
        if child.returncode != helper.CANCELLED or left(desk):               # something stayed
            raise NotSo(f"left on the screen: {left(desk)}")                 # said


# ---- packaged ---------------------------------------------------------------------------------------------------------
def packaged(story: Story, desk: Desk) -> None:
    """The app, built here and unpacked: its own program is the helper; the folder button of its window."""
    with story.step("the app is built on this machine"):                     # nothing else can be said without it
        with open(OUT / "build.txt", "wb") as said:                          # its words
            code = subprocess.run([sys.executable, str(ROOT / "packaging" / "native.py"), "--folder"], cwd=ROOT,
                                  stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, timeout=600).returncode
        if code:                                                             # not whole
            raise NotSo((OUT / "build.txt").read_text(encoding="utf-8", errors="replace")[-2000:])  # its reasons
    found = sorted((ROOT / "packaging" / "out" / "native" / "packages").glob("*/*.app"))  # the unpacked one
    if not found:                                                            # nothing to use
        return                                                               # said above
    place = story_macos.Place.of(found[0], json.loads((ROOT / "product.json").read_text(encoding="utf-8")))  # there
    folders_chosen(story, desk, {"plain": "made up"}, (str(place.client), "--helper", "folder-dialog"), " (packaged)")  # its program
    made = world.prepared(Path.home(), hosted.env().app_dirs().config, None)  # a made-up Claude Code, a checkout
    person = story_macos.Person(story, place, made, OUT / "pictures")        # at this machine
    with story.step("the folder button of the packaged app's window opens the system's dialog"):  # as a person
        asyncio.run(button_pressed(story, person))                           # its answer in the form
    for process in person.running():                                         # the app, its helpers
        os.kill(process.pid, 15)                                             # this run's own


async def button_pressed(story: Story, person: "story_macos.Person") -> None:
    """The new session's form: a folder typed, its button pressed, the dialog answered by Return."""
    person.opened(f"{story_macos.SWITCH}{story_macos.PORT}")                 # driven through its debugging port
    await story_macos.ready(person)                                          # its page
    await steps.pressed(person.page, steps.NEW)                              # «New session»
    await steps.folder_typed(person.page, person.world.folder)               # where the dialog opens
    await steps.pressed(person.page, BROWSE)                                 # the button
    end, sheets = time.monotonic() + SHOWN_S, ""                             # bounded
    while time.monotonic() < end and sheets not in ("1", "2"):               # until it is over the window
        await asyncio.sleep(0.4)                                             # a pause
        sheets = await asyncio.to_thread(script, SHEET.format(name=person.place.name))  # counted
    await asyncio.sleep(1.0)                                                 # it has settled
    await asyncio.to_thread(picture, person.desk, "the packaged window")     # as a person sees it
    await asyncio.to_thread(person.desk.press, "enter")                      # the folder it opened at
    shown = await until(person.page.page, f"!({steps.OPEN}) && {steps.VALUE}", 15.0)  # taken, as the person reads it
    story.fact("the packaged window", {"sheets": sheets, "in front": person.desk.in_front(), "the folder": shown})
    if shown != "~/code/app":                                                # another folder
        raise NotSo(f"the form has {shown!r}")                            # said
    await person.page.stop()                                                 # our side of the page


def main(argv: "list[str]") -> int:
    """Every step, one after the other."""
    if os.environ.get("GITHUB_ACTIONS") != "true":                           # somebody's own machine
        print("lab_dialog: only on a machine of the lab: it takes the screen and the keyboard", file=sys.stderr)  # said
        return 2                                                             # nothing was done
    story, desk = Story(OUT), Desk("osascript")                              # nothing said yet; the screen
    if reached(story, desk):                                                 # the keys arrive: a minute well spent
        folders_chosen(story, desk, NAMES)                                   # Return, and the spelling
        cancelled(story, desk)                                               # Esc
        made_in_it(story, desk)                                              # a new folder
    gone_with_the_backend(story, desk)                                       # nothing is left behind
    if argv == ["--packaged"]:                                               # asked for
        packaged(story, desk)                                                # the built app
    print((OUT / "SUMMARY.txt").read_text(encoding="utf-8"), flush=True)     # all of it once more
    return 0 if story.whole else 1                                           # every step went


if __name__ == "__main__":                                                   # run by its name
    sys.exit(main(sys.argv[1:]))                                             # its code
