"""A pane made narrower and wider while PowerShell waits at a prompt longer than the narrow one, and lower and taller
with more than a screen drawn: the app's terminal widget (`widget.mjs`, in Node, told what the page tells it) draws what
the console of the app's own terminal sends, and its rows and its cursor are those the console itself holds
(`console_rows.py`). So are those of a widget that shows the shell again, written from the tail the app keeps. A widget
that is not told, or told half of it, has other ones: that is why it is."""
import asyncio                                                               # the terminal, the widget
import base64                                                                # bytes on a line
import contextlib                                                            # both ended whatever happens
import json                                                                  # one line each way
import ntpath                                                                # a shell's name
import os                                                                    # this machine's environment
import shutil                                                                # Node; the newer shell
import subprocess                                                            # who reads the console
import sys                                                                   # this interpreter
import time                                                                  # how long nothing came
from pathlib import Path                                                     # beside this file

import pytest                                                                # one case a shell

from ade.adapters.windows.env import NEW_SHELL, OLD_SHELL, OLD_SHELL_PLACE   # their names, and the system's folder
from ade.adapters.windows.pty_bridge import WinPty                           # the app's own terminal
from ade.usecases.shell_tail import Tail                                     # what the app keeps of a shell

HERE = Path(__file__).resolve().parent                                       # the two helpers
WIDE, NARROW, ROWS = 100, 45, 12                                             # the pane, before and beside a file
LOW, TALL = 6, 16                                                            # with a drawer pulled up, and down again
PROMPT = "PS C:\\\\Users\\\\made up\\\\Documents\\\\a longer project folder> "  # 56 letters, whoever runs this
ASK = f"function prompt {{ '{PROMPT}'.Replace('\\\\', '\\') }}"              # PowerShell's own name for it
QUIET_S, BOUND_S = 0.7, 20.0                                                 # nothing drawn for so long; at most
FILLS = "1..30 | % { \"line $_\" }"                                          # more than a screen


