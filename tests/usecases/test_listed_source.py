"""A described CLI that lists its sessions itself, as a source of sessions (`usecases/listed_source`): first with
made-up answers of its lines, then over the program that runs (`tests/programs/made_up_cli.py`), as
`tests/programs/madeup-lists.toml` describes it. Would catch: a list that failed shown as an empty one, a line run on
another session or in another folder than its own, a session that depends on the app's terminal.
"""
import asyncio                                                               # its lines are awaited
import inspect                                                               # the port's names and forms
import json                                                                  # an answer, on the page and of the program
import re                                                                    # the page's example
import subprocess                                                            # a session that somebody else starts
from pathlib import Path                                                     # the file that describes it

import pytest                                                                # expected refusals

from ade.adapters.cli_lines import LONGEST, CliLines                         # how much is read; the real one
from ade.adapters.clock import Clock                                         # the real one
from ade.adapters.pty_bridge import Pty                                      # a real terminal
from ade.adapters.source_port import SessionSource                           # what every source answers
from ade.model.account import IN, OUT, UNKNOWN                               # whether somebody is signed in
from ade.model.cli_description import parse                                  # a CLI as a file describes it
from ade.model.command_line import PROMPT_MARK, CliError, CommandLine, ListShapeError  # its lines, and their errors
from ade.model.model_list import ModelList                                   # the models as they are known
from ade.model.path_form import LINUX, WINDOWS                               # how a system writes a path
from ade.model.source import (BACKGROUND, DELETE, LINE, LISTED, LOGS, PANE, RESTART, STOP, NotOffered,  # what is
                              Resume, Start)                                 # asked, and offered
from ade.usecases.held_source import Parts                                   # what every described CLI is given
from ade.usecases.listed_source import ListedSource                          # under test
from tests.fakes.cli_lines import FakeCliLines                               # its lines, answered by a test
from tests.fakes.clock import FakeClock                                      # time that a test moves
from tests.fakes.env import FakeEnv                                          # the app's folders and variables
from tests.fakes.log import FakeLog                                          # the app's log
from tests.usecases.held_rig import MadeUp                                   # the program on a PATH of its own
from tests.usecases.source_rig import MadeEnv, until_true                    # what it runs with; a wait with an end

FILE = Path(__file__).parents[1] / "programs" / "madeup-lists.toml"          # the program, as one that has a list
FULL = FILE.read_text(encoding="utf-8")
PAGE = Path(__file__).parents[2] / "docs" / "your-cli.md"                    # what is told to whoever makes a CLI
LEAST = FULL.partition("[sessions]")[0] + '''[sessions]
list = ["sessions"]
attach = ["attach", "{id}"]
id = "id"
state = "doing.now"
folder = "folder"
'''
ONE = '{"id": "a1", "doing": {"now": "%s"}, "folder": "/work", "pid": 7}'    # an entry of its list


class Rig:
    """The source, and what its lines answer."""

    def __init__(self, tmp_path, text: str = FULL, id: "str | None" = None, home: "str | None" = None,
                 host: str = LINUX):
        """Its program is on the PATH."""
        self.program = tmp_path / "bin" / "madeup"
        self.program.parent.mkdir(exist_ok=True)
        self.program.write_text("", encoding="utf-8")
        self.program.chmod(0o700)
        self.env, self.lines, self.clock, self.changes = FakeEnv(tmp_path), FakeCliLines(), FakeClock(), 0
        self.env.pty_environment = lambda: {"PATH": str(self.program.parent), "MADEUP_SESSION": "of its parent"}
        self.source = ListedSource(parse(text, "madeup-lists"), Parts(
            self.env, self.clock, FakeLog(), None, self.lines, None, None, (("MADEUP_SESSION",),), host), id, home)
        self.source.on_change = self.changed

    def changed(self) -> None:
        """The rows are to be read again."""
        self.changes += 1

    def lists(self, *entries: str) -> None:
        """From now on its list has these."""
        self.lines.prints[("sessions",)] = (0, '{"sessions": [%s]}' % ", ".join(entries))

    async def rows(self) -> tuple:
        """The list now."""
        return (await self.source.read_rows()).rows


def test_it_answers_the_whole_port(tmp_path):
    """Every name of the port, asked and answered in the same form."""
    # Catches: a method another source has, which fails here the first time a person needs it.
    source = Rig(tmp_path).source
    for name, wanted in inspect.getmembers(SessionSource, inspect.isfunction):
        if not name.startswith("_"):
            assert str(inspect.signature(getattr(ListedSource, name))) == str(inspect.signature(wanted)), name
    assert {"source", "conversations", "on_change"} <= set(vars(source))


