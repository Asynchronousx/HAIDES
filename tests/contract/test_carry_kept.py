"""What a person has of a session when it goes on with its other account, in the whole backend (`Both`: the real wiring over
the real adapters, a made-up `claude` that keeps one account per folder; the real one is never run): the shells they
opened for it and what runs in them, the worktree that both stand in, the conversation itself.

Would catch: a dev server that ends with a move; a worktree taken away under the session that works in it; a session that
opens empty once its process has ended; a CLI's own name for a session in a file of the app's.
"""
import asyncio                                                               # the use cases are async
import os                                                                    # what runs, and where
import subprocess                                                            # a worktree
from pathlib import Path

import pytest                                                                # one way to forget, or the other

from ade import launcher
from ade.adapters.env import Env
from ade.model.own import all_listed, claimed
from ade.usecases.commands.table import PAGE_CALLER
from tests.contract.made_up_claude import session                            # an entry of a list
from tests.contract.test_two_accounts import A, GIT, HOME, TALK, WORK, Both  # two accounts; the conversation
from tests.fakes.browser import FakeBrowser
from tests.fakes.file_manager import FakeFileManager
from tests.usecases.rig import Sink

REST = {"name": "the bill", "state": "done", "status": "idle"}               # a session at rest


class Shells(Both):
    """With a shell of its person's on the PATH."""

    def built(self) -> launcher.Backend:
        """As `Both`."""
        env = {**self.claude.environment(), "SHELL": "/bin/sh", "PATH": f"{self.claude.bin}:/usr/bin:/bin"}
        adapters = launcher.adapters_over(Env(env))
        adapters.browser, adapters.file_manager, adapters.dialog = FakeBrowser(), FakeFileManager(), None
        adapters.claim = all_listed
        return launcher.build(adapters)


class Own(Both):
    """The first list is the person's; from then on the app's own rule says which session is one of its own."""

    def built(self) -> launcher.Backend:
        """As `Both`."""
        adapters, self.first = launcher.adapters_over(Env(self.claude.environment())), True
        adapters.browser, adapters.file_manager, adapters.dialog = FakeBrowser(), FakeFileManager(), None
        adapters.claim = lambda *read: (all_listed if self.first else claimed)(*read)
        return launcher.build(adapters)


def runs(folder: Path, line: str) -> bool:
    """Whether `line` runs in `folder` now."""
    for one in Path("/proc").iterdir():
        try:
            if one.name.isdigit() and os.readlink(one / "cwd") == str(folder) and \
                    (one / "cmdline").read_bytes().replace(b"\0", b" ").decode().strip() == line:
                return True
        except OSError:                                                      # gone, or another person's
            continue
    return False


async def at_rest(both: Both, folder: Path) -> None:
    """The one session, at rest in `folder`, in front."""
    for text in (both.folders[WORK] / "projects").glob(f"*/{TALK}.jsonl"):
        text.unlink()                                                        # it is the default account's alone
    both.claude.account(both.folders[HOME], entries=[session(A, str(folder), **REST)])
    both.claude.account(both.folders[WORK], entries=[])
    await both.until(lambda: [row["state"] for row in both.backend.hub.state()["rows"]] == ["done"], "at rest")
    await both.does("select", session=A)


def test_the_shells_go_along_and_what_runs_in_them_runs_on(tmp_path):
    """The drawer's and the Shell tab's, there and back."""
    async def body():
        async with Shells(tmp_path) as both:
            await at_rest(both, both.repo)
            drawer, tab = both.backend.shells, both.backend.tab_shells
            for shells in (drawer, tab):
                sink = Sink()
                page = shells.join(sink)
                sink.attach(shells, page), shells.resize(page, 80, 24), shells.report(page, "input", True)
            await both.does("shell", shown=True), await both.does("tab", tab="shell")
            await both.until(lambda: A in drawer._shells and A in tab._shells, "both shells")
            drawer._shells[A].shells[0].pty.feed_pty(b"sleep 7001 &\r"), tab._shells[A].pty.feed_pty(b"sleep 7002 &\r")
            both_run = lambda: runs(both.repo, "sleep 7001") and runs(both.repo, "sleep 7002")
            await both.until(both_run, "what they started")
            key = A
            for account in ("work", ""):
                key = (await both.does("carry", session=key, source=account, stop=False))["key"]
                await both.until(lambda: key in drawer._shells and key in tab._shells, "they stand with the new row")
                await asyncio.sleep(1.5)                                     # a read or two of the lists
                assert both_run() and both.backend.hub.view.shell and both.backend.hub.view.tab.value == "shell"
    asyncio.run(body())


