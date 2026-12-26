"""A session of Claude Code goes on with its other account and comes back, in the whole backend: the real wiring over the
real adapters (`tests/contract/test_two_accounts.Both`), with a made-up `claude` that keeps one account per folder and
starts a copy where the real one does. The real `claude` is never run.

Would catch: a second conversation, or a second text, where there is to be one; an option that makes a copy; a session
that goes on in another mode with nothing said; a folder nobody trusts there that ends the move; a text of the other
account that is written over.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a line of a conversation

import pytest                                                                # the folder trusted there, or not

from ade.usecases.commands.table import PAGE_CALLER                          # a page's command, refused or not
from tests.contract.made_up_claude import FOLDER                             # whose account a run is
from tests.contract.test_two_accounts import A, HOME, TALK, WORK, Both       # two accounts; the conversation

# a new session is called by its first eight
THERE = f"{WORK}/{TALK[:8]}"


def texts(both: Both, id: str) -> list:
    """Every text of the conversation in that account."""
    return sorted((both.folders[id] / "projects").glob(f"*/{TALK}*"))


async def begun(both: Both, **work) -> None:
    """The conversation is the default account's alone, and in front."""
    for text in texts(both, WORK):
        text.unlink()                                                        # `Both` gives each one of its own
    both.claude.account(both.folders[WORK], entries=[], **work)
    notes = both.folders[HOME] / "jobs" / A / "tmp" / "notes.txt"            # its own: that row is never taken away
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("made up", encoding="utf-8")
    await both.until(lambda: both.drawn() == [A], "one session")
    await both.does("select", session=A)


@pytest.mark.parametrize("trusted", (True, False), ids=("trusted", "asked"))
def test_a_conversation_goes_to_the_other_account_and_back(tmp_path, trusted):
    """One row at each end, one id, one text under two names; each line in its own account's folder."""
    async def body():
        """There, then back, twice."""
        async with Both(tmp_path) as both:
            home, work = both.folders[HOME], both.folders[WORK]              # each account's folder
            await begun(both, untrusted=not trusted)
            await both.does("rename", session=A, label="the bill")           # as its person calls it
            moving = asyncio.ensure_future(both.does("carry", session=A, source="work", stop=True))  # it is at work
            if not trusted:                                                  # Claude Code asks in the pane, by itself
                await both.until(lambda: b"Do you trust this folder?" in b"".join(both.sink.out), "the question")
                assert both.drawn() == [A] and not moving.done()             # its row waits meanwhile
                both.backend.terminal.report(both.sink.page, "input", True)  # a key makes the pane this page's
                both.backend.terminal.send_input(both.sink.page, b"\r")      # its person's yes
            assert (await moving)["key"] == THERE
            await both.until(lambda: both.drawn() == [THERE], "one row, of the other account")
            ran = both.claude.runs("--bg")[-1]                               # the line that started it
            assert ran["argv"][:3] == ["--bg", "--resume", TALK] and "--fork-session" not in ran["argv"]
            assert ran["env"][FOLDER] == str(work) and ran["cwd"] == str(both.repo)  # with the account it goes to
            assert both.claude.whose("stop") == [None]                       # stopped by its own
            assert both.backend.hub.state()["view"]["selected"] == THERE     # in front still
            assert both.backend.hub.state()["rows"][0]["name"] == "the bill"
            (here,), (there,) = texts(both, HOME), texts(both, WORK)
            assert here.samefile(there) and not there.is_symlink()           # one text
            with there.open("a", encoding="utf-8") as file:                  # what is said there
                file.write(json.dumps({"type": "user", "message": {"role": "user", "content": "there"}}) + "\n")
            for source, key in (("", A), ("work", THERE), ("", A)):          # and back, and once more
                now = both.drawn()[0]
                assert (await both.does("carry", session=now, source=source, stop=True))["key"] == key
                await both.until(lambda: both.drawn() == [key], "one row")
            # each under the name of the folder it works in
            (here,), (there,) = texts(both, HOME), texts(both, WORK)
            assert here.samefile(there) and here.read_text().endswith('"there"}}\n')
            assert len(texts(both, HOME)) == len(texts(both, WORK)) == 1     # nothing put aside, no copy
            assert [len(both.claude.state(one)["entries"]) for one in (home, work)] == [1, 1]
            assert await both.does("history") == []                          # it is in the list
    asyncio.run(body())