def test_what_it_offers_is_what_its_file_says(tmp_path):
    """A file with everything, and the least one there can be."""
    # Catches: a button for something the CLI has no line for; a session that the app believes to end with its terminal.
    full, least = (Rig(tmp_path, text).source.source for text in (FULL, LEAST.replace("[sess", "waits = true\n[sess")))
    assert (full.id, full.label, full.home) == ("madeup-lists", "Made up, with a list", None)
    for can in (full.can, least.can):
        assert (can.open, can.live, can.elsewhere, can.survives_pane, can.resume) == (LINE, LISTED, True, True, ())
    assert full.can.start == (PANE, BACKGROUND) and full.can.acts == {STOP, DELETE, LOGS}
    assert full.can.agent_view and full.can.account and not full.can.waiting
    assert least.can.waiting and not (least.can.start or least.can.acts or least.can.agent_view or least.can.account)


def test_its_list_is_asked_in_the_home_with_the_person_s_variables(tmp_path):
    """The program where it is now, its own line, and nothing of a session that the app was started from."""
    # Catches: a list read in the folder of the last session, which some CLIs take for a filter.
    async def test():
        rig = Rig(tmp_path)
        rig.lists(ONE % "busy")
        assert [(row.id, row.state, row.cwd, row.pid) for row in await rig.rows()] == [("a1", "working", "/work", 7)]
        assert rig.lines.ran == [CommandLine((str(rig.program), "sessions"), str(rig.env.app_dirs().home))]
        assert rig.lines.variables == [{"PATH": str(rig.program.parent)}]
    asyncio.run(test())


@pytest.mark.parametrize("code, printed, error, said", [
    (3, "nobody is signed in\nmore of it", CliError, "`madeup sessions` failed with exit code 3: nobody is signed in"),
    (1, "", CliError, "`madeup sessions` failed with exit code 1"),
    (None, '{"sessions": []}', CliError, "`madeup sessions` did not answer within 30 s"),
    (0, "no sessions", ListShapeError, "`madeup sessions` printed no JSON: Expecting value: line 1 column 1 (char 0)"),
    (0, '{"others": []}', ListShapeError, "`madeup sessions` printed JSON with no list under `sessions`"),
    (0, '{"sessions": []}' + " " * LONGEST, ListShapeError,
     "`madeup sessions` printed more than 1024 KB: a list is read up to there"),
])
def test_a_list_that_failed_is_none(tmp_path, code, printed, error, said):
    """Said by its own line, with the first words the CLI had for it."""
    # Catches: a CLI that nobody is signed in to, drawn as one without a session, and each row of it as gone.
    rig = Rig(tmp_path)
    rig.lines.prints[("sessions",)] = (code, printed)
    with pytest.raises(CliError) as caught:
        asyncio.run(rig.source.read_rows())
    assert (type(caught.value), str(caught.value)) == (error, said)
    assert caught.value.result.line.argv == ("madeup", "sessions")           # as a person would type it


def test_an_entry_that_is_no_session_is_told_beside_the_others(tmp_path):
    """The sessions that can be read, and the reason for the other."""
    # Catches: one new word of the CLI that empties the whole list.
    rig = Rig(tmp_path)
    rig.lists(ONE % "busy", ONE % "asleep")
    rows, bad = (read := asyncio.run(rig.source.read_rows())).rows, read.bad
    assert [row.id for row in rows] == ["a1"]
    assert [str(one) for one in bad] == ["its `doing.now` is «asleep», and `states` does not say what that means"]


def test_one_whose_start_is_not_told_has_the_moment_it_was_first_seen(tmp_path):
    """The same at each read, for as long as it is listed."""
    # Catches: a list whose order changes every two seconds.
    async def test():
        rig = Rig(tmp_path, LEAST.replace('id = "id"', 'at = "sessions"\nid = "id"'))
        rig.lists(ONE % "idle")
        first = (await rig.rows())[0].started_at
        assert first == int(rig.clock.now() * 1000)
        await rig.clock.advance(60)
        rig.lists(ONE % "idle", (ONE % "idle").replace("a1", "b2"))
        assert [row.started_at for row in await rig.rows()] == [first, first + 60_000]
        rig.lists()                                                          # it is gone
        await rig.rows()
        rig.lists(ONE % "idle")
        assert (await rig.rows())[0].started_at == first + 60_000            # another one, for all that is known
    asyncio.run(test())


