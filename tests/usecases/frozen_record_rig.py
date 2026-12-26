"""`record.json` after each step of one made-up day, as text: what the check of the default source's file compares, and
what wrote it.

    .venv/bin/python -m tests.usecases.frozen_record_rig        # write tests/fixtures/frozen-record.json again

The file was written by the code as it was before any source but Claude Code could have a record, whose modules of the
record are byte for byte those of the public build 0.1.0. The day goes through everything that writes the record, with
the real store and the real rule of what is the app's own: a start over a file of an earlier run (listed again, lost,
hidden for thirty days, hidden with its conversation gone, held, pinned, known by its process only), then pins, a
rename, a hide, a restore, a forget, a start, an adopted session, a `/clear`, a session that runs again, a list that
fails, ten minutes and an hour of nothing, a delete, and the next start. It is written again only in a change that
means to change the file.
"""
from __future__ import annotations

import asyncio                                                               # the use cases are async
import json                                                                  # the frozen texts
import tempfile                                                              # the day's folder
from pathlib import Path                                                     # folders
from typing import Awaitable, Callable                                       # what a check does beside each step

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordStore                            # the real store
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.own import claimed                                            # the real rule
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what an earlier run kept
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

FROZEN = Path(__file__).resolve().parents[1] / "fixtures" / "frozen-record.json"  # committed
WALL, DAY = 1_800_000_000.0, 86_400.0                                        # the fake wall clock's first instant
A, B, C, D, E, F, G, H = (f"0000000{n}" for n in "abcdef12")                 # short ids
HERE, THERE = "/home/user/project-1", "/home/user/project-2"                 # two folders of the fake disk
OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
NAMELESS = interactive(pid=777, cwd=THERE)                                   # known by its process: no conversation yet
NAMELESS.pop("sessionId")                                                    # it says so later
ROOT = "/made-up"                                                            # the test's folder, in the frozen texts
Beside = Callable[[Rig, str], Awaitable[None]]                               # done after each step, the step named


def sid(key: str) -> str:
    """A key's made-up conversation (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def environ(root: Path) -> Env:
    """The app's folders under the test's own."""
    return Env({"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_DATA_HOME": str(root / "data")})                        # nothing of the person's


def kept(key: str, state: str, **more) -> Entry:
    """An entry of an earlier run, by its short id."""
    return Entry(sid(key), key, None, "background", f"made-up {key}", more.pop("label", None), HERE,
                 1794508000000 + int(key, 16), WALL - 3600.5, state, **more)  # last listed an hour ago


def earlier(folder: str) -> Record:
    """What the run before left: one of each kind of entry, and a row that named no conversation yet."""
    plain = Entry("00000000-0000-4000-8000-0000000000b1", None, 5151, "interactive", None, None, THERE, 1794508100000,
                  WALL - 3600.5, OPEN, None)                                 # open in another terminal
    entries = [kept(A, OPEN, label="my parser", pinned_at=WALL - 500), kept(B, OPEN), plain,  # B is lost at the start
               kept(C, HIDDEN, hidden_at=WALL - 31 * DAY),                   # thirty days are over
               kept(D, HIDDEN, hidden_at=WALL - DAY),                        # its conversation is gone
               kept(E, HIDDEN, hidden_at=WALL - 7200, held=True),            # hidden by the person, listed still
               kept(F, HIDDEN, hidden_at=WALL - 3600, label="put away")]     # restored later
    return Record(folder, {e.session_id: e for e in entries}, frozenset({"pid:777"}))  # and one pending


async def day(root: Path, join: "Callable[[Rig], None] | None" = None, beside: "Beside | None" = None
              ) -> list[tuple[str, str]]:
    """The day over a file in `root`: each step's name and the file's text after it, `root` written as `ROOT`. `join`
    may add to the backend before its first read, `beside` may do something of its own after each step: neither may
    change a byte."""
    env = environ(root)                                                      # the app's folders, in the test's own
    path = env.app_dirs().data / "record.json"                               # where the app keeps it
    taken: list[tuple[str, str]] = []                                        # what each step left

    async def after(rig: Rig, step: str) -> None:
        """The file as the step left it, once what goes on beside it is done too."""
        if beside is not None:                                               # a check's own
            await beside(rig, step)                                          # something else happens meanwhile
        await rig.settle()                                                   # nothing half done
        taken.append((step, path.read_text(encoding="utf-8").replace(str(root), ROOT)))  # as the next start reads it

    rig = _start(root, env, [entry(A), entry(E, pid=None), interactive(), dict(NAMELESS)], join)  # four listed
    await RecordStore(env).write(earlier(str(rig.adapters.env.config_dir())))  # the file of the run before
    await after(rig, "as the run before left it")                            # its text, by this code
    await _first(rig)                                                        # load, then a whole read
    await after(rig, "the first read")
    for step, act in STEPS:                                                  # the day, in order
        await act(rig)                                                       # through the commands
        await after(rig, step)
    rig = _start(root, env, [entry(A, pid=4343, sessionId=sid("99"))], join)  # the app again: one is listed
    await _first(rig)                                                        # what was open is lost
    await after(rig, "the next start")
    return taken                                                             # by step


def _start(root: Path, env: Env, entries: list, join: "Callable[[Rig], None] | None") -> Rig:
    """One start of the app over the real store, the conversations of A, B and F written, D's gone."""
    rig = Rig(root, entries, claim=claimed, record=RecordStore(env))         # the real rule, the real file
    for key in (A, B, F):                                                    # found by the prune
        rig.transcripts_reader.write(sid(key), b"{}\n")                      # written
    if join is not None:                                                     # a check's own
        join(rig)                                                            # another source, say
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page shows the pane
    return rig                                                               # nothing read yet