class Pane:
    """PowerShell in the app's terminal, drawn by the app's widget; `kept` is all that happened, in order."""

    def __init__(self, options: dict):
        """Nothing runs yet."""
        self.options, self.kept, self.looks = options, [], asyncio.Queue()   # the widget's; the story; its answers
        self.grid, self.tail = [WIDE, ROWS], Tail(WIDE, ROWS)                # told last; as the app keeps it
        self.pty, self.last = WinPty(), time.monotonic()                     # the terminal; when it last drew

    async def widget(self) -> None:
        """A widget started, on the grid of now."""
        size = {"cols": self.grid[0], "rows": self.grid[1], "scrollback": 200}  # a history, as the drawer's
        self.node = await asyncio.create_subprocess_exec(shutil.which("node"), str(HERE / "widget.mjs"),
                                                         json.dumps({**size, **self.options}),
                                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.reader = asyncio.create_task(self._answers())                   # until it ends

    async def begin(self, shell: str) -> None:
        """Both started, the widget first."""
        await self.widget()
        self.pty.on_output(self._drew)                                       # before `open`
        self.pty.on_exit(lambda code: self.kept.append({"ended": code}))
        await self.pty.open([shell, "-NoLogo", "-NoProfile", "-NoExit", "-Command", ASK], str(HERE), dict(os.environ),
                            WIDE, ROWS)

    def tell(self, **what) -> None:
        """One line to the widget."""
        self.node.stdin.write(json.dumps(what).encode() + b"\n")

    def _drew(self, data: bytes) -> None:
        """The console's bytes, handed on whole."""
        self.last = time.monotonic()                                         # not quiet
        self.kept.append({"out": data.decode("latin-1")})                    # a letter a byte
        self.tail.add(data)
        self.tell(write=base64.b64encode(data).decode())

    async def _answers(self) -> None:
        """What the widget answers the program goes to it, as in the page; its looks wait to be read."""
        async for line in self.node.stdout:                                  # until it ends
            said = json.loads(line)
            if "answer" in said:                                             # to a query
                self.kept.append({"answer": said["answer"]})
                self.pty.feed_pty(said["answer"].encode())
            else:
                await self.looks.put(said)

    async def quiet(self) -> None:
        """Until nothing was drawn for a while."""
        end = time.monotonic() + BOUND_S                                     # bounded
        while time.monotonic() - self.last < QUIET_S and time.monotonic() < end:
            await asyncio.sleep(0.05)

    async def types(self, text: str) -> None:
        """A key at a time, as a person."""
        for key in text:
            self.kept.append({"key": key})
            self.pty.feed_pty(key.encode())
            await asyncio.sleep(0.04)
        self.last = time.monotonic()                                         # what they bring is still to come
        await self.quiet()

    async def sized(self, cols: int, rows: int = ROWS) -> None:
        """The pane's new grid: the widget first, then the program, as the page does it."""
        self.kept.append({"size": [cols, rows]})
        self.grid = [cols, rows]
        self.tail.sized(cols, rows)
        self.tell(size=[cols, rows])
        self.pty.resize(cols, rows)
        self.last = time.monotonic()                                         # what it draws is still to come
        await self.quiet()

    async def look(self, name: str) -> dict:
        """The rows and the cursor of both."""
        self.tell(look=name)                                                 # after all it was told
        widget = await asyncio.wait_for(self.looks.get(), BOUND_S)
        line = [sys.executable, str(HERE / "console_rows.py"), str(self.pty.pid)]
        ran = await asyncio.to_thread(subprocess.run, line, capture_output=True, text=True, timeout=BOUND_S,
                                      creationflags=subprocess.CREATE_NO_WINDOW)
        assert ran.returncode == 0, ran.stderr
        console = json.loads(ran.stdout)
        assert console.pop("cols") == self.grid[0]                           # it has taken the pane's width
        self.kept.append({"look": name, "console": console, "widget": {"rows": widget["rows"], "at": widget["at"]}})
        return self.kept[-1]

    async def again(self) -> None:
        """Another session looked at, and this one again: a new widget, written from the app's tail."""
        await self.gone()
        await self.widget()
        parts = [one for grid, drawn in self.tail.parts() for one in (list(grid), base64.b64encode(drawn).decode())]
        self.tell(tail=[*parts, self.grid])

    async def gone(self) -> None:
        """The widget ended."""
        self.node.stdin.close()
        await self.node.wait()
        self.reader.cancel()

    async def end(self) -> None:
        """Both ended."""
        with contextlib.suppress(Exception):
            await self.pty.close()
        await self.gone()


async def widths(pane: Pane) -> None:
    """Narrow at the prompt, a command typed and run there, wide again, one more."""
    await pane.look("the prompt")
    await pane.sized(NARROW)
    await pane.look("narrow")
    await pane.types("echo one")
    await pane.look("typed")
    await pane.types("\r")
    await pane.look("run")
    await pane.sized(WIDE)
    await pane.look("wide")
    await pane.types("echo two")
    await pane.look("typed, wide")
    await pane.types("\r")
    await pane.look("run, wide")


async def heights(pane: Pane) -> None:
    """Low with a full screen, tall again, a command typed and run there."""
    await pane.types(FILLS + "\r")
    await pane.look("a full screen")
    await pane.sized(WIDE, LOW)
    await pane.look("low")
    await pane.sized(WIDE, TALL)
    await pane.look("tall")
    await pane.types("echo one")
    await pane.look("typed")
    await pane.types("\r")
    await pane.look("run")


async def returns(pane: Pane) -> None:
    """Narrow for a command, another session looked at, one more command; then the same on the wide pane."""
    await pane.sized(NARROW)
    await pane.types("echo one\r")
    for name, cols in (("narrow", NARROW), ("wide", WIDE)):
        if pane.grid[0] != cols:
            await pane.sized(cols)
        await pane.again()
        await pane.look(f"back, {name}")
        await pane.types("echo two")
        await pane.look(f"typed, {name}")
        await pane.types("\r")
        await pane.look(f"run, {name}")


async def told(story, shell: str, options: dict) -> list:
    """All that happened in one story, in order."""
    pane = Pane(options)
    await pane.begin(shell)
    try:
        while not any("out" in one for one in pane.kept):                    # it draws
            await asyncio.sleep(0.05)
        await asyncio.sleep(2.0)                                             # PowerShell takes its time to its prompt
        await pane.quiet()
        await story(pane)
    finally:
        await pane.end()
    return pane.kept


def shells() -> "list[str]":
    """Each PowerShell of this machine, by its full path."""
    own = ntpath.join(os.environ.get("SYSTEMROOT", "C:\\Windows"), *OLD_SHELL_PLACE, OLD_SHELL)  # the system's
    return [own, *filter(None, [shutil.which(NEW_SHELL)])]                   # and the newer one, when it is there


def apart(story, shell: str, options: dict) -> "list[str]":
    """The looks at which the widget and the console differ, in order. The story is kept where a rented machine hands
    things back, as `tests/fixtures/console-sizes.json` has it for the check in Node."""
    kept = asyncio.run(told(story, shell, options))
    if Path("out").is_dir():
        lines = [{key: one[key] for key in ("out", "size", "look", "console") if key in one} for one in kept]
        name = f"sizes-{story.__name__}-{'-'.join(map(str, options.values()))}-{Path(shell).stem}.json"
        (Path("out") / name).write_text(json.dumps([line for line in lines if line]), encoding="utf-8")
    looks = [one for one in kept if "look" in one]
    print(f"\n{story.__name__} {Path(shell).stem} {options}: " + ", ".join(
        f"{one['look']} {one['console']['at']} {one['widget']['at']}" for one in looks))
    return [one["look"] for one in looks if one["console"] != one["widget"]]


@pytest.mark.parametrize("story", [widths, heights, returns])
def test_the_widget_holds_what_the_console_holds(story):
    # Catches: a command drawn over the prompt after a file was opened beside the shell, rows apart after a drag, or the
    # cursor rows away from the prompt once another session was looked at.
    for shell in shells():
        assert apart(story, shell, {"on": "windows"}) == []                  # at no look


def test_untold_it_does_not():
    # Catches: options that change nothing, kept for no reason, once a newer widget or console no longer needs them.
    shell = shells()[-1]                                                     # one is enough
    assert "narrow" in apart(widths, shell, {"on": "linux"})                 # the cursor's line left as it was
    assert "tall" in apart(heights, shell, {"on": "linux", "reflowCursorLine": True})  # rows of the history fetched
