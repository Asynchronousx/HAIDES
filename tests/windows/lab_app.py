"""The whole app on the real system, started as its window starts it (`--shell`), over a made-up Claude Code
(`fake_claude.py`): its page, a session started in the pane, typed in, its Diff and Files, the person's shell, the same
session opened elsewhere, and a clean end; then a backend without a window, asked and stopped from outside. On a machine
that is thrown away afterwards: it proves how the app's parts work together there, never what Claude Code does."""
import asyncio                                                               # the app's process, the page's sockets
import contextlib                                                            # a page, for as long as it is used
import json                                                                  # what a page is told
import os                                                                    # the PATH, a key's name
import shutil                                                                # the script, in a folder of its own
import subprocess                                                            # git; the client
import sys                                                                   # this interpreter
import time                                                                  # how long each step takes
from pathlib import Path                                                     # folders

import aiohttp                                                               # a page, without a browser
import pytest                                                                # one world a check

from ade.adapters.windows.pty_bridge import WinPty                           # another terminal
from tests.desktop_rig import child_env, own_folders                         # the test's own folders
from tests.windows.programs import program                                   # a real `claude.exe` that runs a script

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]  # beside this file; the repository
APP = (sys.executable, "-m", "ade")                                          # as from source
NO_WINDOW = 0x08000000                                                       # as the window starts it
BOUND_S = 30.0                                                               # for each thing waited for
GIT = ("git", "-c", "user.name=made up", "-c", "user.email=made-up@invalid")  # nobody's name


class Pane:
    """One terminal of a page: its socket, what it drew, its keys."""

    def __init__(self, socket: aiohttp.ClientWebSocketResponse):
        """Read from now on."""
        self.socket, self.screen = socket, bytearray()                       # nothing drawn yet
        self.task = asyncio.create_task(self._drawn())                       # until it closes

    async def says(self, *reports: dict) -> None:
        """What the page tells of this terminal."""
        for report in reports:                                               # in order
            await self.socket.send_str(json.dumps(report))                   # one frame each

    async def types(self, text: str) -> None:
        """The person's keys."""
        await self.socket.send_bytes(text.encode())                          # as the widget sends them

    async def _drawn(self) -> None:
        """The terminal's bytes; a reset is acknowledged, as the page does."""
        async for message in self.socket:                                    # until it closes
            if message.type == aiohttp.WSMsgType.BINARY:                     # what the program drew
                self.screen += message.data                                  # kept
            elif (frame := json.loads(message.data)).get("type") == "reset":  # another terminal from here on
                self.screen.clear()                                          # as the widget is
                await self.says({"type": "ack", "n": frame["n"]})            # said