async def _first(rig: Rig) -> None:
    """What a start does with the record: its file, then the list."""
    await rig.sessions.load_record()                                         # what the run before kept
    await rig.sessions.poll_once()                                           # a whole read


async def _call(rig: Rig, name: str, caller: Caller = PAGE_CALLER, **args) -> None:
    """One command, which must work."""
    answer = await rig.table.call(name, args, caller)                        # as the page sends it
    assert answer["ok"] is True, (name, args, answer)                        # a refusal would freeze nothing


async def _named(rig: Rig) -> None:
    """The row known by its process says its conversation."""
    rig.cli.entries[-1] = {**NAMELESS, "sessionId": sid(G)}                  # the same process
    await rig.sessions.poll_once()                                           # its entry begins


async def _pins(rig: Rig) -> None:
    """One pinned, one no longer."""
    await _call(rig, "pin", session=f"sid:{sid(G)}")                         # on top
    await _call(rig, "pin", session=A)                                       # back at its place


async def _started(rig: Rig) -> None:
    """A script starts a session."""
    run = rig.cli.run_launch                                                 # the fake's own

    async def launched(line: CommandLine) -> CliResult:
        """The launch, and its row listed."""
        rig.cli.entries.append(entry(H, cwd=THERE, name="made-up start"))    # listed from now on
        return await run(line)                                               # as scripted
    rig.cli.run_launch = launched                                            # this once
    await _call(rig, "start", OUTSIDE, folder=THERE)                         # its row is the app's own
    rig.cli.run_launch = run                                                 # as before


async def _adopted(rig: Rig) -> None:
    """A session of another terminal opened in the app."""
    rig.cli.entries.append(interactive(pid=6161, sessionId=sid("77"), name="made-up elsewhere"))  # outside the app
    await rig.sessions.poll_once()                                           # listed, and nobody's
    await _call(rig, "adopt", session=f"sid:{sid('77')}")                    # own from now on


async def _cleared(rig: Rig) -> None:
    """`/clear` in A: the row goes on with a new conversation, its label and its pin with it."""
    await _call(rig, "pin", session=A)                                       # pinned again
    rig.cli.entries[0] = entry(A, sessionId=sid("99"))                       # another conversation, the same row
    await rig.sessions.poll_once()                                           # carried


async def _again(rig: Rig) -> None:
    """The held one runs again: it comes back by itself."""
    await rig.clock.advance(5)                                               # after the hide
    rig.cli.entries[1] = entry(E, pid=8181)                                  # resumed from another terminal
    await rig.sessions.poll_once()                                           # shown again


async def _failed(rig: Rig) -> None:
    """A list that cannot be read proves nothing."""
    line = CommandLine(("claude", "agents", "--json", "--all"), "/")         # the line that failed
    rig.cli.list_error = CliError("made-up failure", CliResult(line, 1, "", "made-up failure"))  # once
    await rig.sessions.poll_once()                                           # nothing changes
    rig.cli.list_error = None                                                # as before


async def _waited(rig: Rig, seconds: float) -> None:
    """Time passes with nothing new."""
    await rig.clock.advance(seconds)                                         # no poll by itself: none was started
    await rig.sessions.poll_once()                                           # «last listed», then the hour's prune


async def _deleted(rig: Rig) -> None:
    """The started one deleted for good, by its CLI's own act."""
    rig.cli.entries = [e for e in rig.cli.entries if e.get("id") != H]       # gone from the list
    rig.cli.outcomes["remove"] = (0, "made-up: removed\n", "")               # accepted
    row = next(r for r in rig.sessions.rows() if r.key == H)                 # as listed a moment ago
    await rig.lifecycle.delete(row)                                          # never back asleep


STEPS: tuple[tuple[str, Callable[[Rig], Awaitable[None]]], ...] = (          # the day, in order
    ("a row says its conversation", _named), ("two pins", _pins),
    ("a lost one renamed", lambda rig: _call(rig, "rename", session=B, label="the old one")),
    ("one hidden", lambda rig: _call(rig, "hide", session=A)),
    ("and restored", lambda rig: _call(rig, "restore", session_id=sid(A))),
    ("one forgotten", lambda rig: _call(rig, "forget", session_id=sid(F))),
    ("a start", _started), ("one adopted", _adopted), ("a /clear", _cleared), ("one runs again", _again),
    ("a list that fails", _failed), ("ten minutes", lambda rig: _waited(rig, 601)), ("one deleted", _deleted),
    ("an hour", lambda rig: _waited(rig, 3601)))


def write() -> None:
    """Freeze the day as this code writes it."""
    with tempfile.TemporaryDirectory() as root:                              # nothing of the person's
        FROZEN.write_text(json.dumps(asyncio.run(day(Path(root))), indent=1) + "\n", encoding="utf-8")  # by step


if __name__ == "__main__":                                                   # by hand, in a change that means it
    write()
