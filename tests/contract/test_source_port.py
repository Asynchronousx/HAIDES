"""The port of a coding CLI (`adapters/source_port`), and Claude Code's sessions behind it: its methods are the port's,
and its lines are those frozen in `test_claude_lines_frozen`, word by word, folder and bound included.

The real `claude` is never run: a stand-in of that name records what it received. Would catch: a flag, an order, a
folder or a bound changed on the way through the port, an act run though not declared, a check that says more or less
than the first-run words do, a pane or a run given another account's variables, or a source that must tell its changes.
"""
import asyncio                                                               # the port's coroutines
import dataclasses                                                           # a row of another folder
import inspect                                                               # the methods' shapes

import pytest                                                                # one case a line

from ade import launcher                                                     # where the sources are built for the app
from ade.adapters import source_port                                         # under test
from ade.adapters.claude.cli import ClaudeCli                                # the lines' own builder
from ade.adapters.claude.conversations import ClaudeConversations            # Claude Code's history
from ade.adapters.claude.source import CAN, ClaudeSource                     # Claude Code's sessions
from ade.adapters.env import Env                                             # an account's variables
from ade.adapters.sources import ClaudeAccounts, sources                     # the one place they are built
from ade.model import source as model                                        # the acts, the two ways, the refusal
from ade.model.claude.entry import row_from_entry                            # a session
from ade.model.command_line import CliError, CliResult, CommandLine          # a check that fails
from ade.model.path_form import WINDOWS                                      # the system with another install line
from ade.model.same_conversation import Stood                                # what one stands in
from ade.model.source import Capabilities, Resume, Start                     # what is asked
from ade.model.source_list import AddedSource                                # one more account
from tests.contract.standins import calls, standin                           # what `claude` received
from tests.contract.test_claude_lines_frozen import (BUILT, ID, IN, NIGHT, RUN, SID,  # noqa: F401  the frozen lines
                                                     world)
from tests.fakes.app import fake_adapters                                    # a backend that touches nothing
from tests.fakes.claude_cli import FakeClaudeCli                             # scripted answers
from tests.fakes.env import FakeEnv                                          # a made-up home
from tests.fakes.source import FakeConversations, FakeSource                 # a source of no CLI
from tests.fakes.transcript_reader import FakeTranscriptReader               # no transcript

ROW = row_from_entry({"kind": "background", "cwd": IN, "startedAt": 1, "id": ID, "sessionId": SID, "state": "done"})
PORTS = [(source_port.SessionSource, ClaudeSource), (source_port.AgentViewSource, ClaudeSource),
         (source_port.ConversationSource, ClaudeConversations),              # each port, and Claude Code's side of it
         (source_port.AccountMaker, ClaudeAccounts)]
VERBS = {"stop": model.STOP, "respawn": model.RESTART, "remove": model.DELETE, "logs": model.LOGS}  # method → verb
FROZEN = {method: (argv, bound) for method, _before, _after, argv, bound in RUN}  # what each run gives `claude`
AT_HOME = {"read_rows": ("list_raw",), "check": ("version", "login"), "account": ("auth_status",)}  # what runs there
FOLDER = "CLAUDE_CONFIG_DIR"                                                 # the variable of an account's folder
LINKS = "FORCE_HYPERLINK"                                                    # the one that shows a link by its text


def through(cli, env, conversations=None) -> ClaudeSource:
    """Claude Code behind the port, over the adapters given, as the launcher builds it."""
    return sources(cli, env, conversations or FakeTranscriptReader(), None)[model.DEFAULT]  # the default source