@pytest.mark.parametrize("command", ("delete", "forget", "forget-all"))
def test_a_conversation_that_moved_goes_in_both_accounts_or_in_none(tmp_path, command):
    """Its row rests in the account it left too, with the worktree that both work in: Claude Code deletes it there
    first, then here. Another session that works in that worktree keeps all of it."""
    async def body():
        async with Both(tmp_path) as both:
            tree = both.repo / ".claude" / "worktrees" / "brave-otter"
            subprocess.run([*GIT, "worktree", "add", "-q", "-b", "otter", str(tree)], cwd=both.repo, check=True)
            await at_rest(both, tree)
            there = (await both.does("carry", session=A, source="work", stop=False))["key"]
            asked = {"session": there} if command == "delete" else {}
            if command != "delete":
                await both.does("hide", session=there)
                (past,) = await both.does("history")                         # once, where it went
                assert past["session_id"] == f"{WORK}/{TALK}"
                asked = {"session_id": past["session_id"]} if command == "forget" else {}
            home = both.folders[HOME]
            entries = both.claude.state(home)["entries"]
            both.claude.account(home, entries=[*entries, session("0000000e", str(tree), 9, **REST, )])
            shown = both.backend.sessions.shown_rows                         # what the list shows
            await both.until(lambda: any(row.id == "0000000e" for row in shown()), "another one")
            answer = await both.backend.table.call(command, asked, PAGE_CALLER)
            said = answer.get("error") or answer["result"]["failed"][0]["error"]
            assert "works in the same worktree" in said and both.claude.runs("rm") == [] and tree.is_dir()
            both.claude.account(home, entries=entries)                       # that one is gone, for good
            await both.until(lambda: len([row for row in both.backend.sessions.rows()]) == 2, "alone again")
            record = both.backend.sessions.record_of("")
            await record.forget("00000000-0000-4000-8000-00000000000e")
            assert "error" not in await both.backend.table.call(command, asked, PAGE_CALLER)
            assert both.claude.whose("rm") == [None, str(both.folders[WORK])]  # the one that may be kept comes first
            assert await both.does("history") == ([] if command != "delete" else await both.does("history"))
            if command != "delete":                                          # nothing of it is kept in either record
                assert all(TALK not in {one.session_id for one in record.entries()}
                           for _, record in both.backend.sessions.records())
    asyncio.run(body())


def test_one_whose_process_ended_before_its_next_prompt_opens_whole(tmp_path):
    """Claude Code ends a session at rest after a while: a click wakes the very session, and begins no other."""
    async def body():
        async with Own(tmp_path) as both:
            await at_rest(both, both.repo)
            both.first = False
            there = (await both.does("carry", session=A, source="work", stop=False))["key"]
            row = both.backend.hub.state()["rows"][0]
            assert row["words"] == "" and row["name"] == "the bill"          # not «waiting for your first prompt»
            shown = f"attached to {TALK[:8]}".encode()
            await both.until(lambda: shown in b"".join(both.sink.out), "its terminal")
            work = both.folders[WORK]
            both.claude.account(work, entries=[{**{k: v for k, v in one.items() if k != "pid"}}
                                               for one in both.claude.state(work)["entries"]])
            await both.until(lambda: not both.backend.sessions.shown_rows()[0].pid, "its process has ended")
            attached = len(both.claude.runs("attach"))
            await both.does("select", session=there, now=True)
            await both.until(lambda: len(both.claude.runs("attach")) > attached, "it is opened again")
            assert both.drawn() == [there] and len(both.claude.runs("--bg")) == 1
    asyncio.run(body())
