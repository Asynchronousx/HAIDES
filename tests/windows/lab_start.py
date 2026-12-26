"""The folder for a person's own PC (`folder.py`), made on this machine and used as its first page says, over a made-up
Claude Code: the page's own line pasted into PowerShell, Enter at the one question, a key at the end; and what is left
behind afterwards. It writes on the Desktop: for a machine that is thrown away.
"""
import asyncio                                                               # the window is told on a loop
import faulthandler                                                          # the bound of a check, taken away
import os                                                                    # the places a program could write in
import shutil                                                                # the made-up program's text
import subprocess                                                            # pip
import sys                                                                   # this interpreter
import time                                                                  # how long a person waits
import urllib.request                                                        # the one download pip does not know
from pathlib import Path                                                     # folders

import pytest                                                                # the folder, made once

from ade.adapters.windows.env import WinEnv                                  # a program's variables
from tests.windows import folder                                             # under test
from tests.windows.boxes import watched                                      # what a person is asked in a box
from tests.windows.pc import Look                                            # a window, its questions answered
from tests.windows.programs import program                                   # a real `claude.exe` that runs a script

HERE = Path(__file__).resolve().parent                                       # beside this file
HOME = Path(os.environ["USERPROFILE"])                                       # this machine's account
PAGE = (("leave this part out:", "\r"), ("Press any key", " "), ("PS ", None))  # what is waited for → the key then


@pytest.fixture(scope="module")
def downloads(tmp_path_factory):
    """The archives, each from its publisher."""
    place = tmp_path_factory.mktemp("downloads")                             # a folder of their own
    urllib.request.urlretrieve(folder.PYTHON_AT, place / folder.PYTHON)      # python.org's
    names = ["==".join(name.split("-")[:2]) for name in folder.SUMS if name != folder.PYTHON]  # as pip writes them
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary", ":all:", "-d",
                    str(place), *names], check=True)                         # PyPI's; the sums are looked at later
    return place                                                             # all of them


def claude(place: Path, python: "str | Path" = sys.executable) -> str:
    """A made-up `claude.exe` in a new folder `place`, run by `python`; that folder, for the PATH."""
    place.mkdir(parents=True), shutil.copyfile(HERE / "fake_claude.py", place / "made.py")  # its sessions beside it
    program(place, "claude", place / "made.py", python)                      # a real program
    return str(place)                                                        # first on the PATH


def there() -> "set[str]":
    """Every file and folder of this account, but those of the checks themselves."""
    return {str(path) for path in HOME.rglob("*") if "pytest-of-" not in str(path)}  # this one's own


async def used(line: str, env: "dict[str, str]") -> None:
    """A PowerShell window, `line` pasted into it, and each question answered."""
    window, begun, keys = Look(), time.monotonic(), line + "\r"              # nothing typed yet
    await window.pty.open(["powershell.exe", "-NoLogo"], str(HOME), env, 120, 40)  # as from the Start menu
    await window.quiet()                                                     # its prompt
    for words, then in PAGE:                                                 # what the first page says
        seen = len(window.output)                                            # what is drawn from here on
        window.pty.feed_pty(keys.encode())                                   # typed
        while words.encode() not in window.output[seen:] and time.monotonic() - begun < 400:  # not yet
            await asyncio.sleep(0.2)                                         # the window's turn
        print(f"«{words}» after {time.monotonic() - begun:.0f} s")           # how long a person waits for it
        assert words.encode() in window.output[seen:], window.output[-3000:].decode("utf-8", "replace")  # what stands
        keys = then                                                          # the next answer
    await window.close()                                                     # done


def test_the_folder_does_what_its_first_page_says(tmp_path, downloads):
    # Catches: a line of the page that PowerShell refuses, a question the page does not explain, a folder that lacks a
    # file, a check that fails there for a reason of its own, or anything left on the person's PC.
    faulthandler.cancel_dump_traceback_later()                               # longer than a check may take here
    place, temp = HOME / "Desktop" / "win-check", tmp_path / "temp"          # where the page says; the PC's own
    (HOME / "Desktop").mkdir(exist_ok=True), temp.mkdir()                    # both there
    print("the folder's sum:", folder.made(downloads, place))                # the same as that of the person's
    text = (place / "READ ME FIRST.txt").read_text("ascii")                  # the first page
    line = next(one for one in text.splitlines() if one.startswith("& "))    # to be pasted, whole
    env = WinEnv().pty_environment()                                         # this account's
    env = {**env, "PATH": f"{claude(tmp_path / 'bin')};{env['PATH']}", "TEMP": str(temp), "TMP": str(temp)}
    before = there()                                                         # as the PC was
    with watched() as asked:                                                 # is there a question besides the page's?
        asyncio.run(used(line, env))                                         # as a person does it
    report = (place / "report.md").read_text("utf-8")                        # what is brought back
    print(report[:report.index("\n## ")])                                    # its table
    new = {one for one in there() - before if not one.startswith(str(place))}  # beside the folder itself
    print("new in the account's folders:", *sorted(new), sep="\n  ")         # PowerShell keeps files of its own
    print("in the folder:", sorted({path.name for path in place.iterdir()}))  # its own
    assert "NOT OK" not in report and "not run" not in report and not asked, asked  # every step, and no box
    assert not list(temp.iterdir()) and not [one for one in new if "haides" in one.lower() or "pytest" in one.lower()]
