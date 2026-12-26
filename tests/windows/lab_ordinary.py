"""The checks for a person's own PC (`folder.py`, `pc.py`) and the whole app, run by an account that is no
administrator: most people are none. The account is made for each run, signs in once, and is removed after it: for a
machine that is thrown away."""
import ctypes                                                                # a program started by another account
import faulthandler                                                          # the bound of a check, taken away
import os                                                                    # what everybody can read; a password
import subprocess                                                            # the account
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

from ade.adapters.windows import process, winapi                             # a program, held
from tests.windows import folder                                             # the folder for a person's PC
from tests.windows.boxes import watched                                      # what a person is asked in a box
from tests.windows.lab_start import claude, downloads                        # noqa: F401  a made-up one; the archives

ROOT = Path(__file__).resolve().parents[2]                                   # the repository
ACCOUNT, OPEN = "haides-check", Path(os.environ["PUBLIC"], "haides")         # an ordinary one; what both can read


def by_an_ordinary_account(line: str, where: Path, seconds: int) -> int:
    """Run `line` in `where` as `ACCOUNT`, with a profile of its own; its exit code. The account is made for this run
    and removed after it."""
    secret = f"Mu-1{os.urandom(4).hex()}"                                    # short enough for the tool to ask nothing
    subprocess.run(["net", "user", ACCOUNT, secret, "/add"], check=True, capture_output=True)  # an ordinary one
    try:
        for place, right in ((OPEN, "F"), (ROOT, "RX")):                     # its own folder; the app, to be run
            subprocess.run(["icacls", str(place), "/grant", f"{ACCOUNT}:(OI)(CI){right}", "/t", "/q"], check=True,
                           capture_output=True)                              # what the system would give its owner
        how = winapi.StartupInfo(size=winapi.StartupInfo.attributes.offset, flags=1)  # a window that is not shown
        made, words = winapi.ProcessInfo(), ctypes.create_unicode_buffer(line)  # its place; as the call wants it
        call = ctypes.WinDLL("advapi32", use_last_error=True).CreateProcessWithLogonW  # signs it in, then starts
        if not call(ACCOUNT, ".", secret, 1, None, words, 0, None, str(where), ctypes.byref(how), ctypes.byref(made)):
            raise ctypes.WinError(ctypes.get_last_error())                   # the system's words
        held = process.Held(made.process, made.pid)                          # until it ends
        assert held.ended_within(seconds * 1000), f"no end within {seconds} s"  # a failure, not a hang
        return held.exit_code()                                              # its own
    finally:
        subprocess.run(["net", "user", ACCOUNT, "/delete"], capture_output=True)  # gone


def test_a_box_of_that_account_would_be_seen():
    # Catches: the two checks below calling it quiet while a box nobody looked for stood on the screen.
    faulthandler.cancel_dump_traceback_later()                               # its first sign-in takes a while
    OPEN.mkdir()                                                             # what it may read and write
    script = ("import ctypes, os, threading; threading.Timer(3, os._exit, (0,)).start(); "  # it goes by itself
              "ctypes.windll.user32.MessageBoxW(0, 'made up', 'a made-up box', 0)")  # a box, from that account
    with watched() as asked:                                                 # as below
        assert by_an_ordinary_account(f'"{sys.executable}" -c "{script}"', OPEN, 60) == 0  # to its end
    assert asked == {"a made-up box"}                                        # by its title, and no other


def test_an_account_that_is_no_administrator_can_do_all_of_it(downloads):
    # Catches: a part of the app, or a check of it, that works for an administrator alone: most people are none.
    faulthandler.cancel_dump_traceback_later()                               # longer than a check may take here
    folder.made(downloads, OPEN / "win-check")                               # another copy, where it can read
    python = OPEN / "win-check" / "python" / "python.exe"                    # the folder's own: nobody else's is there
    path = claude(OPEN / "bin", python)                                      # its Claude Code
    line = (f'cmd.exe /d /s /c "set "PATH={path};%PATH%" & whoami /groups > groups.txt & "{python}" -X utf8 -m '
            f'tests.windows.pc "{OPEN}\\report.md" --yes > said.txt 2>&1"')  # both parts, with nobody to ask
    with watched() as asked:                                                 # is there a question besides the page's?
        code = by_an_ordinary_account(line, OPEN, 400)                       # to its end
    groups, said = (Path(OPEN, name).read_text("utf-8", "replace") for name in ("groups.txt", "said.txt"))  # as printed
    print(said, (OPEN / "report.md").read_text("utf-8"), f"code {code}")     # what a person would see, and bring back
    assert "S-1-5-32-544" not in groups and "S-1-5-32-545" in groups         # no administrator, an ordinary user
    assert code == 0 and "NOT OK" not in said and "not run" not in said and not asked, asked  # every step, and no box


def test_the_whole_app_for_an_account_that_is_no_administrator():
    # Catches: a start, a session or an end of the app that needs an administrator.
    faulthandler.cancel_dump_traceback_later()                               # longer than a check may take here
    line = (f'cmd.exe /d /s /c "set PYTHONIOENCODING=utf-8& "{sys.executable}" -m tests.windows lab_app '
            f'> "{OPEN}\\app.txt" 2>&1"')                                    # as the lab runs it
    with watched() as asked:                                                 # does the app ask something in a box?
        code = by_an_ordinary_account(line, ROOT, 200)                       # to its end
    said = Path(OPEN, "app.txt").read_text("utf-8", "replace")               # each step, with its time
    print(said[-9000:], f"code {code}")                                      # part of the answer
    assert code == 0 and "pass  lab_app.py" in said and not asked, asked     # all of it, and no box