@pytest.mark.parametrize("start, words, logged", [
    (Start("/work", "dark"), ("start",), ("start",)),
    (Start("/work", "dark", "--a secret"), ("start", "--", "--a secret"), ("start", "--", PROMPT_MARK)),
    (Start("/work", "dark", "a secret", "small"), ("start", "--model", "small", "--", "a secret"),
     ("start", "--model", "small", "--", PROMPT_MARK)),
])
def test_a_start_is_the_line_of_its_file(tmp_path, start, words, logged):
    """Without a prompt or with one, which no log gets; the words for a model behind the command."""
    # Catches: `--model small start`, which most CLIs refuse; a prompt that is read as an option.
    line = Rig(tmp_path).source.start_line(start)
    assert (line.argv, line.cwd) == (("madeup", *words), "/work") and line.redacted() == ("madeup", *logged)


def test_a_prompt_is_in_no_log_wherever_its_line_has_it(tmp_path):
    """In a word of its own, or in the middle of one."""
    # Catches: a person's first prompt written into the app's log.
    for words, logged in (('["start", "{prompt}"]', ("start", PROMPT_MARK)),
                          ('["start", "--prompt={prompt}", "-q"]', ("start", PROMPT_MARK, "-q"))):
        source = Rig(tmp_path, FULL.replace('["start", "--", "{prompt}"]', words)).source
        assert source.start_line(Start("/work", "dark", "a secret")).redacted() == ("madeup", *logged)


def test_a_start_the_file_has_no_line_for_is_refused_in_words(tmp_path):
    """Without a prompt, with one, and with a model that nothing can give it."""
    # Catches: a prompt that a person wrote and that goes nowhere.
    for left_out, prompt, said in ((None, None, "is started with a first prompt"), ("prompt", "a", "no first prompt")):
        text = FULL.replace('start = ["start"]\n' if left_out is None else 'prompt = ["start", "--", "{prompt}"]\n', "")
        source = Rig(tmp_path, text).source
        assert source.source.can.start == (PANE, BACKGROUND)                 # the other of the two works
        with pytest.raises(ValueError, match=said):
            source.start_line(Start("/work", "dark", prompt))
    for start in (Start("/work", "dark", None, "small"), Start("/work", "dark", None, None, "high")):
        with pytest.raises(ValueError, match="is not asked for a model or an effort here"):
            Rig(tmp_path, FULL.replace("[models]", "[models]\n").partition("[models]")[0]).source.start_line(start)


def test_only_a_line_it_built_is_run_and_each_once(tmp_path):
    """Two starts that are alike are two sessions; one of somebody else's is refused."""
    # Catches: a command of another source run under this one's account.
    async def test():
        rig = Rig(tmp_path)
        lines = [rig.source.start_line(Start("/work", "dark", "the same")) for _ in range(2)]
        for line in lines:
            assert (await rig.source.run(line)).line == line                 # told as it was built
        assert [line.argv[0] for line in rig.lines.ran] == [str(rig.program)] * 2
        for line in (lines[0], rig.source.login_line()):
            with pytest.raises(ValueError, match="not a line of Made up, with a list built here"):
                await rig.source.run(line)
    asyncio.run(test())


def test_what_is_done_to_a_session_is_done_to_that_one_in_its_folder(tmp_path):
    """The line of each act, with the id of its list."""
    # Catches: a stop of the session that was looked at last; two lines swapped, so that a stop deletes.
    async def test():
        rig = Rig(tmp_path)
        rig.lists(ONE % "busy")
        row, = await rig.rows()
        assert rig.source.open_line(row) == CommandLine(("madeup", "attach", "a1"), "/work")
        for verb, word in ((STOP, "stop"), (DELETE, "delete"), (LOGS, "output")):
            rig.lines.prints[(word, "a1")] = (4, f"the words of {word}")
            ran = await rig.source.act(verb, row)
            assert (ran.code, ran.stdout, ran.line.cwd) == (4, f"the words of {word}", "/work")
        for refused in (rig.source.act(RESTART, row), Rig(tmp_path, LEAST).source.act(STOP, row)):
            with pytest.raises(NotOffered):
                await refused
        with pytest.raises(NotOffered):                                      # what is not listed is not known
            rig.source.resume_line(Resume("a1", "/work", "dark"))
        assert not rig.source.untrusted(ran)
    asyncio.run(test())


