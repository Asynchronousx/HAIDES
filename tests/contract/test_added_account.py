"""An account of Claude Code that a person added, as a source of sessions (`adapters/claude/added_account`), over the
real adapters and a made-up `claude` that keeps one account per folder. The real `claude` is never run.

Would catch: a run of one account in another's folder, a session listed, started or signed in on an account that is not
the one of the row, a credential of the environment that decides for every account, a version asked once per account, an
address of one account shown under another's name, or a default account that is asked or given anything more than today.
"""
import asyncio                                                               # the port's coroutines

import pytest                                                                # one case a line, one a script

from ade.adapters.claude.account_folder import NOT_SAID                      # the first refusal
from ade.adapters.claude.added_account import AddedAccount                   # under test
from ade.adapters.claude.cli import ClaudeCli                                # the default account's runs
from ade.adapters.claude.program import Program                              # the version, asked once
from ade.adapters.claude.transcript_reader import TranscriptReader           # its transcripts
from ade.adapters.env import Env                                             # the environment of a start
from ade.adapters.sources import ClaudeAccounts, sources                     # where both are built
from ade.adapters.windows.env import WinEnv                                  # the third system's variables
from ade.model.claude.entry import row_from_entry                            # a session
from ade.model.claude.supported import login_line                            # what a person types
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that is not read
from ade.model.path_form import WINDOWS                                      # the third system
from ade.model.source import DEFAULT, STOP, Resume, Start                    # what is asked
from ade.model.source_list import AddedSource                                # the account's name and folder
from tests.contract.made_up_claude import CREDENTIALS, FOLDER, MadeUpClaude, session  # the program; an entry
from tests.fakes.claude_cli import FakeClaudeCli                             # a scripted one

STATUS, LIST = ("auth", "status", "--json"), ("agents", "--json", "--all")   # the two lines a list may run
PAST = "00000000-0000-4000-8000-00000000000c"                                # a past conversation


class World:
    """The made-up program, the default account and one more, `work`, each with a session of its own."""

    def __init__(self, root, **more):
        """`more`: variables the app was started with."""
        self.claude = MadeUpClaude(root)                                     # the one program there is
        self.home = self.claude.account(self.claude.home / ".claude", signed_in=True, who="home@example.invalid",
                                        entries=[session("0000000a", str(root))])  # the default account's
        self.work = self.claude.account(root / "claude-work", signed_in=True, who="work@example.invalid",
                                        entries=[session("0000000b", str(root))])  # the other's
        self.env = Env(self.claude.environment(**more))                      # as the app was started
        self.default = sources(ClaudeCli(self.env), self.env, TranscriptReader(self.env), None)[DEFAULT]  # as today
        self.accounts = ClaudeAccounts(self.env)                             # who makes one more
        self.added = self.account("work", self.work)                         # this one
        self.root = str(root)                                                # where the sessions work

    def account(self, name: str, folder) -> AddedAccount:
        """One more, by its name and its folder."""
        return self.accounts.source(AddedSource(f"claude@{name}", "claude", name, str(folder)), self.default)


@pytest.fixture
def world(tmp_path):
    """Both accounts, signed in."""
    return World(tmp_path)                                                   # nothing has run yet


def refusal(call, *args) -> str:
    """What `call` says when it refuses (its coroutine run, if it is one)."""
    with pytest.raises((ValueError, CliError)) as raised:                    # in words
        result = call(*args)
        if asyncio.iscoroutine(result): asyncio.run(result)                  # a run, a list
    return str(raised.value)                                                 # as a person reads it


