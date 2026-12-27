"""One session leads another with nobody at the keys, through the whole backend over the real adapters: the control
endpoint served, `haides` run by the sessions' own shells, a made-up CLI with a record (`tests/programs/made_up_talker.py`)
in real terminals. A task is given, answered, read, sent back, answered better and read again: with each Enter in one
write with its text, and by itself, as on Windows (`tests/native/lead.py` plays this there, in the packaged app).
"""
import asyncio                                                               # the app is one loop
import json                                                                  # its record
import os                                                                    # an empty environment
import subprocess                                                            # a backend of its own, to be killed
import shlex                                                                 # paths, for a shell
import sys                                                                   # the interpreter of this run
import tempfile                                                              # short names: there are sockets in them
from pathlib import Path                                                     # the folders

import pytest                                                                # both ways of an Enter
from aiohttp import web                                                      # what serves the endpoint

from ade import launcher                                                     # the real composition
from ade.adapters import hosted                                              # the environment as this host reads it: the
from ade.adapters.env import APP_NAME                                        # real `haides` looks in the same folder
from ade.model.source import own_row                                         # a row as its source knows it
from ade.usecases.commands.table import PAGE_CALLER                          # the person's commands
from ade.usecases.typing_rule import ENTER_S                                 # how long after its text, on Windows
from tests.fakes.browser import FakeBrowser                                  # no window is opened
from tests.fakes.file_manager import FakeFileManager                         # and no folder shown
from tests.usecases.held_rig import until                                    # a wait with an end

TREE = Path(__file__).parent.parent.parent
PROGRAM = TREE / "tests" / "programs" / "made_up_talker.py"
FILE = (PROGRAM.parent / "talker.toml").read_text(encoding="utf-8")                  # its description


class App:
    """The backend, served, in folders of its own."""

    def __init__(self, folder: Path, enter_s: float = 0.0):
        """Built; nothing is run. `enter_s`: an Enter is a write of its own, so long after its text."""
        self.home = folder / "home"
        for one in (self.home / ".talker", folder / "bin", folder / "run", folder / "work"):
            one.mkdir(parents=True, mode=0o700, exist_ok=True)
        talker = folder / "bin" / "talker"                                   # with this run's interpreter: the PATH may hold none
        talker.write_text(f"#!{sys.executable} -I\n{PROGRAM.read_text(encoding='utf-8')}", encoding="utf-8")
        talker.chmod(0o755)
        for name, does in (("claude", "exit 1"),
                           (APP_NAME, f"PYTHONPATH={shlex.quote(str(TREE))} exec {shlex.quote(sys.executable)} -m ade \"$@\"")):
            (folder / "bin" / name).write_text(f"#!/bin/sh\n{does}\n")
            (folder / "bin" / name).chmod(0o755)
        env = hosted.env({"PATH": f"{folder / 'bin'}:/usr/bin:/bin", "HOME": str(self.home), "LANG": "C.UTF-8",
                          "XDG_RUNTIME_DIR": str(folder / "run")})
        adapters = launcher.adapters_over(env)
        adapters.browser, adapters.file_manager, adapters.dialog = FakeBrowser(), FakeFileManager(), None
        clis = env.app_dirs().config / "clis"
        clis.mkdir(parents=True, exist_ok=True)
        (clis / "talker.toml").write_text(FILE, encoding="utf-8")
        self.backend, self.work = launcher.build(adapters), folder / "work"
        self.backend.lead._parts.typist._enter_s = enter_s
        self.typed = []                                                      # each line that HAIDES types
        log, event = adapters.log, adapters.log.event
        log.event = lambda what, /, **more: (what == "line.typed" and self.typed.append(more), event(what, **more))[1]

    async def __aenter__(self) -> "App":
        """Served and started."""
        b = self.backend
        self.runner = web.AppRunner(b.app, access_log=None)
        await self.runner.setup()
        await web.TCPSite(self.runner, launcher.HOST, 0).start()
        b.access.port = self.runner.addresses[0][1]
        await launcher.start(b)
        b.adapters.control.write(f"http://{launcher.HOST}:{b.access.port}", b.access.token)
        await self.does("account-add", cli="talker")
        return self

    async def __aexit__(self, *_error) -> None:
        """Stopped."""
        await launcher.stop(self.backend)
        await self.runner.cleanup()

    async def does(self, command: str, **args) -> object:
        """A person's command, which must work."""
        answer = await self.backend.table.call(command, args, PAGE_CALLER)
        assert answer["ok"] is True, (command, args, answer)
        return answer["result"]

    async def session(self, prompt: str) -> str:
        """One that has answered its first prompt; its key."""
        key = (await self.does("start", folder=str(self.work), prompt=prompt, source="talker"))["key"]
        await until(lambda: self.rests(key))
        return key

    async def leads(self, key: str) -> None:
        """A person lets one lead, and says to it what the page shows them to say: typed here as their keys are."""
        await self.does("setting", name="control", value="on")
        before = self.record(key)
        await self.does("lead-on", session=key)
        await asyncio.sleep(1.0)
        assert self.record(key) == before and self.typed == []               # nothing is typed by the press
        row = next(one for one in self.backend.sessions.rows() if one.key == key)
        view = await self.backend.sources.of(key).view(own_row(row))
        view.type_line(f"You lead my other sessions now, `haides lead` says how. I want: the work done\r")

    def rests(self, key: str) -> bool:
        """Whether its turn is over."""
        return any(row.key == key and row.state == "done" for row in self.backend.sessions.rows())

    def record(self, key: str) -> "list[tuple[str, str]]":
        """What was asked and said there."""
        own = next(row.raw["id"] for row in self.backend.sessions.rows() if row.key == key)  # what its CLI calls it
        file = self.home / ".talker" / f"{own}.jsonl"
        return [(one["type"], one["text"]) for one in map(json.loads, file.read_text().splitlines())]

    @property
    def lead(self) -> "dict | None":
        """What the page is told."""
        return self.backend.hub.state().get("lead")