def test_a_program_that_is_gone_is_said_by_its_name(tmp_path):
    """Uninstalled while the app is open: in the list's words, in an act's, and in the check's."""
    # Catches: «no such file» with a path that means nothing to a person.
    async def test():
        rig = Rig(tmp_path)
        rig.lists(ONE % "busy")
        row, = await rig.rows()
        rig.program.unlink()
        ran = await rig.source.act(STOP, row)
        assert (ran.code, ran.stderr) == (127, "madeup is not on the PATH this app sees")
        with pytest.raises(CliError, match="failed with exit code 127: madeup is not on the PATH this app sees"):
            await rig.source.read_rows()
        assert "is not installed" in (await rig.source.check()).verdict.line
    asyncio.run(test())


@pytest.mark.parametrize("code, state, kinds", [(0, IN, set()), (1, OUT, {"signed-out"}), (3, UNKNOWN, set())])
def test_who_is_signed_in_is_what_its_status_line_ends_with(tmp_path, code, state, kinds):
    """In, out, or not known; only «out» is a problem."""
    # Catches: a sign-in asked for each time a CLI's own line fails.
    rig = Rig(tmp_path)
    rig.lines.prints[("login", "status")] = (code, "")
    verdict = asyncio.run(rig.source.check()).verdict
    assert asyncio.run(rig.source.account()).state == state and {one.kind for one in (verdict,) if one} == kinds


def test_a_second_account_has_its_folder_in_every_line(tmp_path):
    """The variable its file names, as its system writes a path; the first account has none."""
    # Catches: the sessions of the first account under the name of the second.
    async def test():
        for host, folder in ((LINUX, "/accounts/two"), (WINDOWS, "C:\\accounts\\two")):
            rig = Rig(tmp_path, id="madeup-lists@two", home=folder.replace("\\", "/"), host=host)
            rig.lists()
            await rig.rows(), await rig.source.check()
            assert rig.source.source.id == "madeup-lists@two" and len(rig.lines.variables) == 2
            for variables in (*rig.lines.variables, rig.source.environment()):
                assert variables["MADEUP_HOME"] == folder and "MADEUP_SESSION" not in variables
        assert "MADEUP_HOME" not in Rig(tmp_path).source.environment()
    asyncio.run(test())


def test_the_pane_s_own_lines(tmp_path):
    """Its sign-in in the home, its view of all sessions in the folder; refused where its file has none."""
    # Catches: a menu entry that opens nothing.
    rig, start = Rig(tmp_path), Start("/work", "dark", None, "small")
    assert rig.source.login_line() == CommandLine(("madeup", "login"), str(rig.env.app_dirs().home))
    assert rig.source.agent_view_line(start) == CommandLine(("madeup", "overview"), "/work")
    least = Rig(tmp_path, LEAST).source
    for ask in (least.login_line, lambda: least.agent_view_line(start)):
        with pytest.raises(NotOffered):
            ask()


def test_the_models_its_line_lists_can_be_chosen_from_then_on(tmp_path):
    """Asked of the CLI when somebody wants to know them; whoever reads the rows is told once they are there."""
    # Catches: a start that refuses each model of the account, since nobody had put them in what it offers.
    async def test():
        rig = Rig(tmp_path)
        rig.lines.prints[("models",)] = (0, "small  Small, and quick\nlarge  Large\n")
        assert rig.source.models() == ModelList(waiting=True) and rig.source.source.can.models == () and not rig.changes
        await until_true(lambda: asyncio.sleep(0, rig.changes == 1))
        assert [one.name for one in rig.source.models().known] == ["Small, and quick", "Large"]
        assert rig.source.source.can.models == ("small", "large") and rig.source.source.can.acts == {STOP, DELETE, LOGS}
        assert Rig(tmp_path, LEAST).source.models() == ModelList(takes="nothing")           # none is asked for
    asyncio.run(test())


# ---- the program itself -------------------------------------------------------------------------------------------
def over(made: MadeUp, **more: str) -> ListedSource:
    """The source over the program, which runs."""
    env = MadeEnv(made, **more)
    return ListedSource(parse(FULL, "madeup-lists"), Parts(env, Clock(), FakeLog(), None, CliLines(), None, None,
                                                           (("MADEUP_SESSION",),)))