def test_each_account_lists_and_runs_in_its_own_folder(world):
    """The same program, two folders: a list, an act, a start and the pane's variables, each with its own account's."""
    listed = [asyncio.run(source.read_rows()).rows for source in (world.default, world.added)]  # one list each
    assert [[row.id for row in rows] for rows in listed] == [["0000000a"], ["0000000b"]]  # its own sessions
    assert world.claude.whose(*LIST) == [None, str(world.work)]              # none set for the default
    row = row_from_entry(session("0000000b", world.root))                    # the added account's
    asyncio.run(world.added.act(STOP, row))                                  # stopped there
    asyncio.run(world.added.run(world.added.start_line(Start(world.root, "dark"))))  # one more
    asyncio.run(world.added.run(world.added.resume_line(Resume(PAST, world.root, "dark"))))  # and one from the past
    assert [world.claude.whose(first) for first in ("stop", "--bg", "--resume")] == [[str(world.work)]] * 3  # all there
    assert len(world.claude.state(world.home)["entries"]) == 1               # the default account is as it was
    assert world.added.environment() == {**world.default.environment(), FOLDER: str(world.work)}  # the pane's too
    assert world.added.conversations.folder() == str(world.work) != world.default.conversations.folder()  # its history
    assert world.added.source.home == str(world.work) and world.added.source.label == "Claude Code (work)"  # by name
    assert (world.added.source.account, world.added.source.cli_label) == ("work", world.default.source.label)  # apart
    assert world.added.source.sign == world.default.source.sign              # one CLI, one sign
    assert world.added.source.can == world.default.source.can or not world.default.source.can.fork_parent  # as able


def test_a_credential_of_the_environment_decides_for_no_added_account(tmp_path):
    """Each that outranks a folder's login, set where the app was started: the default account's programs get it as they
    always did, an added one's never; who asks is told its name."""
    for n, name in enumerate(CREDENTIALS):                                   # one start each
        one = World(tmp_path / str(n), **{name: "made-up"})                  # a credential is set
        asyncio.run(one.default.read_rows()), asyncio.run(one.added.read_rows())  # a list each
        views = [asyncio.run(source.account()) for source in (one.default, one.added)]  # and who is signed in
        assert [view.who for view in views] == ["the credential's account", "work@example.invalid"]  # its own login
        given = {(run["env"][FOLDER], run["env"][name]) for run in one.claude.runs()}  # over every run
        assert given == {(None, "made-up"), (str(one.work), None)} and one.accounts.left_out() == (name,)  # told


def test_nothing_of_an_account_is_used_before_its_folder_is_known(world):
    """No line is built and no act is run before Claude Code named the folder; the first list asks it, the next ones do
    not."""
    row, start = row_from_entry(session("0000000b", world.root)), Start(world.root, "dark")  # what would be asked
    again = Resume(PAST, world.root, "dark")                                 # a past conversation
    asked = [(world.added.start_line, start), (world.added.resume_line, again), (world.added.open_line, row),
             (world.added.login_line,), (world.added.agent_view_line, start), (world.added.act, STOP, row)]  # each way
    for call in asked:                                                       # one refusal each, by the account's name
        assert refusal(*call) == f"Claude Code (work): {NOT_SAID}"
    assert world.claude.runs() == []                                         # and nothing ran
    for _ in range(2):                                                       # two polls
        asyncio.run(world.added.read_rows())
    assert [run["argv"] for run in world.claude.runs()] == [["--version"], list(STATUS), list(LIST), list(LIST)]
    assert world.added.login_line().argv == world.default.login_line().argv == ("claude", "auth", "login")  # now it is
    asyncio.run(world.default.read_rows())                                   # the default account's first list
    assert world.claude.whose(*STATUS) == [str(world.work)]                  # never asked which folder it reads


def test_an_account_that_reads_another_folder_is_said_and_not_used(world):
    """A folder that Claude Code does not read as given: no list, no line, no address; both paths in the words. When it
    is mended the account is used, with nothing done to it."""
    world.claude.account(world.work, reads=str(world.home), signed_in=False)  # as a settings file there can do
    words = f"it reads {world.home}, not {world.work}, the folder of this account: nothing of it is used"
    assert refusal(world.added.read_rows) == words and world.claude.runs(*LIST) == []  # no list was read
    assert refusal(world.added.login_line) == refusal(world.added.account) == f"Claude Code (work): {words}"
    assert asyncio.run(world.added.check()).verdict is None                  # who is signed in there is not its own
    world.claude.account(world.work, reads=str(world.work), signed_in=True)  # mended
    assert [row.id for row in asyncio.run(world.added.read_rows()).rows] == ["0000000b"]  # at the next poll
    world.claude.account(world.work, reads=str(world.home))                  # and broken again while the app runs
    assert refusal(world.added.account).endswith(words)                      # another's is never shown
    assert refusal(world.added.read_rows) == words and len(world.claude.runs(*LIST)) == 1  # used no more


