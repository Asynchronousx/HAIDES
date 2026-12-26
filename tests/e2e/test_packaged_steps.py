"""The steps that `tests/native/lab_packaged.py` takes in the packaged app on the second and the third host, taken here in
the app from source: a real backend started as a window starts it, over the two made-up coding CLIs of those runs, in
Chrome. Two lives of the backend, with two or three windows one after the other, as on the second host, where a closed
window ends nothing; the last of each asks before it closes. What this holds to is the page's own controls and the made-up
programs: a change of either is seen here, not on a machine that is paid by the minute."""
import asyncio                                                               # the backend's process, the browser
import shutil                                                                # a folder of this test's own, at the end
import subprocess                                                            # the made-up programs, asked at the end
import sys                                                                   # this interpreter
import tempfile                                                              # a folder with a short path
from contextlib import contextmanager                                        # the person, for as long as a block lasts
from pathlib import Path                                                     # the home
from types import SimpleNamespace                                            # who does it, as far as a story asks

import pytest                                                                # the browser's mark

from tests.desktop_rig import app_dirs, never_left, own_folders              # the test's own folders
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_closing_page import ASK, with_window                     # a window that asks, made up
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import begins, closing, looks, other_cli, steps, world                    # under test
from tests.native.said import Story                                          # what a run says
from tests.shell_rig import ended_by_eof, next_address, shell_env, stand_in_shell, started  # a window's backend

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PATHED = "\n".join(("#!/bin/sh", ": > {mark}", 'export PATH="$HOME/.local/bin:$PATH"',  # the person's own login shell
                    "[ $# -lt 4 ] && exec /bin/sh", "shift 3", '/bin/sh -c "$1"', ""))  # for the tab; asked for a line
LINE = "how are you"                                                         # typed in the session
HOST = "(window.adeHost = { chooseFolder: (at) => new Promise((done) => { window.__done = () => done({ path: at }); }) }, 1)"
CHOSEN = "typeof window.__done === 'function' && (window.__done(), 1)"       # «choose», in the dialog of that window


async def window(app, address: str, tmp_path, name: str, use) -> object:
    """One window on the backend `app`: its page in Chrome, `use(person)`, and its end, the backend left running."""
    person = AutoPerson(address, tmp_path / "evidence", tmp_path / f"profile-{name}")  # its page
    try:
        await person.start()                                                 # Chrome
        assert await person.wait_ready()                                     # the first state drawn
        await person.shot(f"{name}-opened")                                  # what a person sees first
        return await use(person)                                             # its steps
    finally:
        await person.shot(f"{name}-left")                                    # and last, also of a step that failed
        await person.stop()                                                  # its page is gone


async def life(env, tmp_path, *windows) -> list:
    """One life of the backend, with each of `windows` (its name, its steps) in turn: a later one asks the backend for
    an address of its own, as the Dock's icon makes the window do."""
    app, done = await started(env, "-m", "ade", "--shell"), []               # as the window starts it
    try:
        for name, use in windows:                                            # one after the other
            if done:                                                         # it is running
                app.stdin.write(b"address\n")                                # the window's own word
                await app.stdin.drain()                                      # asked
            done.append(await window(app, await next_address(app.stdout), tmp_path, name, use))  # its steps' answer
        return done                                                          # each one's
    finally:
        code, _out, err = await ended_by_eof(app)                            # as when the app is quit
        await never_left(app)                                                # killed if it hangs
        assert (code, err) == (0, "")                                        # a clean end


async def folder_chosen(person, folder: Path) -> str:
    """The step for the folder's button, in a page whose window is made up for as long as it lasts: its dialog gives the
    folder it was opened at, as the system's own does when nothing else is pressed in it."""
    await person.page.eval(HOST)                                             # the one call that the button needs
    try:
        return await steps.folder_chosen(person, folder, lambda: until(person.page, CHOSEN))  # opened, answered
    finally:
        await person.page.eval("(delete window.adeHost, 1)")                 # a browser's page again


async def asking(who, ready, said: list) -> None:
    """The steps for the window's question, in a page whose window is made up: a session that nothing keeps waits, as
    `ready` brings it about; what the box says goes to `said`; Esc keeps the window. The first session is shown again."""
    await with_window(who.page), await ready(who)                            # it waits
    await who.page.page.eval(ASK)                                            # the window's own question
    said.append(await closing.asked(who, "asks"))                            # that one alone, of all that are open
    await who.page.key("Escape"), await closing.kept(who)                    # it stays, and has the keys
    await steps.session_shown(who.page, who.key)                             # as the next window looks for it


