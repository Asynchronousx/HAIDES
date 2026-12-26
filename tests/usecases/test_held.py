"""The described CLIs as a whole (`usecases/held`): what can join the app, what leaves it, what the launcher starts and
ends. Would catch: one broken file that hides the others, a start that opens everything at once, and an app that ends
before it has written what was said.
"""
import asyncio                                                               # the whole start is a coroutine
from dataclasses import replace                                              # the app on another CLI

import pytest                                                                # its folders

from ade.adapters.descriptions import BadFile, Descriptions                  # the files, really read
from ade.model.held.entry import Entry                                       # what was kept
from ade.model.held.words import absent, signed_out                          # what the window says of one
from ade.model.cli_description import parse                                  # a file's text
from ade.model.palette import BUILTIN, from_file                             # the colours a terminal answers with
from ade.usecases.held import OURS, Held                                     # under test
from ade.usecases.held_source import Parts                                   # the outside world
from ade.usecases.held_views import HeldViews                                # the terminals
from ade.usecases.sources import Sources                                     # the app's sources
from tests.fakes.cli_lines import FakeCliLines                               # their short lines
from tests.fakes.clock import FakeClock                                      # time that a test moves
from tests.fakes.env import FakeEnv                                          # the app's folders
from tests.fakes.held_store import FakeHeldStore                             # what was kept
from tests.fakes.log import FakeLog                                          # what is said
from tests.fakes.outlive import FakeOutlive                                  # a server's start
from tests.fakes.pty_bridge import FakePty                                   # a terminal without a program
from tests.fakes.source import FakeSource                                    # the app's own CLI
from tests.usecases.held_usual import join_usual                             # how one joins

TEXT = '''name = "{name}"
label = "{name}!"
program = "{name}"
versions = []
marks = ["{name}_SESSION"]
[lines]
start = []
resume = ["resume", "{{id}}"]
[id]
from = "report"
shape = "{{hex:8}}"
'''


def kept(n: int, state: str, open: bool = True) -> Entry:
    """A session of the last run."""
    return Entry(f"{n:08x}" + "0" * 24, "/work", n, f"{n:08x}", f"no {n}", state, begun=True, open=open)


class Rig:
    """Two CLIs described by files, and one file that is broken."""

    def __init__(self, tmp_path):
        """Nothing read."""
        shipped, own = tmp_path / "shipped", tmp_path / "config" / "haides" / "clis"
        for folder in (shipped, own, tmp_path / "bin"):
            folder.mkdir(parents=True)
        for name in ("one", "two"):
            (shipped / f"{name}.toml").write_text(TEXT.format(name=name), encoding="utf-8")
            (tmp_path / "bin" / name).write_text("", encoding="utf-8")
            (tmp_path / "bin" / name).chmod(0o700)
        (own / "bad.toml").write_text('name = "bad"\n', encoding="utf-8")
        self.env, self.log, self.store, self.ptys = FakeEnv(tmp_path), FakeLog(), FakeHeldStore(), []
        self.env.pty_environment = lambda: {"PATH": str(tmp_path / "bin"), "one_SESSION": "1", "MINE": "1"}
        self.clock, self.default = FakeClock(), FakeSource("", "Claude")
        self.sources = Sources({"": self.default})
        views = HeldViews(self.pty, self.clock, self.log, lambda: from_file(BUILTIN["haides"]), lambda: (100, 30))
        self.views = views
        self.held = Held(Descriptions(self.env, shipped),
                         Parts(self.env, self.clock, self.log, self.store, FakeCliLines(), FakeOutlive(), views),
                         self.sources)

    def pty(self) -> FakePty:
        """One more terminal, kept."""
        self.ptys.append(FakePty())
        return self.ptys[-1]


def test_a_cli_joins_when_it_is_added_and_a_broken_file_hides_none(tmp_path):
    """The two that can be used are an offer until an account of each joins, with the sessions it kept; the third is
    named with its wrong key, also to who asks for it."""
    # Catches: a typing slip in a file of the person's that takes every other CLI out of the window, and a CLI that is
    # in the app because it is on the computer.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["one"] = (kept(1, "done"),)
        found = await rig.held.look()
        assert [one.name for one in found.good] == ["one", "two"] and rig.sources.all() == (rig.default,)
        await join_usual(rig.held, rig.sources, "one", "two")
        assert [rig.sources.of(f"{name}/x").source.label for name in ("one", "two")] == ["one!", "two!"]
        assert rig.sources.default is rig.default
        assert [row.name for row in (await rig.sources.of("one/x").read_rows()).rows] == ["no 1"]
        assert (await rig.sources.of("two/x").read_rows()).rows == ()
        bad, = found.bad
        assert bad.path.endswith("clis/bad.toml") and "label" in bad.message
        with pytest.raises(ValueError, match="the file that describes bad cannot be used: .*clis/bad.toml: .*label"):
            rig.held.maker("bad")
        with pytest.raises(ValueError, match="no file describes a coding CLI called three; those described: one, two"):
            rig.held.maker("three")
    asyncio.run(test())


