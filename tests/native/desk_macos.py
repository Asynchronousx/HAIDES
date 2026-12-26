"""A person's hands and eyes on the second host: keys given through the system's own «System Events», the mouse by its
own events; the whole screen in a picture; the windows, the menus and the Dock as the system tells them to a program that
helps a person; the processes, and the folder each stands in; what Gatekeeper and a signature say of an app.

Asked of the system itself, by the programs it ships (`screencapture`, `osascript`, `ps`, `lsof`, `spctl`, `codesign`)
and its documented calls (`https://developer.apple.com/documentation/coregraphics/quartz-event-services`)."""
from __future__ import annotations

import ctypes                                                                # the mouse
import subprocess                                                            # the system's programs
import time                                                                  # a person's pace
from dataclasses import dataclass                                            # a process
from pathlib import Path                                                     # files
from typing import Callable                                                  # what is done with the button down

SERVICES = "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"  # the mouse's events
MOVED, DOWN, DRAGGED, UP = 5, 1, 6, 2                                        # the mouse's events by number, its left button's
CODES = {"enter": 36, "esc": 53, "tab": 48}                                  # keys that are no letter
WAITS: "list[str]" = []                                                      # why no script is answered on this machine, once known
HELD = {"cmd": "command down", "shift": "shift down", "alt": "option down", "ctrl": "control down"}  # held with one
ENTRIES = """tell application "System Events" to tell process "{name}"
set said to ""
repeat with one in menu bar items of menu bar 1
set said to said & "[" & (name of one) & "] "
if (count of menus of one) > 0 then
repeat with entry in menu items of menu 1 of one
set held to ""
try
set held to " (" & (value of attribute "AXMenuItemCmdModifiers" of entry) & (value of attribute "AXMenuItemCmdChar" of entry) & ")"
end try
if name of entry is not missing value then set said to said & (name of entry) & held & " | "
end repeat
end if
end repeat
return said
end tell"""                                                                  # every menu, its entries, their keys


class Point(ctypes.Structure):
    """A place of the screen (`CGPoint`)."""
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]              # from the upper left


@dataclass(frozen=True)
class Process:
    """A process, as the system lists it."""
    pid: int                                                                 # its number
    parent: int                                                              # who started it
    line: str                                                                # its program and its words


LOGOUT = """ObjC.import('AppKit');
const code = (word) => [...word].reduce((sum, one) => sum * 256 + one.charCodeAt(0), 0), kind = $.NSAppleEventDescriptor;
const event = kind.appleEventWithEventClassEventIDTargetDescriptorReturnIDTransactionID(code('aevt'), code('quit'),
  kind.descriptorWithProcessIdentifier({pid}), -1, 0);
event.setAttributeDescriptorForKeyword(kind.descriptorWithTypeCode(code('rlgo')), code('why?'));
const why = Ref(), said = event.sendEventWithOptionsTimeoutError(1, 5, why);
said.isNil() ? 'not sent: ' + ObjC.unwrap(why[0].localizedDescription) : 'sent'"""  # `kAEQuitReason`: `kAEReallyLogOut`; no reply


def told(*words: str, limit_s: float = 60.0) -> str:
    """What one of the system's programs prints, both ways; never an error: its words are the answer."""
    ran = subprocess.run(words, capture_output=True, text=True, errors="replace", timeout=limit_s, stdin=subprocess.DEVNULL)
    said = "\n".join(text.strip() for text in (ran.stdout, ran.stderr) if text.strip())  # both ways
    return said if ran.returncode == 0 else f"[code {ran.returncode}] {said}"  # and how it ended


def script(text: str) -> str:
    """What a script of the system's own language answers; `OSError` with its words when it may not or cannot. One that
    never answers waits for a person, who is not here: then no other is asked, since the machine is paid by the minute."""
    if WAITS:                                                                # one waited already
        raise OSError(WAITS[0])                                              # said again, at once
    try:
        ran = subprocess.run(["osascript", "-e", text], capture_output=True, text=True, timeout=45)  # asked
    except subprocess.TimeoutExpired:                                        # the system asks a person whether it may
        WAITS.append(f"osascript: no answer in 45 s: the system asks a person first ({text[:80]}…)")  # from now on
        raise OSError(WAITS[0]) from None                                    # said
    if ran.returncode:                                                       # refused, or nothing there
        raise OSError(f"osascript: {ran.stderr.strip()[:600]}")              # its words
    return ran.stdout.strip()                                                # its answer