@contextmanager
def person_here(tmp_path, monkeypatch):
    """The person of a system's story as far as the page needs one, with folders of its own, the two made-up programs and
    a checkout; `env` starts the app for them. What the programs started ends with the block."""
    with monkeypatch.context() as asked:                                     # the browser needs its own: put back
        own = own_folders(asked, tmp_path)                                   # never the person's
    made = world.prepared(Path(own["HOME"]), app_dirs(own).config, None)     # the made-up ones, a checkout
    shell, _mark = stand_in_shell(tmp_path / "standin", PATHED)              # the person's shell is never run
    short, story = tempfile.mkdtemp(prefix="mu"), Story(tmp_path / "said")   # a socket's path has a limit; what a run says
    env = shell_env(own, shell, MADEUP_HOME=short, MADEUP_WAIT_S="5", TMPDIR=short)  # of this process only its PATH; a busy PC
    monkeypatch.setenv("MADEUP_HOME", short)                                 # its own lines, run here
    who = SimpleNamespace(story=story, world=made, env=env, key="", other="", alone="", page=None, both=None)  # a system's has more
    try:
        yield who                                                            # used
        left = subprocess.run([str(made.claude), "rm", who.key.rpartition("/")[2]], env=env, timeout=30)  # its service leaves
        assert left.returncode == 0                                          # it was there until now
    finally:                                                                 # whatever was started ends with the test
        subprocess.run([str(made.claude), "rm", who.key.rpartition("/")[2]], env=env, timeout=30, capture_output=True)  # again
        subprocess.run([str(made.other), "server", "stop"], env=env, timeout=30)  # and the other one's server
        shutil.rmtree(short)                                                 # made by this test


def test_sessions_of_two_clis_are_started_answered_and_found_again_by_the_packaged_apps_own_steps(tmp_path, monkeypatch):
    # Catches: a control of the page renamed or moved, or a made-up program that no longer keeps what was said: the runs
    # on the two other systems would fail for a reason that is not theirs. And a step that looks for the start card in a
    # window whose backend opens the session by itself, or one that takes the end of the shell's earlier line for its own.
    with person_here(tmp_path, monkeypatch) as who:                          # the made-up programs, ended with it
        made, env = who.world, who.env                                       # the person's things; what the app is started with
        ways, said = [], []                                                  # how the session was there; what a window asks

        def at(person):                                                      # the same person at another window
            who.page, who.both = person, person.shot                         # the page, a picture of it
            return who

        async def first(person):
            who.key = await steps.session_started(person, made.folder)       # by the page's own form
            await steps.line_answered(person, LINE)                          # typed, answered
            await steps.list_shown(person)                                   # the whole window
            assert "two" in await steps.change_read(person)                  # the line that was there, and the one that is
            assert await folder_chosen(person, made.folder) == "~/code/app"  # typed whole, read as a person reads it
            assert "one" in await steps.shell_says(person, "echo one")       # an earlier line of the tab, on its screen
            await other_cli.lived(at(person), f"{sys.executable} -m ade")    # the other CLI, its check from this source
            await begins.asks(who)                                           # one that still asks as the backend ends
            await looks.light_next(who)                                      # the ground of the next start

        async def later(person):
            ways.append(await steps.found_again(person, who.key, LINE))      # by itself, or on the start card
            await other_cli.there(at(person))                                # the other one by its row

        async def anew(person):
            await looks.in_light(at(person)), await later(person), await begins.again(who)  # in another life of the backend
            await steps.menu_shown(person)                                   # where a newer version is told

        async def lives():
            await life(env, tmp_path, ("first", first), ("second", later),   # one backend, three windows
                       ("asks", lambda one: asking(at(one), closing.begun, said)))
            await life(env, tmp_path, ("third", anew), ("asks-later", lambda one: asking(at(one), closing.back, said)))  # another
        asyncio.run(lives())                                                 # each step that fails is said
    story = who.story                                                        # what it said
    assert story.whole and len(story.rows) == 6, story.rows                  # three in the first window, one and two in the later
    assert ways == ["opened", "offered"]                                     # one backend goes on; another begins anew
    assert said == [[closing.TITLE, [f"{steps.PROMPT} {closing.WORD}"], closing.KEEP]] * 2  # in both, one name and one word
    facts = dict(story.facts)                                                # what was found
    assert other_cli.lacking(facts["haides --check-cli"]) == []              # this system lacks nothing of it
    assert facts["made ready by its person"] == "signed in"                  # the app has started its server
    assert "needs approval" in facts["its row while it waits"]               # the list calls the person