def asked(source: ClaudeSource, method: str, args: tuple) -> CommandLine:
    """The port's line for a frozen case of the adapter's own builder."""
    if method in ("launch_argv", "agents_argv"):                             # a start, or the view
        folder, settings, chosen, effort, prompt = (*args, None, None, None)[:5]  # what the case names
        start = Start(folder, "dark" if settings is NIGHT else "light", prompt, chosen, effort)  # in the port's words
        return source.start_line(start) if method == "launch_argv" else source.agent_view_line(start)
    if method == "resume_argv":                                              # a resume
        conversation, folder, settings, label = (*args, None)[:4]            # what the case names
        return source.resume_line(Resume(conversation, folder, "dark" if settings is NIGHT else "light", label))
    if method == "carry_argv":                                               # a move from another account
        file, folder, settings, label, *stands = (*args, None, None, None)[:6]  # as the case names them
        source.conversations.stands = lambda file: asyncio.sleep(0, tuple(stands))  # as the file says it
        going = Resume("", folder, "dark" if settings is NIGHT else "light", label)
        return asyncio.run(source.carry_line(going, file))
    if method in ("go_on_argv", "restart_argv"):                             # the same conversation, as itself
        named, folder, settings, label, *stands = (*args, *(None,) * 7)[:7]  # as the case names them
        if settings is None:                                                 # the row that rests here
            talk = named if method == "go_on_argv" else "b" * 8              # the one its id names, or a later one
            return source.same.wake_line(dataclasses.replace(ROW, id=named[:8], cwd=folder, session_id=talk))
        going = Resume(named, folder, "dark" if settings is NIGHT else "light", label)
        return source.same.first_line(going, Stood(*stands))
    if method == "attach_argv":                                              # the pane's
        return source.open_line(ROW)
    return source.logout_line() if method == "logout_argv" else source.login_line()  # out of the account, or in


@pytest.mark.parametrize("port, real", PORTS, ids=[p.__name__ for p, _ in PORTS])
def test_claude_code_has_every_method_of_the_port(port, real):
    """The same names, the same arguments and answers, a coroutine where the port has one."""
    named = [n for n, _ in inspect.getmembers(port, inspect.isfunction) if not n.startswith("_")]  # the port's own
    assert named                                                             # there is something to check
    for name in named:                                                       # each method
        mine, wanted = getattr(real, name), getattr(port, name)              # missing: this fails
        assert str(inspect.signature(mine)) == str(inspect.signature(wanted)), name  # what is asked, and answered
        assert inspect.iscoroutinefunction(mine) == inspect.iscoroutinefunction(wanted), name  # awaited alike


def test_a_source_carries_what_the_port_names(tmp_path):
    """Who it is, its history and the listener of its changes, on Claude Code and on the fake alike."""
    for source in (through(FakeClaudeCli(), FakeEnv(tmp_path)), FakeSource()):  # both
        missing = [n for n in inspect.get_annotations(source_port.SessionSource) if not hasattr(source, n)]
        assert missing == []                                                 # each one there


@pytest.mark.parametrize("method, args, argv", BUILT, ids=[f"{m}-{n}" for n, (m, _a, _v) in enumerate(BUILT)])
def test_a_line_through_the_port_is_the_frozen_one(tmp_path, method, args, argv):
    """Every line the app builds, asked of the port."""
    env = FakeEnv(tmp_path)                                                  # a made-up home
    line = asked(through(ClaudeCli(env), env), method, args)                 # the real builders behind it
    folder = str(env.home()) if method in ("login_argv", "logout_argv") else IN  # both at the home
    assert (line.argv, line.cwd) == (argv, folder)                           # word by word, in its folder


@pytest.mark.parametrize("method, before, after, argv, bound", [r for r in RUN if r[0] in {**VERBS, "resume": ""}],
                         ids=lambda value: value if isinstance(value, str) else "")
def test_an_act_through_the_port_runs_the_frozen_line(world, tmp_path, method, before, after, argv, bound):
    """What `claude` receives for each act and for a resume, where, and how long it may take."""
    cli, folder, record, bounds = world                                      # the stand-in's world
    source, row = through(cli, FakeEnv(tmp_path)), dataclasses.replace(ROW, cwd=folder)  # a session of that folder
    if method == "resume":                                                   # a line built, then run
        asyncio.run(source.run(source.resume_line(Resume(SID, folder, "dark", *after[1:]))))  # its label, if any
    else:                                                                    # an act on a session
        asyncio.run(source.act(VERBS[method], row))                          # as a use case will ask
    assert [(c["argv"], c["cwd"]) for c in calls(record)] == [(argv, folder)] and bounds == [bound]  # one run


@pytest.mark.parametrize("ask, methods", AT_HOME.items(), ids=list(AT_HOME))
def test_what_runs_at_home_runs_the_frozen_lines_there(world, tmp_path, ask, methods):
    """The list, the check and the account: the same runs, in order, in the person's home, with the same bounds."""
    cli, _folder, record, bounds = world                                     # the stand-in's world
    home = Env({"PATH": str(tmp_path / "bin"), "HOME": str(tmp_path)})       # its environment
    asyncio.run(getattr(through(cli, home), ask)())                          # asked once
    assert [c["argv"] for c in calls(record)] == [FROZEN[m][0] for m in methods]  # what `claude` received
    assert {c["cwd"] for c in calls(record)} == {str(tmp_path.resolve())}    # where
    assert bounds == [FROZEN[m][1] for m in methods]                         # for how long


