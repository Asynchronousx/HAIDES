"""What `git` is on this system where Apple's developer tools are not there: who answers, whether a window of the system
opens, and what tells it without opening one; and what the app makes of it: a session's Files section and its Diff tab,
read again every two seconds, with no such window.

    .venv/bin/python -m tests.macos.lab_git

For a machine that is thrown away afterwards, and for no other: it moves the developer tools aside, asks, and puts them
back. It judges the app's part alone (exit code 1 when a window opened, or a sentence is not the app's); the rest of what
it prints is read by whoever builds the reader's half for this system."""
from __future__ import annotations

import asyncio                                                               # the app's own reads
import os                                                                    # what is there; the environment
import subprocess                                                            # the system's programs
import sys                                                                   # the exit code
import tempfile                                                              # a made-up checkout
import time                                                                  # how long each takes; a window's start
from pathlib import Path                                                     # the tools' places

from tests.contract.followed import Followed, checkout                       # a session's Files section, as the app has it
from tests.native.facts_macos import manual                                  # a manual's page, as text
from tests.usecases.test_no_git import SENTENCE                              # what the app says then

LINK = "/var/db/xcode_select_link"                                           # the chosen tools, a link of the system's
WINDOW = "Install Command Line Developer Tools"                              # the system's own window, by its program
AWAY = ".away"                                                               # added to a name, and taken off again


def asked(*words: str, env: "dict[str, str] | None" = None) -> None:
    """One program, its answer and how long it took, printed."""
    begun = time.monotonic()                                                 # from here
    try:
        ran = subprocess.run(words, capture_output=True, text=True, errors="replace", timeout=30, stdin=subprocess.DEVNULL,
                             env={**os.environ, **(env or {})})              # bounded
        said, code = " / ".join((ran.stdout + ran.stderr).split("\n")).strip(" /"), ran.returncode  # on one line
    except (OSError, subprocess.TimeoutExpired) as error:                    # not there, or never an answer
        said, code = f"{type(error).__name__}: {error}", "none"              # as it came
    told = " ".join(f"{name}={value}" for name, value in (env or {}).items())  # what was set for it
    print(f"  {told} {' '.join(words)}".rstrip(), f"-> code {code} in {1000 * (time.monotonic() - begun):.0f} ms: {said[:700]}")


def window() -> str:
    """The system's window that offers the tools: its processes now, or nothing."""
    ran = subprocess.run(["pgrep", "-fl", WINDOW], capture_output=True, text=True)  # by its program's name
    return ran.stdout.strip()                                                # one line each


def tools() -> "list[Path]":
    """Every place that holds developer tools."""
    apps = sorted(Path("/Applications").glob("Xcode*.app"))                  # the large ones
    return [*apps, *(one for one in [Path("/Library/Developer/CommandLineTools")] if one.exists())]  # and the small


def moved(places: "list[Path]", back: bool = False) -> None:
    """Each place aside, or back where it was; the chosen one forgotten, or chosen again."""
    for place in places:                                                     # a rename each: at once
        names = [str(place), str(place) + AWAY]                              # here, and aside
        subprocess.run(["sudo", "-n", "mv", *(reversed(names) if back else names)], check=True)  # no question asked


async def app(folder: Path) -> "tuple[str, dict]":
    """The app's part, for twelve seconds: the Diff tab's own line, read again every two, and the names in Files."""
    async with Followed(folder) as one:                                      # selected, watched
        for _ in range(6):                                                   # as the slower tick does
            panel = await one.changes.groups(one.row)                        # the Diff tab
            await asyncio.sleep(2)                                           # a pause
        print("  the Diff tab:", panel["label"], panel["notes"], "\n  Files:", one.shown())  # part of the answer
        return panel["label"], one.shown()                                   # judged below


def without(folder: Path) -> bool:
    """The same questions with no tools on the machine; whether the app's part went as it should."""
    print("the window, before anything asked:", window() or "none")          # none
    label, files = asyncio.run(app(folder))                                  # first: nobody else has asked for git yet
    print("the window, after twelve seconds of the app:", window() or "none")  # the question of it all
    right = label == SENTENCE and files[""] == ["Readme.md", "a.txt", "docs", "src"] and not window()  # and no more
    asked("xcode-select", "-p"), time.sleep(3)                               # does this open it?
    print("the window, after `xcode-select -p`:", window() or "none")        # part of the answer
    for env in ({"DEVELOPER_DIR": "/nowhere"}, {"DEVELOPER_DIR": "/Library/Developer/CommandLineTools"}):  # a place said
        asked("/usr/bin/git", "--version", env=env), time.sleep(3)           # does the stand-in ask then?
        print("the window, after that:", window() or "none")                 # part of the answer
    asked("/usr/bin/git", "--version"), time.sleep(5)                        # as an app that finds it on the PATH
    print("the window, after `/usr/bin/git --version`:", window() or "none")  # there: so the line above can see it
    asked("/usr/bin/git", "rev-parse", "--show-toplevel"), time.sleep(2)     # a second time
    print("the window, after a second one:", window() or "none")             # one more, or the same
    subprocess.run(["pkill", "-f", WINDOW])                                  # closed: nobody answers it here
    asked("/usr/bin/python3", "--version"), time.sleep(3)                    # another stand-in
    print("the window, after `/usr/bin/python3`:", window() or "none")       # the same way
    subprocess.run(["pkill", "-f", WINDOW])                                  # closed
    return right                                                             # the app's part


def main() -> int:
    """With the tools, without them, and with them again."""
    asked("sw_vers", "-productVersion"), asked("which", "-a", "git"), asked("ls", "-l", "/usr/bin/git", LINK)
    asked("otool", "-L", "/usr/bin/git"), asked("xcode-select", "-p"), asked("/usr/bin/git", "--version")  # as it is now
    asked("/usr/bin/git", "--version"), asked("xcrun", "--find", "git")      # a second time: how long the stand-in takes
    page = manual("xcode-select")                                            # the system's own page
    print("man xcode-select:\n" + "\n".join(line for line in page.splitlines() if line.strip())[:5200])  # its words
    folder = checkout(Path(os.path.realpath(tempfile.mkdtemp(prefix="lab-git-"))) / "app")  # made while git is there
    os.environ["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"                     # a Mac on which nothing else was installed
    places, chosen = tools(), os.readlink(LINK) if os.path.islink(LINK) else ""  # what is moved; what was chosen
    print("\n--- without the tools: moved aside:", *(place.name for place in places), "; chosen before:", chosen or "none")
    moved(places)                                                            # aside
    subprocess.run(["sudo", "-n", "rm", "-f", LINK], check=True)             # nothing chosen
    try:
        right = without(folder)                                              # asked
    finally:                                                                 # whatever came
        moved(places, back=True)                                             # in their places
        if chosen:                                                           # one was chosen
            subprocess.run(["sudo", "-n", "xcode-select", "--switch", chosen], check=True)  # again
    print("\n--- with them again"), asked("xcode-select", "-p"), asked("/usr/bin/git", "--version")  # as before
    label, _ = asyncio.run(app(folder))                                      # the tools' own git answers
    right = right and label == "no changes yet on main"                      # nothing was changed
    print("\nthe app without git, and with it again:", "RIGHT" if right else "NOT RIGHT")  # in one word
    return 0 if right else 1                                                 # and by its code


if __name__ == "__main__":                                                   # `python -m tests.macos.lab_git`
    sys.exit(main())                                                         # once