def lives(test) -> None:
    """Run `test(made, source)`, and end what it has started."""
    async def run():
        made = MadeUp()
        try:
            await test(made, over(made, MADEUP_WAIT_S="0.1"))                # nobody answers its terminal here
        finally:
            await made.end()
    asyncio.run(run())


async def when(source: ListedSource, id: str, holds) -> object:
    """The row of a session once `holds(row)`; a test that waits for ever fails here."""
    async def found() -> bool:
        """Read again."""
        return any(row.id == id and holds(row) for row in (await source.read_rows()).rows)
    await until_true(found)
    return next(row for row in (await source.read_rows()).rows if row.id == id)


def test_a_session_from_its_start_to_its_end():
    """Started without a terminal, found in the list, looked at, stopped, taken up again, deleted."""
    # Catches: a session that ends with the terminal it was looked at in; one that is gone once it was stopped.
    async def test(made, source):
        assert (await source.read_rows()).rows == ()                         # before its server ever ran
        ran = await source.run(source.start_line(Start(str(made.work), "dark", "permission", "small")))
        id = ran.stdout.split()[-1]
        row = await when(source, id, lambda row: row.state == "blocked")
        assert ran.code == 0 and (row.cwd, row.name) == (str(made.work), "permission")
        assert row.waiting_for == "permission prompt" and row.pid and row.started_at <= row.waiting_since * 1000
        line, pty = source.open_line(row), Pty()
        await pty.open((str(made.program), *line.argv[1:]), line.cwd, source.environment(), 100, 30)
        await until_true(lambda: asyncio.sleep(0.01, made.wrote("whole")))   # it has drawn
        pty.feed_pty(b"y")                                                   # a person allows it
        await when(source, id, lambda row: row.state == "done")
        await pty.close()
        assert (await when(source, id, lambda row: True)).pid == row.pid     # its window is gone, and it is there
        assert (await source.act(LOGS, row)).stdout.split() == ["permission", "allowed"]
        assert (await source.act(STOP, row)).code == 0
        stopped = await when(source, id, lambda row: row.state == "stopped")
        assert stopped.pid is None and stopped.status is None                # nothing runs
        await (again := Pty()).open((str(made.program), "attach", id), line.cwd, source.environment(), 100, 30)
        assert (await when(source, id, lambda row: row.state == "idle")).pid
        assert (await source.act(DELETE, row)).code == 0 and (await source.read_rows()).rows == ()
        await again.close()
    lives(test)


def test_what_somebody_else_started_is_there_too():
    """By a script, in another folder; and one that says nothing of what it does is told and hides no other."""
    # Catches: a list of the app's own sessions alone.
    async def test(made, source):
        ids = [subprocess.run([made.program, "start", "--", text], cwd=made.folder, env=made.variables(), check=True,
                              capture_output=True, text=True).stdout.split()[-1] for text in ("question", "clear")]
        await when(source, ids[0], lambda row: row.waiting_for == "input needed")
        read = await source.read_rows()
        assert [(row.id, row.cwd) for row in read.rows] == [(ids[0], str(made.folder))]
        assert [str(one) for one in read.bad] == ["its `doing.now` is «clear», and `states` does not say what "
                                                       "that means"]
        with pytest.raises(CliError, match="exit code 5: nobody is signed in; run `madeup login`"):  # its own words
            await over(made, MADEUP_FAILS="5").read_rows()
    lives(test)


def test_the_answer_on_the_page_is_the_program_s_own():
    """The same names in the same places, each with a value of the same kind."""
    # Catches: a page that shows another answer than the one its file was written for.
    def shape(one: object) -> object:
        """Its keys, and what kind of thing stands under each."""
        return {key: shape(value) for key, value in one.items()} if isinstance(one, dict) else type(one)

    async def test(made, source):
        ran = await source.run(source.start_line(Start(str(made.work), "dark", "permission")))
        await when(source, ran.stdout.split()[-1], lambda row: row.waiting_for)
        printed = subprocess.run([made.program, "sessions"], env=made.variables(), check=True, capture_output=True,
                                 text=True).stdout
        told = json.loads(re.search(r"```json\n(.*?)\n```", PAGE.read_text(encoding="utf-8"), re.DOTALL)[1])
        assert shape(json.loads(printed)["sessions"][0]) == shape(told["sessions"][0])
        assert list(told) == list(json.loads(printed))
    lives(test)