def test_what_any_of_them_leaves_behind_is_kept_from_all(tmp_path):
    """The app was started from a session of the first: the second does not take itself for part of it either."""
    # Catches: a CLI that finds another one's session in its environment.
    async def test():
        rig = Rig(tmp_path)
        await join_usual(rig.held, rig.sources, "one", "two")
        assert all(set(rig.sources.of(key).environment()) == {"PATH", "MINE"} for key in ("one/x", "two/x"))
    asyncio.run(test())


def test_the_name_of_the_cli_the_app_runs_on(tmp_path):
    """No file can take it: what is kept of an account names its CLI by that word alone."""
    # Catches: accounts of one CLI that are read, at the next start, as accounts of another.
    async def test():
        rig = Rig(tmp_path)
        rig.default.source = replace(rig.default.source, cli="two")
        found = await rig.held.look()
        assert [one.name for one in found.good] == ["one"] and found.bad[-1] == BadFile("two", OURS)
        with pytest.raises(ValueError, match="cannot be used: two: the app runs on a CLI of this name"):
            rig.held.maker("two")
    asyncio.run(test())


def test_one_that_leaves_and_comes_back(tmp_path):
    """Its terminals are hung up and what they said last is written; the other CLI's stay open; it comes back with its
    sessions. One that is no described CLI is left alone."""
    # Catches: a program that runs on in the app with no row to reach it by, and a session lost with its account.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files.update(one=(kept(1, "working"),), two=(kept(2, "working"),))
        await join_usual(rig.held, rig.sources, "one", "two")
        again = asyncio.ensure_future(rig.held.reopen(None))
        await opened(rig, 2)
        for pty in rig.ptys:                                                 # each is asked for its first word
            pty.emit(b"\x1b]7501;state=blocked\x07")
        await again
        assert [row.key for row in rig.held.at_work("one")] == ["00000001"] and rig.held.at_work("") == ()
        rig.sources.remove("one")
        await rig.held.leave("one")
        await rig.held.leave("")                                             # the app's own CLI
        hung = {pty.opened.argv[-1]: pty.hung_up for pty in rig.ptys}
        assert hung == {"00000001": True, "00000002": False} and rig.views.count == 1
        assert [one.state for one in rig.store.files["one"]] == ["blocked"]
        assert [row.key for row in rig.held.losing()] == ["00000002"] and rig.held.at_work("one") == ()
        await join_usual(rig.held, rig.sources, "one")
        assert [row.key for row in (await rig.sources.of("one/x").read_rows()).rows] == ["00000001"]
    asyncio.run(test())


def test_what_is_opened_again_at_a_start(tmp_path):
    """The session that was shown, then those at work or waiting, of both CLIs, two at a time; the others wait for a
    click, and so does one whose terminal the person had closed."""
    # Catches: a start that opens forty programs; a question nobody is shown again; a hidden session that comes back.
    async def test():
        rig = Rig(tmp_path)
        rig.store.files["one"] = (kept(1, "done"), kept(2, "working"), kept(3, "idle"))
        rig.store.files["two"] = (kept(4, "blocked"), kept(5, "done"), kept(6, "working", open=False))
        await join_usual(rig.held, rig.sources, "one", "two")
        write, open_then = rig.store.write, []

        async def noted(*what):
            """How many terminals are open while the file is written."""
            open_then.append(rig.views.count)
            await write(*what)
        rig.store.write = noted
        again = asyncio.ensure_future(rig.held.reopen("two/00000005"))
        await opened(rig, 2)
        first, other = sorted(rig.ptys, key=lambda pty: pty.opened.argv[-1] != "00000005")
        first.emit(b"\x1b]7501;state=idle\x07")                              # it has drawn: the third may start
        await opened(rig, 3)
        for pty in (other, rig.ptys[2]):
            pty.emit(b"\x1b]7501;state=working\x07")
        await again
        resumed = [pty.opened.argv[-1] for pty in rig.ptys]                  # two side by side, then the next
        assert sorted(resumed[:2]) == ["00000002", "00000005"] and resumed[2:] == ["00000004"]
        assert [row.key for row in rig.held.losing()] == ["00000002", "00000004", "00000005"]  # they have no server
        await rig.held.end()
        assert all(pty.hung_up and not pty.signalled for pty in rig.ptys) and rig.views.count == 0
        said = {one.id: one.state for name in ("one", "two") for one in rig.store.files.get(name, ())}
        assert said["00000004"] == "working" and said["00000003"] == "idle"  # what each said last
        assert open_then and set(open_then) == {3}                           # first: a program may take its time to end
    asyncio.run(test())


async def opened(rig, count: int) -> None:
    """Until so many terminals are open, and no more: they come through a worker thread."""
    for _ in range(400):
        if len(rig.ptys) >= count and rig.ptys[-1].opened:
            break
        await asyncio.sleep(0.001)
    await asyncio.sleep(0.02)                                                # time for one too many
    assert len(rig.ptys) == count


@pytest.mark.parametrize("words", [absent, signed_out])
def test_what_the_window_says_of_one(words):
    """The CLI's name in the title, and what to type as the last line of the card."""
    # Catches: a card that says what is wrong and not what to do.
    own = parse(TEXT.format(name="one") + '[account]\nlogin = ["login", "--now"]\n', "one")
    verdict = words(own, own.label)
    assert "one!" in verdict.title and "one!" in verdict.line
    assert verdict.lines[-1] == ("one" if words is absent else "one login --now")