def test_a_folder_reached_by_a_link_is_the_same_folder(world, tmp_path):
    """The person's spelling and the one Claude Code writes may differ: the place decides."""
    (tmp_path / "by-link").symlink_to(world.work)                            # another spelling of it
    linked = world.account("linked", tmp_path / "by-link")                   # added by the link
    world.claude.account(world.work, reads=str(world.work))                  # and named without it
    assert [row.id for row in asyncio.run(linked.read_rows()).rows] == ["0000000b"]  # one folder
    world.claude.account(world.work, reads=str(tmp_path / "not-there"))      # a place that is not there
    assert "nothing of it is used" in refusal(linked.account)                # not known to be the same


def test_an_answer_that_names_no_folder_proves_nothing(world, monkeypatch):
    """Before anything is known the account is not used; once it is known, a run that failed takes nothing back."""
    said = world.added._cli.standing                                         # the real one
    monkeypatch.setattr(world.added._cli, "standing", answers(None, None))   # no answer in time
    assert refusal(world.added.read_rows).startswith("Claude Code has not said")  # not used
    monkeypatch.setattr(world.added._cli, "standing", said)                  # it answers
    asyncio.run(world.added.read_rows())                                     # known
    monkeypatch.setattr(world.added._cli, "standing", answers(None, None))   # and is silent once more
    assert asyncio.run(world.added.check()).verdict is None and world.added.login_line()  # as at the last look
    assert len(asyncio.run(world.added.read_rows()).rows) == 1               # the list goes on


def answers(*said):
    """A made-up `standing` that answers `said`."""
    async def standing(cwd: str):                                            # as the real one is asked
        return said
    return standing                                                          # for a test


def test_the_version_is_asked_once_for_every_account(world, tmp_path):
    """One program: the default account's check asks each time, as it always did, and any number of other accounts read
    its answer; with nobody before them, the first of them asks."""
    other = world.account("other", world.claude.account(tmp_path / "claude-other", signed_in=True))  # a third account

    async def together():
        """The three checks of a start, side by side."""
        return await asyncio.gather(*(source.check() for source in (world.default, world.added, other)))
    checks = asyncio.run(together())                                         # one of them under way
    assert [check.verdict for check in checks] == [None] * 3 and world.claude.whose("--version") == [None]  # one run
    assert world.claude.whose(*STATUS).count(None) == 1 and len(world.claude.runs(*STATUS)) == 3  # a login each
    asyncio.run(other.check()), asyncio.run(world.default.check())           # another round
    assert world.claude.whose("--version") == [None, None]                   # the default account's own, as today
    alone = World(tmp_path / "alone")                                        # a new start
    asyncio.run(alone.added.check()), asyncio.run(alone.added.check())       # before the default account's
    assert alone.claude.whose("--version") == [str(alone.work)]              # asked by the first who needs it


def test_a_list_and_a_check_at_one_time_ask_who_is_signed_in_once(world):
    """A start asks for both: the list finds the answer of the check under way; a check that comes later asks anew."""
    async def together():
        """Both of a start, then the check of half a minute later."""
        check, listed = await asyncio.gather(world.added.check(), world.added.read_rows())
        once = len(world.claude.runs(*STATUS))
        return listed, check, once, await world.added.check(), len(world.claude.runs(*STATUS))
    listed, check, once, later, twice = asyncio.run(together())
    assert len(listed.rows) == 1 and check.verdict is later.verdict is None and (once, twice) == (1, 2)


def test_a_program_too_old_is_asked_nothing_about_an_account(world):
    """`auth status` of an old version can sign a person out: the default account's check stops before it, and so does
    everything of an added one. Nothing is said of the account: the program's trouble is said once, for all."""
    world.claude.account(world.home, version="2.1.300 (Claude Code)"), world.claude.account(
        world.work, version="2.1.300 (Claude Code)")                         # one program, whoever asks
    assert asyncio.run(world.default.check()).verdict.kind == "claude-too-old"  # said there
    assert asyncio.run(world.added.check()).verdict is None                  # and not here again
    assert refusal(world.added.read_rows) == NOT_SAID and world.claude.runs(*STATUS) == []  # never asked
    world.claude.account(world.home, version="2.1.332 (Claude Code)")        # updated by the person
    asyncio.run(world.default.check())                                       # seen by the check that repeats
    assert len(asyncio.run(world.added.read_rows()).rows) == 1               # and the account is used