class Desk:
    """The screen, the keyboard, the mouse, for the application `name`."""

    def __init__(self, name: str):
        """The mouse's calls, their types."""
        self.name, self.mouse = name, ctypes.CDLL(SERVICES)                  # as the system names it
        self.mouse.CGEventCreateMouseEvent.restype = ctypes.c_void_p         # an event
        self.mouse.CGEventCreateMouseEvent.argtypes = (ctypes.c_void_p, ctypes.c_uint32, Point, ctypes.c_uint32)  # of it
        self.mouse.CGEventPost.argtypes = (ctypes.c_uint32, ctypes.c_void_p)  # given to the system

    # ---- the screen ---------------------------------------------------------------------------------------------
    def picture(self, path: Path) -> Path:
        """The whole screen, as a person sees it."""
        path.parent.mkdir(parents=True, exist_ok=True)                       # the pictures' folder
        said = told("screencapture", "-x", str(path))                        # without its sound
        if not path.is_file():                                               # it may not
            raise OSError(f"no picture of the screen: {said}")               # its words
        return path                                                          # where it is

    # ---- the hands ----------------------------------------------------------------------------------------------
    def press(self, key: str, *held: str) -> None:
        """One key with others held: `press("q", "cmd")`."""
        using = f" using {{{', '.join(HELD[name] for name in held)}}}" if held else ""  # in its language
        what = f"key code {CODES[key]}" if key in CODES else f'keystroke "{key}"'  # a named one, or a letter
        script(f'tell application "System Events" to {what}{using}'), time.sleep(0.3)  # answered

    def switch(self) -> None:
        """The box of the sessions, by its key."""
        self.press("tab", "ctrl")                                            # Control there as well

    def type(self, text: str) -> None:
        """A text, by the keyboard; no quotes in it."""
        script(f'tell application "System Events" to keystroke "{text}"'), time.sleep(0.3)  # every letter

    def click(self, x: float, y: float) -> None:
        """A press of the mouse at a place of the screen."""
        for kind in (MOVED, DOWN, UP):                                       # there, pressed, let go
            self._mouse(kind, x, y), time.sleep(0.12)                        # a hand's pace

    def carry(self, start: "tuple[float, float]", end: "tuple[float, float]", held: "Callable[[], None]") -> None:
        """The button pressed at `start`, the mouse moved to `end` in steps, `held()` called there, the button let go."""
        for kind in (MOVED, DOWN):                                           # onto it, pressed
            self._mouse(kind, *start), time.sleep(0.2)                       # a hand's pace
        for step in range(1, 41):                                            # not in one leap
            at = [one + (other - one) * step / 40 for one, other in zip(start, end)]  # along the line
            self._mouse(DRAGGED, *at), time.sleep(0.02)                      # moved with the button down
        time.sleep(0.4), held()                                              # what a person sees then
        self._mouse(UP, *end), time.sleep(0.3)                               # let go

    def _mouse(self, kind: int, x: float, y: float) -> None:
        """One event of the mouse at a place of the screen."""
        event = self.mouse.CGEventCreateMouseEvent(None, kind, Point(x, y), 0)  # its left button
        self.mouse.CGEventPost(0, event)                                     # as the hardware gives it

    # ---- the application ----------------------------------------------------------------------------------------
    def windows(self) -> str:
        """The application's windows: name, place, size."""
        return script(f'tell application "System Events" to tell process "{self.name}" to get {{name, position, size}} '
                      "of windows")

    def box(self) -> "tuple[int, int, int, int]":
        """Where its first window stands: left, top, width, height."""
        said = script(f'tell application "System Events" to tell process "{self.name}" to get {{position, size}} of window 1')
        left, top, width, height = (int(part) for part in said.replace(" ", "").split(","))  # four numbers
        return left, top, width, height                                      # in points

    def called(self, title: str) -> "tuple[int, int, int, int] | None":
        """Where its window with that title stands: left, top, width, height; None: it has none."""
        said = script(f'tell application "System Events" to tell process "{self.name}"\nif not (exists window "{title}") then '
                      f'return ""\nreturn {{position, size}} of window "{title}"\nend tell')  # by its name
        return tuple(int(part) for part in said.replace(" ", "").split(",")) if said else None  # four numbers

    def corner(self, _window: object) -> None:
        """Where a window's page begins is not told here: the page knows it (`steps.corner`)."""

    def bring(self, _window: object) -> None:
        """The application in front, with the window that was opened last."""
        script(f'tell application "System Events" to set frontmost of process "{self.name}" to true'), time.sleep(0.4)  # all of it

    def close_pressed(self, title: str) -> None:
        """The button that closes the window with that title, pressed."""
        self.click(*self.closer(f'window "{title}"'))                        # its red one

    def close_by_key(self, _title: str) -> None:
        """The key that closes the window in front."""
        self.press("w", "cmd")                                               # its menu's own

    def closer(self, window: str = "window 1") -> "tuple[int, int]":
        """The middle of the button that closes its first window, or the one named."""
        said = script(f'tell application "System Events" to tell process "{self.name}" to tell (value of attribute '
                      f'"AXCloseButton" of {window}) to get {{position, size}}')  # the system's own
        left, top, width, height = (int(part) for part in said.replace(" ", "").split(","))  # four numbers
        return left + width // 2, top + height // 2                          # to be pressed

    def buttons(self) -> str:
        """The system's own buttons of its first window: what each is, where it stands."""
        return script(f'tell application "System Events" to tell process "{self.name}" to get {{description, position, size}} '
                      "of buttons of window 1")                              # close, zoom, minimise

    def menus(self) -> str:
        """Every menu of the application, its entries, their keys."""
        return script(ENTRIES.format(name=self.name))                        # as the system tells them

    def choose(self, menu: str, entry: str) -> None:
        """An entry of one of the application's menus, pressed."""
        script(f'tell application "System Events" to tell process "{self.name}" to click menu item "{entry}" of menu 1 '
               f'of menu bar item "{menu}" of menu bar 1')                   # as with the mouse

    def in_dock(self) -> bool:
        """The application stands in the Dock."""
        return self.name in script('tell application "System Events" to tell process "Dock" to get name of UI elements of list 1')

    def icon_says(self, _picture: Path) -> str:
        """The number on the application's icon in the Dock, as the Dock tells it; empty for none."""
        said = script('tell application "System Events" to tell process "Dock" to get value of attribute "AXStatusLabel" of UI '
                      f'element "{self.name}" of list 1')                    # what a screen reader is told
        return "" if said == "missing value" else said                       # its own word for nothing

    def press_in_dock(self) -> None:
        """A press on the application's icon in the Dock."""
        script(f'tell application "System Events" to tell process "Dock" to click UI element "{self.name}" of list 1')

    def quit_in_dock(self) -> None:
        """«Quit» in the menu of the application's icon in the Dock."""
        script(f'tell application "System Events" to tell process "Dock" to tell UI element "{self.name}" of list 1\n'
               'perform action "AXShowMenu"\ndelay 1\nclick menu item "Quit" of menu 1\nend tell')  # opened, chosen

    def logout_told(self, pid: int) -> str:
        """The application asked to quit as at a logout: the same event, with that reason; whether it was sent."""
        return told("osascript", "-l", "JavaScript", "-e", LOGOUT.replace("{pid}", str(pid)), limit_s=20.0)  # by the system

    def in_front(self) -> str:
        """The application that has the keys."""
        return script('tell application "System Events" to get name of first process whose frontmost is true')  # its name

    def title(self, name: str) -> str:
        """What the first window of an application says of itself."""
        return script(f'tell application "System Events" to tell process "{name}" to get name of window 1')  # its bar's

    # ---- the processes ------------------------------------------------------------------------------------------
    def processes(self, under: "Path | None" = None) -> "list[Process]":
        """Every process; those whose program lies under a folder when one is given."""
        rows = [line.split(None, 2) for line in told("ps", "-axww", "-o", "pid=,ppid=,command=").splitlines()]  # as listed
        found = [Process(int(row[0]), int(row[1]), row[2]) for row in rows if len(row) == 3]  # each
        return [process for process in found if under is None or process.line.startswith(f"{under}/")]  # those asked for

    def folder_of(self, pid: int) -> str:
        """The folder a process stands in."""
        said = told("lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn").splitlines()  # one line each
        return next((line[1:] for line in said if line.startswith("n")), f"not told: {said}")  # its own
