"""A coding CLI that a person adds, in the whole backend: the real wiring over the real adapters
(`launcher.adapters_over`, `build`, `start`), with the made-up CLI of `tests/programs/made_up_cli.py`, its server and
real terminals, beside a made-up `claude`. Its file is the person's own, in the app's settings folder.

Would catch: a CLI that is not found where the app runs, two accounts that share a folder, a start that takes the pane's
way, work that ends with its account, or sessions that are not there when the account is added again.
"""
import asyncio                                                               # the use cases are async
import tomllib                                                               # the name in a file

from ade import launcher                                                     # the real composition
from ade.adapters.env import Env                                             # the environment of a start
from ade.adapters.log import FILE_NAME                                       # the app's own log
from ade.model.source import source_of                                       # whose row a key names
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page's command; a script's
from tests.contract.made_up_claude import MadeUpClaude                       # the app's own CLI
from tests.fakes.browser import FakeBrowser                                  # no window is opened
from tests.fakes.file_manager import FakeFileManager                         # and no folder shown
from tests.usecases.held_rig import MadeUp, until                            # the program, and what a test starts
from tests.usecases.source_rig import LINES, SERVER                          # its lines, as a file has them
from tests.usecases.rig import Sink                                          # a page's terminal socket

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
FILE = f"""name = "madeup"
label = "Made up"
program = "madeup"
versions = []
{SERVER}[account]
variable = "MADEUP_HOME"
[lines]
{LINES["ours"]}"""


class App:
    """The backend over both programs, with a page at its pane."""

    def __init__(self, made: MadeUp, file: str = FILE, **more: str):
        """Built; nothing is run. `file` describes the made-up CLI, `more` is set where the app is started. The
        accounts' folders have short names, for the sockets in them."""
        claude, path = MadeUpClaude(made.folder / "claude"), f"{made.program.parent}:/usr/bin:/bin"  # its own CLI: no
        given = claude.environment(**{**made.variables(**more), "PATH": f"{claude.bin}:{path}"})  # session, nobody in
        adapters = launcher.adapters_over(Env({**given, "HOME": str(claude.home)}))  # the real ones
        adapters.browser, adapters.file_manager, adapters.dialog = FakeBrowser(), FakeFileManager(), None
        clis = adapters.env.app_dirs().config / "clis"                       # a person's own files
        clis.mkdir(parents=True, exist_ok=True)                              # there when the app starts again
        (clis / f"{tomllib.loads(file)['name']}.toml").write_text(file, encoding="utf-8")
        self.log = adapters.env.app_dirs().data / FILE_NAME                  # what the app writes down of itself
        self.made, self.claude, self.backend, self.sink = made, claude, launcher.build(adapters), Sink()

    async def begin(self) -> "App":
        """Started as the launcher starts it, a page at the pane."""
        await launcher.start(self.backend)
        pane = self.backend.terminal
        page = pane.join(self.sink)
        self.sink.attach(pane, page), pane.resize(page, 100, 30)             # its size, told
        pane.report(page, "visible", True), pane.report(page, "on_screen", True)
        return self

    async def end(self) -> None:
        """Stopped as the launcher stops it. Then what is still under way is cancelled and waited for, as at the end of
        the app's process: a line of a CLI that ran on would write in a folder that is gone."""
        await launcher.stop(self.backend)
        rest = asyncio.all_tasks() - {asyncio.current_task()}                # a read of a list that nobody waits for
        for task in rest:
            task.cancel()                                                    # its line is killed
        await asyncio.gather(*rest, return_exceptions=True)

    async def does(self, command: str, /, caller: Caller = PAGE_CALLER, **args) -> object:
        """One command, which must work; what it answers."""
        answer = await self.backend.table.call(command, args, caller)
        assert answer["ok"] is True, (command, args, answer)
        return answer["result"]

    def rows(self) -> "dict[str, str]":
        """What each session of the list does, by its key."""
        return {row["key"]: row["state"] for row in self.backend.hub.state()["rows"]}

    def shows(self, words: str) -> bool:
        """Whether the pane was given these words."""
        return words.encode() in b"".join(self.sink.out)


def test_a_cli_added_forgotten_and_added_again(tmp_path):
    """Found because its file and its program are there, in the app once it is added: a person's start and a script's,
    each on an account of its own; forgotten while it works, its server goes on, and added again it has its session."""
    async def case():
        made = MadeUp()
        app = await App(made).begin()
        try:
            can = {one["cli"]: one["found"] for one in (await app.does("accounts"))["addable"]}
            await app.does("account-add", name="Made up", cli="madeup")
            other = await app.does("account-add", name="work", cli="madeup", folder=str(made.folder / "w"))
            mine = (await app.does("start", folder=str(made.work), prompt="work 60", source="Made up"))["key"]
            theirs = (await app.does("start", SCRIPT, folder=str(made.work), prompt="hello", source="work"))["key"]
            await until(lambda: app.rows().get(mine) == "working" and app.rows().get(theirs) in ("idle", "done"))
            await until(lambda: app.shows("state working"))                  # the person's own is in the pane, at once
            began = made.listed()
            await app.does("account-forget", source="Made up")
            forgotten, after = app.rows(), made.listed()
            await app.does("account-add", name="Made up", cli="madeup")
            await until(lambda: mine in app.rows())
            await app.does("select", session=mine, now=True)
            await until(lambda: app.rows()[mine] == "working")               # its terminal is there again
            return can, other, (mine, theirs), (began, after), forgotten
        finally:
            await app.end()
            made.home = made.folder / "w"                                    # the server of the second account
            made.server("stop")
            made.home = made.folder / "home"
            await made.end()
    can, other, (mine, theirs), (began, after), forgotten = asyncio.run(case())
    assert can == {"claude": True, "agy": False, "codex": False, "madeup": True, "opencode": False,
                   "pi": False, "dcode": False}  # one more of its own
    assert (other["source"], other["made"], other["signed_in"]) == ("madeup@work", True, None)
    assert (source_of(mine), source_of(theirs)) == ("madeup", "madeup@work")
    assert [one[1:] for one in began] == [["working", "work 60"]] == [one[1:] for one in after]  # it goes on by itself
    assert list(forgotten) == [theirs]


def test_a_computer_without_claude_code_begins_with_the_cli_it_has(tmp_path):
    """No `claude` on the PATH: the pane names the CLI that is there; what its control sends adds it, and a session of it
    runs and is in the pane. Nothing is ever said of Claude Code but the card's last line."""
    async def case():
        made = MadeUp()
        app = App(made)
        (app.claude.bin / "claude").unlink()                                 # as on a computer that never had it
        problems = []
        app.backend.hub.subscribe(lambda tree: problems.append(tree["rows_problem"]))
        await app.begin()
        try:
            card = lambda: app.backend.hub.state()["terminal"]["card"]       # what the pane says
            await until(lambda: card() and card()["kind"] == "others")       # the first check has ended
            first = card()
            await app.does("account-add", **first["control"]["add"])         # the press
            await until(lambda: card()["kind"] == "none")                    # the start card
            mine = (await app.does("start", folder=str(made.work), prompt="hello", source="Made up"))["key"]
            await until(lambda: app.rows().get(mine) in ("idle", "done"))
            await until(lambda: app.shows("state "))                         # its own screen, in the pane at once
            return first, [one for one in problems if one and one["kind"] == "claude"]
        finally:
            await app.end()
            made.server("stop")
            await made.end()
    first, said = asyncio.run(case())
    assert (first["title"], first["control"]["words"]) == ("Made up is on this computer", "add Made up")
    assert first["foot"].startswith("Claude Code was not found.") and said == []