def test_a_start_runs_and_what_is_not_offered_does_not(world, tmp_path):
    """`run` takes a start's line whole and refuses the pane's; an act not declared is refused before anything runs."""
    cli, folder, record, _bounds = world                                     # the stand-in's world
    source = through(cli, FakeEnv(tmp_path))                                 # over the real adapter
    asyncio.run(source.run(source.start_line(Start(folder, "dark", "do it"))))  # a caller's start
    with pytest.raises(ValueError, match="^not a launch line"):              # the adapter's refusal
        asyncio.run(source.run(source.open_line(ROW)))                       # the pane's line
    with pytest.raises(model.NotOffered, match="fork"):                      # not declared
        asyncio.run(source.act(model.FORK, ROW))                             # no line for it
    assert [c["argv"][-1] for c in calls(record)] == ["do it"]               # the start alone ran
    assert set(VERBS.values()) == CAN.acts                                   # each act declared is one run above


def test_two_accounts_run_with_their_own_variables(tmp_path):
    """Two sources over two environments that differ by the account's folder alone: a run and the pane get their own
    source's, never the other's; the person's own account gets what the pane is given today."""
    record, own = tmp_path / "record.jsonl", {"PATH": str(tmp_path / "bin"), "HOME": str(tmp_path)}  # no folder set
    standin(tmp_path / "bin", "claude", record=record, env_names=(FOLDER,))  # says which folder it was given
    accounts = [through(ClaudeCli(env), env) for env in (Env(own), Env({**own, FOLDER: "/made-up/work"}))]
    for source in accounts:                                                  # one start each
        asyncio.run(source.run(source.start_line(Start(str(tmp_path), "dark"))))  # without a pane
    assert [c["env"][FOLDER] for c in calls(record)] == [None, "/made-up/work"]  # each its own
    assert [s.environment().get(FOLDER) for s in accounts] == [None, "/made-up/work"]  # the pane's as well
    assert accounts[0].environment() == Env(own).pty_environment()           # nothing added, nothing lost


def two_accounts(env: Env) -> tuple[ClaudeSource, ClaudeSource]:
    """The default account over `env`, and one that a person added."""
    default = through(ClaudeCli(env), env)
    return default, ClaudeAccounts(env).source(AddedSource("claude@work", "claude", "work", "/made-up/work"), default)


@pytest.mark.parametrize("own, given", [({}, "1"), ({LINKS: "0"}, "0"), ({LINKS: ""}, ""), ({LINKS: "3"}, "3")],
                         ids=["not set", "off", "empty", "another"])
def test_a_running_session_is_opened_with_links_by_their_text_unless_the_person_set_it(tmp_path, own, given):
    # Catches: an added account that is forgotten, or a person's own choice written over, an empty one too.
    env, runs = Env({"PATH": "/bin", "HOME": str(tmp_path), **own}), dataclasses.replace(ROW, pid=4242)
    for source in two_accounts(env):
        assert source.open_environment(runs) == {**source.environment(), LINKS: given}  # one added, nothing lost


def test_what_may_start_claude_codes_service_is_not_told_of_links(tmp_path):
    # Catches: the variable given to a line that starts the background service, which then hands it to every command
    # of its sessions. The attach to a session with no process wakes it, so it is such a line too.
    for source in two_accounts(Env({"PATH": "/bin", "HOME": str(tmp_path)})):
        assert LINKS not in source.environment()                             # a start's, a resume's, a login's
        assert source.open_environment(ROW) == source.environment()          # `ROW` does not run


def test_a_run_without_a_terminal_is_not_told_of_links(tmp_path):
    # Catches: a variable that reaches a session started for a caller, and every command that runs in it.
    record, own = tmp_path / "record.jsonl", {"PATH": str(tmp_path / "bin"), "HOME": str(tmp_path)}
    standin(tmp_path / "bin", "claude", record=record, env_names=(LINKS,))   # says what it was given
    source = through(ClaudeCli(Env(own)), Env(own))
    asyncio.run(source.run(source.start_line(Start(str(tmp_path), "dark"))))  # a caller's start
    assert [c["env"] for c in calls(record)] == [{LINKS: None}]