def test_a_program_that_is_not_there_is_said_once(world):
    """Absent for one account, absent for all: a verdict from the default account's check, none from the others', and an
    added account's list that fails in the system's own words."""
    (world.claude.bin / "claude").rename(world.claude.bin / "moved")         # no `claude` on the PATH
    assert asyncio.run(world.default.check()).verdict.kind == "claude-absent"  # said
    assert asyncio.run(world.added.check()).verdict is None                  # nothing of the account
    assert "could not start" in refusal(world.added.read_rows)               # why there is no list
    assert asyncio.run(world.added.account()).state == asyncio.run(world.default.account()).state == "unknown"


def test_a_version_that_failed_is_an_answer_too():
    """Kept as a line is, and raised in its own words to every account: the program is not run once more for each."""
    cli, program = FakeClaudeCli(), Program()                                # scripted; nobody has asked
    failure = CliError("made-up words", CliResult(CommandLine(("claude", "--version"), "/h"), 1, "", "made-up"))
    cli.outcomes["version"] = failure                                        # it ends with a failure
    for ask in (program.asked, program.known, program.known):                # the default's check, then two others
        with pytest.raises(CliError, match="^made-up words$") as raised:     # the same words
            asyncio.run(ask(cli, "/h"))
        assert raised.value.result == failure.result                         # and the same outcome
    assert cli.checks == [("version", "/h")]                                 # one run


@pytest.mark.parametrize("signed_in, line", [
    (True, None), (False, "Claude Code (work) is not signed in. To sign in, run this in a terminal: "
                          "CLAUDE_CONFIG_DIR={folder} claude auth login")], ids=["in", "out"])
def test_an_account_nobody_is_signed_in_to_is_said_by_its_name(world, signed_in, line):
    """The words name the account, and the line they give signs in to it: the bare one would sign in to the default."""
    world.claude.account(world.work, signed_in=signed_in)                    # as the program finds it
    check = asyncio.run(world.added.check())                                 # one check
    assert (check.verdict and check.verdict.line) == (line and line.format(folder=world.work))  # or nothing
    said = check.verdict                                                     # its card's last line is the bar's
    assert said is None or (said.sign_in and said.line.endswith(said.lines[-1]))  # and its own login mends it
    assert asyncio.run(world.default.check()).verdict is None                # the default account is as it was
    view = asyncio.run(world.added.account())                                # who it is
    assert (view.state, view.who) == (("in", "work@example.invalid") if signed_in else ("out", None))  # this account's


def test_one_more_goes_beside_the_usual_folder_wherever_the_app_s_own_account_is(world):
    """The folder the app was started with, set by hand, is its own account's; one more is called after `~/.claude`."""
    # Catches: a person whose `CLAUDE_CONFIG_DIR` is set gets a folder nobody looks for, beside that one.
    there = ClaudeAccounts(Env({"HOME": "/home/u", FOLDER: "/data/claude"}))  # as the app was started
    assert (there.folder(), there.place()) == ("/data/claude", "/home/u/.claude")


def test_an_added_account_s_words_and_folders_are_those_of_the_system(world):
    """On the third system: the folder given to its programs with that system's slashes, the login's line for its own
    shell, the default account's folder in the app's one form."""
    there = ClaudeAccounts(WinEnv({"USERPROFILE": "C:\\Users\\u", "PATH": "C:\\bin"}), WINDOWS)  # a start there
    added = there.source(AddedSource("claude@o", "claude", "o", "C:/Users/o'n/work"), world.default)  # as it is kept
    assert added.environment()[FOLDER] == "C:\\Users\\o'n\\work" and there.folder() == "C:/Users/u/.claude"
    assert there.place() == "C:/Users/u/.claude"                             # what one more is called after
    assert login_line("C:/Users/o'n/work", WINDOWS) == \
        "$env:CLAUDE_CONFIG_DIR='C:\\Users\\o''n\\work'; claude auth login"  # PowerShell's quoting
    assert login_line("/home/u/my work") == "CLAUDE_CONFIG_DIR='/home/u/my work' claude auth login"  # a POSIX shell's