@pytest.mark.parametrize("lines, stands", (
    ([("plan", "low")], ["plan", "low"]),                                    # as it was left
    ([("auto", "max"), ("acceptEdits", "high"), ("manual", None)], ["default", "high"]),  # the last word of each
    # the same conversation, as its person has it
    ([("bypassPermissions", "xhigh")], ["bypassPermissions", "xhigh"]),
    ([("a later one", "ultra")], ["default", None]),                         # not known: it asks; its own effort
    ([], ["default", None]),                                                 # nothing said: it asks
), ids=("plan", "changed", "bypass", "unknown", "none"))
def test_the_permission_mode_and_the_effort_go_along(tmp_path, lines, stands):
    """It may do what the person allowed it here, and never more."""
    async def body():
        """The conversation says them, a megabyte before its end; then the move."""
        async with Both(tmp_path) as both:
            await begun(both)
            with texts(both, HOME)[0].open("a", encoding="utf-8") as file:
                for mode, effort in lines:
                    said = [{"type": "permission-mode", "permissionMode": mode}] + \
                        ([{"type": "assistant", "effort": effort, "message": {}}] if effort else [])
                    file.write("".join(json.dumps(line) + "\n" for line in said))
                file.write((json.dumps({"type": "user", "message": "x" * 1000}) + "\n") * 1200)
            await both.does("carry", session=A, source="work", stop=True)
            argv = both.claude.runs("--bg")[-1]["argv"]
            given = [argv[argv.index(name) + 1] if name in argv else None for name in ("--permission-mode", "--effort")]
            assert given == stands
    asyncio.run(body())


def test_one_that_runs_in_the_other_account_is_started_nowhere(tmp_path):
    """Its row rests here, and it runs there, in a terminal: neither a click, nor a restart, nor the new-session
    panel, nor a move starts a second one; two texts of one id that went on apart are two sessions, and each is
    opened."""
    async def body():
        """Alive there, by a list that says so."""
        async with Both(tmp_path) as both:
            await begun(both)
            await both.does("carry", session=A, source="work", stop=True)
            await both.does("carry", session=THERE, source="", stop=True)
            home, work = both.folders[HOME], both.folders[WORK]
            both.claude.account(home, entries=[{**{k: v for k, v in one.items() if k != "pid"}, "state": "done"}
                                               for one in both.claude.state(home)["entries"]])
            await both.until(lambda: not both.backend.sessions.shown_rows()[0].pid, "it rests here")
            both.claude.account(work, entries=[{"kind": "interactive", "pid": 900_000_009, "cwd": str(both.repo),
                                                "startedAt": 1794970000000, "sessionId": TALK}])
            started = sum(len(both.claude.runs(verb)) for verb in ("--bg", "respawn", "--resume"))
            await both.until(lambda: len(both.claude.runs("attach")) >= 2, "each move opened its terminal")
            attached = len(both.claude.runs("attach"))
            assert attached == 2                                             # a program writes its run down once it began
            for command, args in (("restart", {"session": A}), ("carry", {"session": A, "source": "work", "stop": True}),
                                  ("resume", {"session_id": TALK, "folder": str(both.repo)}),
                                  ("trust", {"session_id": TALK, "folder": str(both.repo)}),
                                  ("delete", {"session": A})):
                answer = await both.backend.table.call(command, args, PAGE_CALLER)
                if both.drawn() != [A]:                                      # the row went where it runs
                    break
                assert not answer["ok"], command
            assert started == len(both.claude.runs("--bg")) + len(both.claude.runs("respawn")) + \
                len(both.claude.runs("--resume")) and len(both.claude.runs("attach")) == attached
            assert both.claude.runs("rm") == []
    asyncio.run(body())


@pytest.mark.parametrize("deleted", (True, False), ids=("delete", "forget"))
def test_a_delete_takes_what_was_set_aside_along_and_a_forget_leaves_it(tmp_path, deleted):
    """The ended tasks of that conversation, in the app's own folder; another one's stay either way."""
    async def body():
        """Two sets of this one's, one of another's; the session goes from both accounts."""
        async with Both(tmp_path) as both:
            await begun(both)
            aside = both.backend.adapters.env.app_dirs().data / "set-aside" / "tasks"
            other = aside / f"{TALK[:-1]}f-0a0a0a0a"
            mine = [aside / f"{TALK}-{end}" for end in ("0b0b0b0b", "0c0c0c0c")]
            for place in (*mine, other):
                place.mkdir(parents=True), (place / "1.json").write_text("a task")
            if deleted:
                await both.does("delete", session=A)
            else:
                await both.does("hide", session=A)
                await both.does("forget", session_id=TALK)
            assert both.claude.runs("rm") and both.drawn() == []
            assert [place.exists() for place in mine] == [not deleted] * 2 and (other / "1.json").exists()
    asyncio.run(body())