def test_the_rows_keep_their_keys_and_a_changed_entry_is_told(tmp_path):
    """The list through the port: the rows as the parser gives them, the misshapen entry beside them, one run."""
    cli, env = FakeClaudeCli(), FakeEnv(tmp_path)                            # the fixture's entries
    known, cli.installed = [row_from_entry(e) for e in cli.entries], "/made-up/claude"  # read directly
    cli.entries = [*cli.entries, {"kind": "a new kind"}]                     # one more, of no known shape
    read = asyncio.run(through(cli, env).read_rows())                        # one read
    assert known and list(read.rows) == known and read.installed == "/made-up/claude"  # keys and order as today
    assert [error.raw for error in read.bad] == [{"kind": "a new kind"}]     # nothing dropped in silence
    assert cli.calls == [("list_raw", str(env.home()))]                      # one run


def test_a_list_that_fails_is_never_an_empty_one(tmp_path):
    """The adapter's error goes through, with what was printed."""
    cli = FakeClaudeCli()                                                    # scripted
    cli.list_error = failed(1)                                               # the list fails
    with pytest.raises(CliError) as raised:                                  # said
        asyncio.run(through(cli, FakeEnv(tmp_path)).read_rows())
    assert raised.value is cli.list_error                                    # the same error, whole


def failed(code) -> CliError:
    """A `claude` that ended with `code` where an answer was needed."""
    return CliError("made-up words", CliResult(CommandLine(("a-cli",), "/"), code, "", ""))  # as the adapter raises it


@pytest.mark.parametrize("version, login, kind, shown, note, asks", [
    ("2.1.332 (Claude Code)", True, None, "2.1.332", None, ["version", "login"]),  # fine
    ("2.1.332 (Claude Code)", None, None, "2.1.332", None, ["version", "login"]),  # not known: nothing said
    ("2.1.332 (Claude Code)", False, "claude-not-logged-in", "2.1.332", None, ["version", "login"]),
    ("2.0.1 (Claude Code)", False, "claude-too-old", "2.0.1", None, ["version"]),  # the sign-in is not asked
    ("99.0.0 (Claude Code)", True, None, "99.0.0", model.UNTESTED, ["version", "login"]),  # for the log alone
    ("no number", True, None, None, model.UNREADABLE, ["version", "login"]),  # nothing is guessed
    (failed(127), True, "claude-absent", None, None, ["version"]),           # not there
    (failed(126), True, "claude-absent", None, None, ["version"]),           # there, and cannot be run
    (failed(None), True, "a-cli-silent", None, None, ["version"]),           # there, and it does not answer
])
def test_the_check_says_what_the_first_run_words_say(tmp_path, version, login, kind, shown, note, asks):
    """The version first, the sign-in only when it can matter, and no verdict on what is not known."""
    cli = FakeClaudeCli()                                                    # scripted
    cli.outcomes.update(version=version, login=login)                        # what each check answers
    check = asyncio.run(through(cli, FakeEnv(tmp_path)).check())             # one check
    assert (check.verdict and check.verdict.kind, check.version, check.note) == (kind, shown, note)  # judged
    assert [name for name, _cwd in cli.checks] == asks                       # what was run


def test_the_check_gives_the_install_line_of_the_system_it_was_told(tmp_path):
    """Catches: a source that judges by the rule of another system than the one its paths are read by."""
    cli = FakeClaudeCli()                                                    # scripted
    cli.outcomes["version"] = failed(127)                                    # not there
    source = through(cli, FakeEnv(tmp_path))                                 # nothing told: the first
    before = asyncio.run(source.check()).verdict.lines[-1]                   # its line
    source.use_host(WINDOWS)                                                 # as the launcher tells it
    after = asyncio.run(source.check()).verdict.lines[-1]                    # the third's
    assert before.endswith("| bash") and after == "irm https://claude.ai/install.ps1 | iex", (before, after)


def test_the_account_is_reduced_to_the_menu_s_facts(tmp_path):
    """Who is signed in, and nothing else of what was printed."""
    cli = FakeClaudeCli()                                                    # scripted
    cli.outcomes["auth_status"] = {"loggedIn": True, "email": "a@example.com", "orgName": "made-up"}  # one key too many
    view = asyncio.run(through(cli, FakeEnv(tmp_path)).account())            # one read
    assert (view.state, view.who) == ("in", "a@example.com") and "made-up" not in repr(view)  # the rest is dropped


