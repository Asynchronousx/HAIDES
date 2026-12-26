"""Hiding a session of a described CLI (`usecases/hiding` over `usecases/held_stop`), in the whole backend: its CLI's
server goes on with a turn whether a terminal is open or not, so a row that leaves the list takes its work with it.
Would catch: a session that nobody sees any more and that goes on writing files.
"""
import asyncio                                                               # a hide under way
import shutil                                                                # a program that is taken away

from ade.model.claude.entry import row_from_entry                            # a row of Claude Code
from ade.model.record import HIDDEN                                          # out of the list
from ade.model.session import to_stop                                        # the rule
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.held_app_rig import HeldApp                              # the whole backend, and a made-up CLI
from tests.usecases.rig import Rig, entry                                    # Claude Code, and what it lists

ESCAPE = b"\x1b"                                                             # what the made-up CLI's file names


async def left(app: HeldApp, word: str = "state=working") -> str:
    """A session that was doing this when its terminal closed, its program with it: its key."""
    key = await app.started()
    app.says(word)
    await app.passes(4)                                                      # some words have to stand first
    await app.held._parts.views.close(key)
    await app.passes(1)
    row = app.its(key)
    assert row.pid is None and row.said_at, word
    return key


async def hides(app: HeldApp, name: str = "hide", **args) -> dict:
    """The command, while the program in each terminal that it opens says that it is at work: its answer."""
    count, doing = len(app.terminals), asyncio.ensure_future(app.table.call(name, args, PAGE_CALLER))

    def answered() -> bool:
        """Whether it has; a new terminal says its first word meanwhile."""
        nonlocal count
        if len(app.terminals) > count and app.terminals[-1].opened:
            count = len(app.terminals)
            app.says("state=working")
        return doing.done()
    await app.until(answered, 0.05)
    await app.passes(0.3)
    return doing.result()


def drawn(app: HeldApp) -> "dict[str, list]":
    """What a person can do with each row of the list, by its key."""
    return {row["key"]: row["actions"] for row in app.rows()}


def test_a_hide_ends_the_work_of_one_whose_terminal_is_closed(tmp_path):
    """Its row offers a stop as well. The hide opens a terminal on it, presses the key and closes it. One that rested,
    or that waited for a sign-in, had nothing to end: it is hidden, and nothing is typed anywhere."""
    # Catches: a turn that goes on in the CLI's server after its row has gone.
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        for word, ends in (("state=working", True), ("state=blocked:kind=permission", True), ("state=done", False),
                           ("state=blocked:kind=auth", False)):
            key, count = await left(app, word), len(app.terminals)
            assert ("stop" in drawn(app)[key]) == (word != "state=done"), word
            assert (await hides(app, session=key))["ok"], word
            assert key not in drawn(app) and app.held._parts.views.count == 0, word
            assert [one.fed for one in app.terminals[count:]] == ([[ESCAPE]] if ends else []), word
        assert {one.state for one in app.adapters.record.of("madeup").record.entries.values()} == {HIDDEN}
        await app.end()
    asyncio.run(test())


def test_a_hide_that_cannot_end_the_work_hides_nothing(tmp_path):
    """The key does nothing in its program: the reason is said, the row is in the list, and its terminal is open."""
    # Catches: work that goes on, taken out of the list with a word of success.
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key, make = await left(app), app.held._parts.views._new_pty

        def deaf():
            """A terminal whose program does nothing with what is typed."""
            one = make()
            one.program = None
            return one
        app.held._parts.views._new_pty = deaf
        answer = await hides(app, session=key)
        assert not answer["ok"] and "Made up has not ended its turn within 5 s" in str(answer), answer
        assert key in drawn(app) and app.its(key).pid is not None
        answer = await hides(app, "hide-all")                                # each row is told apart
        assert answer["result"]["hidden"] == [] and answer["result"]["failed"][0]["key"] == key, answer
        await app.end()
    asyncio.run(test())


def test_one_that_can_be_given_no_terminal_is_hidden_all_the_same(tmp_path):
    """Its CLI is gone from this computer: nothing here can end what it did, so a stop says why. A hide, all that is
    left to a person, takes it out of the list."""
    # Catches: a row that nobody can ever get rid of.
    async def test():
        app = await HeldApp(tmp_path).begin()
        app.join()
        one, two = await left(app), await left(app)
        shutil.move(app.root / "bin" / "madeup", app.root / "elsewhere")
        answer = await hides(app, "stop", session=one)
        assert "it cannot be opened again: madeup is not on the PATH" in str(answer) and one in drawn(app), answer
        assert (await hides(app, session=one))["ok"] and [*drawn(app)] == [two]
        assert (await hides(app, "hide-all"))["result"] == {"hidden": [two], "failed": []} and drawn(app) == {}
        await app.end()
    asyncio.run(test())


def test_a_session_of_claude_code_is_stopped_as_before():
    """While its process lives, whatever it says that it does; one without a process never."""
    # Catches: `claude stop` run for a session that has ended, because it is listed as working.
    for state in ("working", "blocked", "done", "stopped"):
        listed = entry("0000000a", state=state)
        assert to_stop(row_from_entry(listed)) == ("pid" in listed)
        listed.pop("pid", None)
        assert not to_stop(row_from_entry(listed))


def test_a_stop_of_claude_code_that_never_ran_hides_nothing(tmp_path):
    """Its process lives, and a script that stands for `claude` answers as a shell does for a program that is not there:
    nothing was stopped, so the row is in the list again."""
    # Catches: a session that runs on with no row, because its stop was taken for one of a session with no terminal.
    async def test():
        rig = Rig(tmp_path, [entry("0000000a")])
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        rig.cli.outcomes["stop"] = (127, "", "made-up: claude: command not found")
        answer = await rig.table.call("hide", {"session": "0000000a"}, PAGE_CALLER)
        assert not answer["ok"] and "command not found" in str(answer), answer
        assert "0000000a" in [row["key"] for row in rig.hub.state()["rows"]]
    asyncio.run(test())