@pytest.mark.parametrize("enter_s", (0.0, ENTER_S), ids=("in one write", "as on Windows"))
def test_a_whole_round_with_nobody_at_the_keys(enter_s):
    # Catches: whatever the parts do not see of one another: a call without its id, a record that is not found, a line
    # that its CLI does not take, a wake line for nothing, an order given twice.
    assert "TALKER_SESSION" not in os.environ

    async def case(folder: Path):
        async with App(folder, enter_s) as app:
            lead, other = await app.session("plan"), await app.session("wait")
            await app.leads(lead)
            await until(lambda: app.record(lead)[-2:] == [("said", "all is well"), ("over", "")])
            await until(lambda: app.lead["given"][0]["state"] == "read")
            state = app.lead
            await app.does("lead-off")
            return app.record(lead), app.record(other), state, (lead, other), app.lead
    with tempfile.TemporaryDirectory(prefix="hl", ignore_cleanup_errors=True) as folder:
        leads, told, state, (lead, other), after = asyncio.run(case(Path(folder)))
    orders = [text for kind, text in told if kind == "asked"][1:]
    assert [one.splitlines()[-1] for one in orders] == ["write it", "send back: not good enough"]
    assert all(one.startswith("HAIDES: a task from the session that leads this one.") for one in orders)
    heard = [text for kind, text in leads if kind == "asked"][1:]
    assert ["You lead my other sessions now" in heard[0], *(one[:29] for one in heard[1:])] == [
        True, "HAIDES: order 1 is answered. ", "HAIDES: order 2 is answered. "]
    assert (state["session"], state["orders"], state["needs"], state["stopped"]) == (lead, 2, None, False)
    assert state["given"] == [{"session": other, "order": 2, "state": "read", "why": ""}] and after is None


async def until_killed(folder: Path) -> None:
    """A backend whose lead has an order that waits: the other one asks its person something."""
    async with App(folder) as app:
        lead = await app.session("plan")
        other = (await app.does("start", folder=str(app.work), prompt="please ask", source="talker"))["key"]
        await until(lambda: any(row.key == other and row.state == "blocked" for row in app.backend.sessions.rows()))
        await app.leads(lead)
        await until(lambda: app.lead["given"] and app.lead["given"][0]["state"] == "waits")
        await until(lambda: app.rests(lead))                                 # it has ended its turn, and waits as well
        print(json.dumps([lead, other]), flush=True)
        await asyncio.sleep(60)


def test_a_backend_that_is_killed_leaves_nobody_leading():
    # Catches: an order given a second time by the next start, or a leading that is gone without a word.
    async def again(folder: Path, other: str):
        async with App(folder) as app:
            told = app.lead
            row = next(one for one in app.backend.sessions.rows() if one.key == other)
            await app.does("select", session=other)                          # its person opens it again
            await asyncio.sleep(1.5)
            typed = [one.read_text() for one in (app.home / ".talker").glob("*.jsonl")]
            assert row is not None and app.backend.lead._now is None
            return told, sum(text.count("a task from the session") for text in typed), app.lead
    with tempfile.TemporaryDirectory(prefix="hk", ignore_cleanup_errors=True) as folder:
        code = "import asyncio, sys, pathlib; from tests.contract.test_lead_whole import until_killed as u; " \
               "asyncio.run(u(pathlib.Path(sys.argv[1])))"
        first = subprocess.Popen([sys.executable, "-c", code, folder], cwd=TREE, stdout=subprocess.PIPE, text=True)
        try:
            lead, other = json.loads(first.stdout.readline())
        finally:
            first.kill()                                                     # with no word to anybody
            first.wait()
            first.stdout.close()
        told, typed, still = asyncio.run(again(Path(folder), other))
        assert told["stopped"] and told["session"] == lead and told["given"] == [] and typed == 0 and still == told
        assert asyncio.run(again(Path(folder), other)) == (None, 0, None)    # said once


def test_what_a_person_does_to_a_session_reaches_the_orders():
    # Catches: a stop, an Enter in a pane, a hide or a delete that is wired to nothing, so that an order waits for ever.
    async def case(folder: Path):
        async with App(folder) as app:
            b, keys = app.backend, [await app.session(f"say {n}") for n in range(3)]
            said = []
            for key in keys[:2]:
                await app.does("stop", session=key)
                said.append(key in b.lead.stopped)
            b.terminal._keyed(keys[0], b"go on\r")                           # as its pane tells of each key
            said.append(keys[0] in b.lead.stopped)
            await app.does("hide", session=keys[0])
            await app.does("delete", session=keys[1])
            return said, [b.lead.stopped.is_gone(key) for key in keys]
    with tempfile.TemporaryDirectory(prefix="hs", ignore_cleanup_errors=True) as folder:
        assert asyncio.run(case(Path(folder))) == ([True, True, False], [True, True, False])