class Page:
    """A page of the app: its commands, the state it is told, its two terminals."""

    def __init__(self, http: aiohttp.ClientSession, base: str):
        """`base`: its address, with the secret."""
        self.http, self.base, self.state, self.tasks = http, base, {}, []    # nothing yet
        self.term, self.shell = None, None                                   # the session's terminal; the shell's

    async def open(self) -> None:
        """Its three sockets, read from now on; the page is looked at and has the keys."""
        states = await self.http.ws_connect(self.base + "state")             # what it is told
        self.term = Pane(await self.http.ws_connect(self.base + "term"))     # the session's
        self.shell = Pane(await self.http.ws_connect(self.base + "shell-tab"))  # the Shell tab's
        self.tasks = [asyncio.create_task(self._told(states)), self.term.task, self.shell.task]  # all at once
        await self.term.says({"type": "visible", "value": True}, {"type": "on_screen", "value": True},
                             {"type": "input", "value": True}, {"type": "resize", "cols": 100, "rows": 30})

    async def _told(self, states) -> None:
        """Each state, whole."""
        async for message in states:                                         # until it closes
            self.state = json.loads(message.data)["state"]                   # the newest

    async def do(self, name: str, **args) -> dict:
        """One command, its answer."""
        async with self.http.post(self.base + "command", json={"name": name, "args": args}) as answer:
            return await answer.json()                                       # `{ok, result}` or `{ok, error}`

    async def until(self, what: str, good) -> float:
        """Wait until `good()`; how long that took."""
        begun = time.monotonic()                                             # from here
        while not good():                                                    # not yet
            assert time.monotonic() - begun < BOUND_S, f"{what}: not within {BOUND_S:g} s; {self.seen()}"  # said
            await asyncio.sleep(0.02)                                        # the sockets' turn
        print(f"{what}: {time.monotonic() - begun:.2f} s")                   # part of the answer
        return time.monotonic() - begun                                      # to compare

    def seen(self) -> str:
        """What the page knows now, for a failure."""
        keys = ("rows", "rows_problem", "terminal", "shell_tab", "events", "panels")  # what these checks look at
        drawn = [bytes(pane.screen)[-600:] for pane in (self.term, self.shell)]  # the end of each
        return json.dumps({key: self.state.get(key) for key in keys})[:3000] + f" screens: {drawn!r}"


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A person's folders, a `claude.exe` of their own on the PATH, and a checkout with one change in it."""
    own = own_folders(monkeypatch, tmp_path)                                 # never the account's
    tools, app = tmp_path / "tools", tmp_path / "home" / "code" / "app"      # its program; its checkout
    tools.mkdir(), shutil.copyfile(HERE / "fake_claude.py", tools / "made.py")  # its sessions stand beside it
    program(tools, "claude", tools / "made.py")                              # `claude.exe`
    app.mkdir(parents=True), (app / "sub").mkdir()                           # a folder in it
    (app / "a.txt").write_text("one\ntwo\n", "utf-8"), (app / "sub" / "b.py").write_text("x = 1\n", "utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "made up")):  # one commit
        subprocess.run([*GIT, *args], cwd=app, check=True, capture_output=True)
    (app / "a.txt").write_text("one\nTWO\n", "utf-8")                        # the change
    env = child_env(own)                                                     # nothing of this process but two
    return {"env": {**env, "PATH": f"{tools};{env['PATH']}"}, "app": app, "tools": tools,
            "control": tmp_path / "local" / "haides" / "control.json", "local": tmp_path / "local" / "haides"}


async def started(world, folder: Path) -> "tuple[asyncio.subprocess.Process, str]":
    """The app as its window starts it, from `folder`, and its address with a one-time code."""
    begun = time.monotonic()                                                 # from here
    app = await asyncio.create_subprocess_exec(*APP, "--shell", cwd=folder, env=world["env"], creationflags=NO_WINDOW,
                                               stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                               stderr=asyncio.subprocess.PIPE)  # three pipes, as Node makes them
    line = (await asyncio.wait_for(app.stdout.readline(), BOUND_S)).decode()  # its first line
    if not line.startswith("ADDRESS "):                                      # it ended, or says something else
        app.kill()                                                           # this check's own
        raise AssertionError((line, *(await app.communicate())))             # said whole
    print(f"the address after {time.monotonic() - begun:.2f} s")             # part of the answer
    return app, line.split(" ", 1)[1].strip()                                # served


def logged(world) -> str:
    """The app's own log, for a failure and for the report."""
    return "\n".join(path.read_text("utf-8", "replace") for path in sorted(world["local"].rglob("*.log*")))[-6000:]


@contextlib.asynccontextmanager
async def shown(world, folder: Path = ROOT):
    """The app with a page of it, until the end of the block; then its window closes, and it ends by itself."""
    app, address = await started(world, folder)                              # served
    try:
        async with aiohttp.ClientSession() as http:                          # a page
            async with http.get(address, allow_redirects=False) as answer:   # the code, once
                place = answer.headers["Location"]                           # the page, under its secret
            page = Page(http, address.rsplit("/", 1)[0] + place)             # as it loads
            await page.open()                                                # its sockets
            await page.until("told its state", lambda: page.state)           # whole
            yield page                                                       # used
            for task in page.tasks:                                          # the page leaves
                task.cancel()                                                # nothing more is read
        begun = time.monotonic()                                             # the window closes
        app.stdin.close()                                                    # its end of the pipe
        out, err = await asyncio.wait_for(app.communicate(), BOUND_S)        # it ends by itself
        print(f"ended after {time.monotonic() - begun:.2f} s, code {app.returncode}; said: {out!r} {err[-1500:]!r}")
        assert app.returncode == 0 and not world["control"].exists()         # a clean end
        assert err == b"", err.decode("utf-8", "replace")                    # and nothing to complain about
    finally:
        print(logged(world))                                                 # part of the answer
        if app.returncode is None:                                           # a step failed
            app.kill(), await app.communicate()                              # this check's own


async def used(world) -> None:
    """The app used as a person does, step by step."""
    async with shown(world) as page:                                         # its page
        async with page.http.get(page.base) as whole, page.http.get(page.base + "js/main.js") as script:  # itself
            assert (whole.status, script.status) == (200, 200) and "javascript" in script.content_type  # served
        print("problem said:", page.state["rows_problem"])                   # part of the answer
        await session_used(page, world)                                      # a session, and its checkout
        await shell_used(page)                                               # the person's own shell
        await opened_elsewhere(page, world)                                  # the session in another terminal


async def session_used(page: Page, world) -> None:
    """A session started in the pane, drawn, typed in; its change and one of its files shown."""
    where = str(world["app"])                                                # as a person writes it there
    begun = time.monotonic()                                                 # from here
    answer = await page.do("start", folder=where, prompt="say hello")        # the panel's button
    print(f"start answered after {time.monotonic() - begun:.2f} s: {answer}")  # part of the answer
    assert answer["ok"], (answer, page.seen())                               # started
    await page.until("the session drawn", lambda: b"claude: hello" in page.term.screen)  # attached by itself
    await page.until("its row says it is done", lambda: page.state["rows"][0]["state"] == "done")  # the list, read
    print("row:", json.dumps(page.state["rows"][0]))                         # part of the answer
    await page.term.types("è €")                                             # typed
    await page.until("letters drawn", lambda: "è €".encode() in page.term.screen)  # as they were typed
    print("diff:", await page.do("tab", tab="diff"))                         # its checkout
    await page.until("the change listed", lambda: "a.txt" in json.dumps(page.state["panels"]["diff"]))  # the one
    print(json.dumps(page.state["panels"]["diff"])[:1500])                   # part of the answer
    print("file:", await page.do("open-file", path="sub/b.py"))              # one of its files
    await page.until("the file shown", lambda: "b.py" in json.dumps(page.state["panels"]["file"]))  # beside the pane
    print(json.dumps(page.state["panels"]["file"])[:1500])                   # part of the answer
    print("files:", json.dumps(page.state["panels"]["files"])[:1500])        # part of the answer
    (world["app"] / "new.txt").write_text("new\n", "utf-8")                  # as the session would write one
    await page.until("a new file seen", lambda: "new.txt" in json.dumps(page.state["panels"]["diff"]))  # by itself


async def shell_used(page: Page) -> None:
    """The Shell tab: the person's own shell, in the session's folder, asked for a sum and for where it is."""
    print("shell:", await page.do("tab", tab="shell"))                       # the tab
    await page.shell.says({"type": "input", "value": True}, {"type": "resize", "cols": 100, "rows": 30})  # its keys
    await page.until("a shell runs", lambda: page.state.get("shell_tab", {}).get("running"))  # started by the tab
    await page.until("its prompt", lambda: b"PS " in page.shell.screen and b"> " in page.shell.screen)  # PowerShell's
    await page.shell.types("(40+2); (Get-Location).Path\r")                  # a line of its own
    await page.until("its answer", lambda: b"42" in page.shell.screen)       # it ran
    print("shell drawn:", bytes(page.shell.screen)[-900:])                   # part of the answer
    print("shell state:", page.state["shell_tab"])                           # part of the answer


async def opened_elsewhere(page: Page, world) -> None:
    """The session attached in a terminal of the person's own: what this app says, and whether it takes it back."""
    print("session:", await page.do("tab", tab="session"))                   # its pane again
    other, name, drawn = WinPty(), page.state["terminal"]["session"], bytearray()  # another terminal
    other.on_output(drawn.extend), other.on_exit(lambda code: print("the other one ended:", code))  # set first
    await other.open(["claude", "attach", name], str(world["app"]), world["env"], 90, 25)  # as typed there
    await page.until("the attach here has ended", lambda: not page.state["terminal"]["alive"])  # pushed out
    print("terminal:", page.state["terminal"], bytes(page.term.screen)[-200:])  # what a person sees
    await asyncio.sleep(5)                                                   # two readings of the list
    print("five seconds later:", page.state["terminal"], "; the other one:", bytes(drawn)[-200:])  # part of the answer
    assert not page.state["terminal"]["alive"]                               # it is not taken back
    await other.close()                                                      # the person closes theirs
    print("asked for again:", await page.do("select", session=page.state["rows"][0]["key"], open=True))  # a click here
    await page.until("attached again", lambda: page.state["terminal"]["alive"] and b"hello" in page.term.screen)


def test_the_app_is_used_as_a_person_uses_it(world):
    # Catches: a part of the app that works alone there and not with the others: a start that never answers, a session
    # that is listed and not drawn, keys that are lost, a checkout shown as if it had no change, or an end that hangs.
    asyncio.run(used(world))                                                 # step by step


def test_a_backend_without_a_window_answers_and_is_stopped(world):
    # Catches: a backend that ends with the terminal that started it, one the client cannot find, or `--stop` that
    # leaves it running.
    said = lambda *words: subprocess.run([*APP, *words], cwd=ROOT, env=world["env"], capture_output=True, text=True,
                                         stdin=subprocess.DEVNULL, timeout=60)  # noqa: E731 as typed in a terminal
    begun = said("--no-window")                                              # it returns, the backend stays
    try:
        print(begun.returncode, begun.stdout, begun.stderr)                  # part of the answer
        listed = said("state")                                               # the client
        print(listed.returncode, listed.stdout[:300], listed.stderr)         # part of the answer
        assert begun.returncode == 0 and listed.returncode == 0, logged(world)  # both answered
    finally:
        ended = said("--stop")                                               # from outside
        print(ended.returncode, ended.stdout, ended.stderr, logged(world))   # part of the answer
    assert ended.returncode == 0 and not world["control"].exists()           # it is gone
    assert os.path.isdir(world["local"])                                     # what it keeps stays
