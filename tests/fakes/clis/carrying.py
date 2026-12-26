"""`--scene tests.fakes.clis.carrying`: sessions that go on with another account (`usecases/carry`), for the pages: Claude
Code's usual account «personal», «work», and «client», which nobody is signed in to; Codex on one account beside them.

What is stopped has no process any more, what is started again has one, and a conversation that is carried is a new
session of the account it goes to, half a second later, so that a page sees «moving…». A session whose name has «archive»
in it is refused by the other account's CLI; every other goes. Load after `whole`, as `five_accounts`.
"""
from __future__ import annotations

import asyncio                                                               # the half second
from dataclasses import replace                                              # a session with its process, or without
from pathlib import Path

from ade.model.source import RESTART, STOP, own_row, Verdict, Check, LOGIN   # the acts; what one lacks
from ade.model.account import AccountView                                    # nobody is signed in
from ade.model.claude.entry import row_from_entry                            # a row, as a CLI lists it
from ade.model.source_list import AddedSource                                # one more account
from tests.fakes.clis.five_accounts import CODEX, HOME, USUAL, WORK, entry, having

CLIENT, SOON_S = "claude@client", 0.5
OUT = Verdict("claude-not-logged-in", "Claude Code (client) is not signed in \u00b7 made-up line", "Not logged in",
              ("made-up",), sign_in=True, lacks=LOGIN)
accounts = having((USUAL, WORK, CODEX))                                      # as the drawing has them


def signed_out(source) -> None:
    """An account nobody is signed in to, with no session."""
    source.signed_in, source.checked = AccountView("out", None, None, None), Check(OUT)


def moves(source) -> None:
    """An account whose sessions come, stop and start again."""
    ran, act = source.run, source.act

    async def run(line):
        """A conversation that is carried is a new session, a while later."""
        done = await ran(line)
        if line.argv[1] != "carry":
            return done
        await asyncio.sleep(SOON_S)
        name = line.argv[line.argv.index("--name") + 1]
        if "archive" in name:                                                # as a CLI may say
            return replace(done, code=1, stderr="this conversation cannot be read")
        n = 0x300 + len(source.lines)
        row = replace(own_row(row_from_entry(entry(n, name, "x", ("done", "idle"), {}))), cwd=line.cwd)
        source.rows, source.files[row.session_id] = (*source.rows, row), f"{HOME}/{n}.jsonl"
        return replace(done, stdout=f"backgrounded \u00b7 {row.id} (idle)\n")

    async def acts(verb, row):
        """Its process ends, or begins."""
        done = await act(verb, row)
        if verb in (STOP, RESTART):
            source.rows = tuple(replace(one, pid=None if verb == STOP else 9000, state="done", status=None)
                                if one.key == row.key else one for one in source.rows)
        return done
    source.run, source.act = run, acts


def prepare(adapters, root: Path) -> None:
    """The accounts, and a usual one that stops, starts again and takes a conversation too."""
    accounts(adapters, root)
    adapters.added.sources += (AddedSource(CLIENT, "claude", "client", f"{HOME}/.claude-client"),)
    adapters.added.folders.add(f"{HOME}/.claude-client")
    work = adapters.accounts.scripts["work"]
    adapters.accounts.scripts.update(client=signed_out, work=lambda source: (work(source), moves(source)))
    usual_moves(adapters)


def usual_moves(adapters) -> None:
    """The usual account's sessions stop, start again and take a conversation too."""
    cli = adapters.cli
    stop, respawn, launch = cli.stop, cli.respawn, cli.run_launch

    def with_pid(id: str, pid: "int | None") -> None:
        """The session's process, or none."""
        cli.entries = [{**{k: v for k, v in one.items() if k not in ("pid", "status")}, "state": "done",
                        **({"pid": pid, "status": "idle"} if pid else {})} if one.get("id") == id else one
                       for one in cli.entries]

    async def stopped(session, cwd):
        """`claude stop`."""
        cli.outcomes.pop("stop", None)                                       # the fake app's own refusal
        with_pid(session, None)
        return await stop(session, cwd)

    async def begun(session, cwd):
        """`claude respawn`."""
        cli.outcomes.pop("respawn", None)
        with_pid(session, 9001)
        return await respawn(session, cwd)

    async def launched(line):
        """`claude --bg --resume <file> --fork-session`: one more session, a while later."""
        cli.outcomes.pop("run_launch", None)
        done = await launch(line)
        if "--fork-session" not in line.argv:
            return done
        await asyncio.sleep(SOON_S)
        n = 0x200 + len(cli.entries)
        name = line.argv[line.argv.index("--name") + 1]
        cli.entries = [*cli.entries, {**entry(n, name, "x", ("done", "idle"), {}), "cwd": line.cwd}]
        return replace(done, stdout=f"backgrounded \u00b7 {n:08x} (idle)\n")
    cli.stop, cli.respawn, cli.run_launch = stopped, begun, launched
    for one in cli.entries:                                                  # each has said something
        path = Path(f"{HOME}/.claude/projects/x/{one['sessionId']}.jsonl")
        if not any(there.name == path.name for there in adapters.transcripts.files):
            adapters.transcripts.files[path] = b""
