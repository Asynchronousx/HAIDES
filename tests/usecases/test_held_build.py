"""The described CLIs as the launcher joins them (`usecases/held_build`). Would catch: an app without any that cannot
start or end, and one on another system that takes its paths for no paths.
"""
import asyncio                                                               # the app is one loop

from ade.adapters import hosted                                              # what each system has
from ade.adapters._process import Ran                                        # what a run answers
from ade.adapters.descriptions import Found                                  # what no file says
from ade.model.command_line import CommandLine                               # one of a CLI's
from ade.model.path_form import WINDOWS                                      # it writes a path in several ways
from ade.usecases.held_build import held_adapters, held_over                 # under test
from tests.fakes.env import FakeEnv                                          # folders of the test's own
from tests.usecases.held_app_rig import TEXT, HeldApp                        # the app with one of them
from tests.usecases.rig import Rig                                           # and without

TOLD = TEXT.replace('from = "ours"', 'from = "report"').replace(
    'start = ["--session", "{id}"]', "start = []").replace('["--session", "{id}", "--prompt', '["--prompt')
                                                                             # its program tells the id itself


def test_an_app_that_no_described_cli_joins(tmp_path):
    """It is asked the same as any other, at the start and at the end, and nothing is read, opened or asked about."""
    # Catches: every test of the launcher, whose parts hold none of them.
    async def test():
        app = Rig(tmp_path, [])
        a, sources = app.adapters, app.backend.sources
        held = held_over(None, a.env, a.clock, a.log, a.new_pty, app.hub, app.settings, sources)
        assert await held.look() == Found() and await held.addable(()) == ([], [])
        await held.reopen("0000000a")
        assert held.losing() == () and len(sources.all()) == 1
        await held.end()
        assert app.ptys == []
    asyncio.run(test())


def test_a_folder_told_on_another_system(tmp_path):
    """The hub knows the system the app runs on: a folder that a program tells is taken as that system writes it."""
    # Catches: a session that cannot be opened again on one system only.
    async def test():
        app = await HeldApp(tmp_path, text=TOLD, system=WINDOWS).begin()
        key = await app.started(folder="C:/work")
        app.tells("madeup", "--session", "0a0b0c0d", cwd="C:\\work\\tree")
        await app.passes(0.3)
        row = app.its(key)
        assert (row.raw["id"], row.cwd) == ("0a0b0c0d", "C:/work/tree")
    asyncio.run(test())


def test_their_lines_run_as_this_system_runs_a_program(tmp_path, monkeypatch):
    """What the table gives for the system the app is on, for the look at the PATH as for the start; a server's start
    goes the same way."""
    # Catches: a packaged app on another system that finds no CLI, or starts one in a way that system does not know.
    asked = []

    async def run(argv, *rest) -> Ran:
        """The system's own."""
        asked.append(tuple(argv))
        return Ran(0, b"", b"", False)
    monkeypatch.setattr(hosted, "run", lambda: run)
    monkeypatch.setattr(hosted, "installed", lambda: lambda name, variables, followed: f"/{name}/{followed}")
    given = held_adapters(FakeEnv(tmp_path))

    async def test():
        assert await given.lines.program("madeup", {}) == "/madeup/False"
        await given.lines.run(CommandLine(("/madeup", "list"), "/"), {}, 1.0)
        await given.outlive.start(CommandLine(("/madeup", "start"), "/"), {}, 1.0, "Made up")
    asyncio.run(test())
    assert asked[0] == ("/madeup", "list") and asked[-1][-2:] == ("/madeup", "start") and len(asked) == 3