def test_claude_code_is_polled_whether_or_not_anyone_asks_to_be_told(tmp_path):
    """`on_change` is None until someone sets it, and Claude Code never calls it: nothing changes with a listener."""
    told, source = [], through(FakeClaudeCli(), FakeEnv(tmp_path))           # over scripted answers

    async def use():
        """Each thing that could be taken for a change."""
        return [await source.read_rows(), await source.check(), await source.account(),
                await source.act(model.STOP, ROW),
                await source.run(source.start_line(Start(IN, "dark")))]      # a list, a check, an act, a start
    assert source.on_change is None                                          # nobody asked
    before = asyncio.run(use())                                              # it works all the same
    source.on_change = lambda: told.append(1)                                # someone asks
    assert asyncio.run(use()) == before and told == []                       # the same answers, and not a word


def test_a_source_that_knows_a_change_tells_it_only_to_who_asked():
    """The other side: the rows are there at the next read either way, and a listener is told once a change."""
    told, source = [], FakeSource()                                          # a source that knows at once
    source.push([ROW])                                                       # nobody asked: nothing breaks
    assert asyncio.run(source.read_rows()).rows == (ROW,)                    # read at the next poll
    source.on_change = lambda: told.append(asyncio.run(source.read_rows()).rows)  # told, it reads again
    source.push([])                                                          # the session went
    assert told == [()]                                                      # once, and the rows were already new


def test_a_source_that_holds_its_terminals_has_no_line_for_the_pane(tmp_path):
    """Claude Code's pane opens by a line, as ever; for a source that holds the terminals there is nothing to run."""
    claude = through(FakeClaudeCli(), FakeEnv(tmp_path))                     # the one source there is
    assert claude.source.can.open == model.LINE and claude.open_line(ROW).argv[1:] == ("attach", ID)  # its line
    assert claude.source.can.bring and not claude.source.can.joins           # one open elsewhere is brought, not shared
    with pytest.raises(model.NotOffered):                                    # the pane will connect instead
        FakeSource(can=Capabilities(model.HELD)).open_line(ROW)


def test_a_source_can_fail_hang_and_refuse():
    """What the fake promises the tests to come: a broken source raises, a slow one waits, and what was not declared, or
    not built by it, does not run."""
    async def go():
        """One source, each way."""
        can = Capabilities(model.LINE, acts=frozenset({model.STOP}))         # one act, and no more
        source = FakeSource(can=can, conversations=FakeConversations())      # with a history
        source.rows, source.held = (ROW,), asyncio.Event()                   # one session; a read that waits
        read = asyncio.ensure_future(source.read_rows())                     # asked
        await asyncio.sleep(0)                                               # its turn
        assert not read.done()                                               # it hangs
        source.held.set()                                                    # let go
        assert (await read).rows == (ROW,)                                   # then it answers
        source.error = failed(1)                                             # a broken list
        with pytest.raises(CliError):                                        # said, never an empty list
            await source.read_rows()
        assert (await source.act(model.STOP, ROW)).code == 0 and source.acts == [(model.STOP, ROW.key)]  # declared
        with pytest.raises(model.NotOffered):                                # not declared
            await source.act(model.DELETE, ROW)
        with pytest.raises(ValueError):                                      # the pane's line
            await source.run(source.open_line(ROW))
        source.conversations.error = OSError("made up")                      # a history that cannot be read
        with pytest.raises(OSError):                                         # raised, never an empty answer
            await source.conversations.read(SID)
    asyncio.run(go())                                                        # one loop


def test_the_backend_holds_claude_code_as_its_default_source(tmp_path):
    """The launcher builds it over the same adapters as the use cases, and runs nothing for it."""
    adapters = fake_adapters(tmp_path)                                       # every adapter a fake
    backend = launcher.build(adapters)                                       # the whole backend
    default = backend.sources.default                                        # where a session starts
    assert (default.source.id, default.source.label, default.source.home) == ("", "Claude Code", None)  # as it is
    assert default.source.can is CAN and backend.sources.of("0000000a") is default  # and what its rows run on
    asyncio.run(default.read_rows())                                         # a read through it
    assert [name for name, _cwd in adapters.cli.calls] == ["list_raw"]       # the first run of all: none at the build
