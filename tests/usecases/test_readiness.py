"""Claude Code absent, too old, not signed in, said in the bar and in the pane's card (`usecases/readiness`).
On the rig (the real wiring over the fakes), with a subscriber that records EVERY pushed state: a check of the final
state alone cannot see a raw problem pushed for an instant. Every value is made up; every expected word written out."""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case per verdict

from ade import launcher                                                     # the start and the stop
from ade.model.command_line import CliError, CliResult, CommandLine          # a failure, as the adapter raises it
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.start_choice import CHOICE                                        # every start's model and effort
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_start import FOLDER, launches_add                   # a caller's start that lists its row

A, B = "0000000a", "0000000b"                                                # two made-up sessions
INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # quoted from the setup page
LINES = {                                                                    # kind → (bar line, card title, card lines)
    "claude-absent": (
        f"Claude Code is not installed, or not on the PATH this app sees. To install it: {INSTALL}",
        "Claude Code was not found",
        ["It is not installed, or it is not on the PATH this app sees.", "To install it, run this in a terminal:",
         INSTALL]),
    "claude-too-old": (
        "Claude Code 2.1.300 is older than 2.1.317, the oldest this app supports. To update it: claude update",
        "Claude Code is too old",
        ["Claude Code 2.1.300 was found; this app needs 2.1.317 or newer.",
         "Installed with a package manager? Update it there. Otherwise run this in a terminal:", "claude update"]),
    "claude-not-logged-in": (
        "Claude Code is not signed in. To sign in, run this in a terminal: claude auth login",
        "Claude Code is not signed in",
        ["No account is signed in to Claude Code here.",
         "Sign in… opens Claude Code's own login in the pane. Or run this in a terminal:", "claude auth login"]),
}
SIGN_IN = {"claude-not-logged-in": {"words": "sign in…", "armed": "sign in…", "login": True}}  # the control, on that alone
NONE_CARD = {"kind": "none", "title": "No session selected", "lines": [], "opens": False,
             "control": None}                                                # the card of nothing selected, today's


def failure(code: int, said: str) -> CliError:
    """A `claude` run that failed with `code`, its message `said`, as the adapter raises it."""
    result = CliResult(CommandLine(("claude", "agents", "--json", "--all"), "/home/user"), code, "", said)  # made up
    return CliError(said, result)                                            # the raw output travels


ABSENT = failure(127, "claude could not start in /home/user: [Errno 2] made-up: 'claude'")  # not on the PATH


def scripted(rig, kind: str) -> None:
    """The fake `claude` of each verdict: absent (its list fails too), too old (it lists), not signed in (it lists)."""
    if kind == "claude-absent":                                              # nothing runs
        rig.cli.outcomes["version"], rig.cli.list_error = ABSENT, ABSENT     # neither the check nor the list
    elif kind == "claude-too-old":                                           # an old one
        rig.cli.outcomes["version"] = "2.1.300 (Claude Code)"                # below the floor
    else:                                                                    # a recent one, signed out
        rig.cli.outcomes["login"] = False                                    # `auth status` says so


def problem_of(kind: str) -> dict:
    """The bar's problem of a verdict, written out."""
    return {"kind": "claude", "message": LINES[kind][0], "raw": None}        # its line, no raw


def card_of(kind: str) -> dict:
    """The pane's card of a verdict, written out: its last line is the command to run, apart from the others; the
    sign-in on the one a login mends."""
    *lines, command = LINES[kind][2]                                         # the words, then the command
    return {"kind": kind, "title": LINES[kind][1], "lines": lines, "command": command, "opens": False,
            "control": SIGN_IN.get(kind)}                                    # or none


class Pushes:
    """A page's state socket: every pushed `rows_problem` and pane card, in order."""

    def __init__(self, hub):
        """Subscribed at once (it gets the tree as it is now)."""
        self.problems, self.cards = [], []                                   # in order
        hub.subscribe(self)                                                  # every push from now on

    def __call__(self, state) -> None:
        """One push."""
        self.problems.append(state["rows_problem"])                          # the bar's problem
        self.cards.append(state["terminal"]["card"])                         # the pane's card

    def kinds(self) -> list:
        """The kind of each pushed problem (None: none)."""
        return [None if p is None else p["kind"] for p in self.problems]     # in order


def versions(rig) -> int:
    """How many times `claude --version` was asked."""
    return sum(1 for name, _cwd in rig.cli.checks if name == "version")      # the fake's own record


@pytest.mark.parametrize("kind", sorted(LINES))
def test_a_start_says_each_verdict_in_the_bar_and_the_card_and_never_waits_for_the_read(tmp_path, kind):
    # Catches: a start held back by the check (the first state pushed only once `claude` answered), or a verdict said
    # in one of its two places only.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        scripted(rig, kind)                                                  # the case's `claude`
        rig.cli.held = asyncio.Event()                                       # the check waits
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the whole start returns
        assert rig.hub.state()["terminal"]["card"] == NONE_CARD and "claude" not in pushes.kinds()  # pushed already
        rig.cli.held.set()                                                   # the check answers
        await rig.settle()                                                   # its task ends
        assert rig.hub.state()["rows_problem"] == problem_of(kind)           # in the bar
        assert rig.hub.state()["terminal"]["card"] == card_of(kind)          # in the pane: nothing selected
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_absent_over_a_failing_list_never_pushes_the_raw_failure_again_and_the_card_stays(tmp_path):
    # Catches: the raw failure pushed at every poll between two verdicts (the bar blinks every 2 s), and a card that a
    # poll or a page leaving puts back to «No session selected».
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # whatever was listed before
        scripted(rig, "claude-absent")                                       # `claude` is not there
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the first poll fails
        await rig.settle()                                                   # the check runs
        first = pushes.kinds().index("claude")                               # the verdict's first push
        for _ in range(3):                                                   # three polls, each failing
            await rig.sessions.poll_once()                                   # as the clock would
        assert "list" not in pushes.kinds()[first:] and pushes.kinds()[-1] == "claude"  # never the raw failure again
        assert rig.sessions.problem()["kind"] == "list"                      # the list's own problem is kept
        page, _sink = rig.join()                                             # a page opens its terminal
        await rig.terminal.leave(page)                                       # and closes it: the pane given nothing
        shown = pushes.cards[pushes.cards.index(card_of("claude-absent")):]  # every card since the verdict's
        assert shown and all(card == card_of("claude-absent") for card in shown)  # it stayed
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_too_old_over_a_whole_list_shows_the_rows_and_refuses_nothing(tmp_path):
    # Catches: the verdict handed to `Sessions` as the list's problem: every start, wake and shell would then be
    # refused as «the list could not be read», and the rows hidden.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        scripted(rig, "claude-too-old")                                      # an old one that lists
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the start
        await rig.settle()                                                   # the check runs
        await rig.sessions.poll_once()                                       # a poll under the verdict
        assert rig.sessions.problem() is None and [r["key"] for r in rig.hub.state()["rows"]] == [A]  # the rows
        assert rig.hub.state()["rows_problem"] == problem_of("claude-too-old") and None not in pushes.kinds()[
            pushes.kinds().index("claude"):]                                 # the verdict, never «none» between
        launches_add(rig, [entry(B, cwd=FOLDER)])                            # the launch lists one new row
        started = await rig.lifecycle.start_for_caller(FOLDER, None, select=False, caller="made-up caller", **CHOICE)
        assert started.row.key == B and started.error is None                # started: lifecycle's check passed
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


NO_LIST = {**NONE_CARD, "kind": "no_list", "title": "The sessions of Claude Code could not be listed", "lines": [
    "made-up failure of the list", "It is asked again by itself. To see what is wrong, run that line in a terminal."]}


def test_a_list_that_fails_for_another_reason_while_claude_is_fine_is_said_in_the_bar_and_in_the_pane(tmp_path):
    # Catches: a regression of the list's own problem (its words, its kind, its raw output) when Claude Code is fine; a
    # pane that says «No session selected» to somebody whose sessions could not be listed.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        rig.cli.list_error = failure(1, "made-up failure of the list")       # the list fails; `claude` is fine
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the start
        await rig.settle()                                                   # the check runs: fine
        assert versions(rig) == 1 and "claude" not in pushes.kinds()          # read once, nothing said of it
        assert rig.hub.state()["rows_problem"] == {"kind": "list", "message": "made-up failure of the list",
                                                   "raw": "made-up failure of the list"}  # as today
        assert rig.hub.state()["terminal"]["card"] == NO_LIST                # which line failed, and what follows
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_while_fine_a_failing_list_asks_one_read_in_thirty_seconds_the_start_s_counted(tmp_path):
    # Catches: `claude auth status` run at every failed poll (every 2 s), or the start's read not counted.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        rig.cli.list_error = failure(1, "made-up failure of the list")       # every poll fails
        await launcher.start(rig.backend)                                    # the start's read: the first
        await rig.settle()                                                   # it ran
        assert versions(rig) == 1                                            # the first poll's failure asked it
        await rig.clock.advance(29.0)                                        # fourteen failed polls
        await rig.settle()                                                   # anything they asked
        assert versions(rig) == 1                                            # none inside 30 s
        await rig.clock.advance(1.0)                                         # the poll at 30 s
        await rig.settle()                                                   # its read
        assert versions(rig) == 2                                            # one more, and only one
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_while_a_verdict_stands_it_is_read_every_thirty_seconds_and_goes_once_fine(tmp_path):
    # Catches: a too-old verdict over a list that reads whole that never goes (nothing fails, so nothing asks), or
    # reads that go on after Claude Code is fine.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        scripted(rig, "claude-too-old")                                      # an old one that lists
        await launcher.start(rig.backend)                                    # the start's read
        await rig.settle()                                                   # it ran
        assert versions(rig) == 1 and rig.hub.state()["rows_problem"] == problem_of("claude-too-old")
        await rig.clock.advance(30.0)                                        # one span
        await rig.settle()                                                   # its read
        assert versions(rig) == 2                                            # read again, the list being whole
        rig.cli.outcomes["version"] = "2.1.332 (Claude Code)"                # updated meanwhile
        await rig.clock.advance(30.0)                                        # the next span
        await rig.settle()                                                   # its read: fine
        assert versions(rig) == 3 and rig.hub.state()["rows_problem"] is None  # the words went by themselves
        assert rig.hub.state()["terminal"]["card"] == NONE_CARD              # the card too
        await rig.clock.advance(120.0)                                       # four spans more
        await rig.settle()                                                   # nothing asked
        assert versions(rig) == 3                                            # the reads stopped
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_the_login_s_own_end_reads_at_once_and_a_sign_in_made_there_clears_the_words(tmp_path):
    # Catches: «not signed in» left in the bar and the card for up to 30 s after the person signed in from the
    # account's menu (seen on 20 Dec: a second press of Sign in… was needed), or a read on another view's end.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        scripted(rig, "claude-not-logged-in")                                # signed out
        await launcher.start(rig.backend)                                    # the start's read
        await rig.settle()                                                   # it ran
        assert versions(rig) == 1 and rig.hub.state()["rows_problem"] == problem_of("claude-not-logged-in")
        answer = await asyncio.wait_for(rig.table.call("account-login", {}, PAGE_CALLER), 1.0)  # Sign in…
        assert answer["ok"] is True                                          # the login in the pane
        rig.cli.outcomes["login"] = True                                     # the person signed in there
        rig.pty.end(0)                                                       # and `claude auth login` ended
        await rig.clock.advance(0.0)                                         # the pane given back
        await rig.settle()                                                   # the read the end asked for
        assert versions(rig) == 2                                            # at once, not in 30 s
        assert rig.hub.state()["rows_problem"] is None                       # the bar's words went
        assert rig.hub.state()["terminal"]["card"] == NONE_CARD              # and the card's
        await rig.clock.advance(120.0)                                       # four spans more
        await rig.settle()                                                   # nothing asked
        assert versions(rig) == 2                                            # the 30 s read was cancelled with it
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_a_selected_row_keeps_its_card_and_a_gone_selection_reads_not_listed(tmp_path):
    # Catches: a verdict card put over a selected row's own card, and «the list could not be read» said of a
    # selection that is simply gone from a list that was read whole.
    async def body():
        rig = Rig(tmp_path, [entry(A, pid=None, state="stopped")])           # one asleep session
        scripted(rig, "claude-too-old")                                      # an old one that lists
        rig.cli.held = asyncio.Event()                                       # the check waits
        await launcher.start(rig.backend)                                    # nothing selected yet
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # an arrow onto it
        rig.cli.held.set()                                                   # the check answers
        await rig.settle()                                                   # the verdict
        await rig.sessions.poll_once()                                       # and a poll
        assert rig.hub.state()["rows_problem"] == problem_of("claude-too-old")  # in the bar
        assert rig.hub.state()["terminal"]["card"]["kind"] == "asleep"       # the row's own card
        await launcher.stop(rig.backend)                                     # ended
        two = Rig(tmp_path / "two", [entry(B)])                              # A is gone from this list
        scripted(two, "claude-too-old")                                      # the same old one
        two.store.layout = {"selected": A}                                   # A left selected
        two.store.settings = {"start": "as_left"}                            # «Open on»: as left, the start under test
        await launcher.start(two.backend)                                    # read whole: A not listed
        await two.settle()                                                   # the verdict
        await two.sessions.poll_once()                                       # a poll under it
        assert two.hub.state()["rows_problem"] == problem_of("claude-too-old")  # a problem stands in the bar
        assert two.hub.state()["terminal"]["card"]["title"] == f"{A}, left selected, is not listed now"  # not «unread»
        await launcher.stop(two.backend)                                     # ended
    asyncio.run(body())


def test_the_stop_cancels_a_read_under_way(tmp_path):
    # Catches: a check still running (a `claude` process held) after the backend ended.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        rig.cli.held = asyncio.Event()                                       # the check never answers
        await launcher.start(rig.backend)                                    # the read starts
        await rig.settle()                                                   # it waits inside the check
        assert versions(rig) == 1                                            # it began
        await launcher.stop(rig.backend)                                     # the backend ends
        await rig.settle()                                                   # the cancel lands
        left = [t for t in asyncio.all_tasks() if t.get_coro().__qualname__ == "Readiness._read" and not t.done()]
        assert left == []                                                    # no read left
        rig.backend.readiness.start()                                        # asked again after the stop
        await rig.settle()                                                   # nothing begins
        assert versions(rig) == 1                                            # no new read
    asyncio.run(body())


def test_nothing_is_said_when_claude_is_fine(tmp_path):
    # Catches: a verdict made up from the defaults (the fake app's default scene must show nothing of this).
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # the fakes' defaults: fine
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the start's read
        await rig.settle()                                                   # it ran
        assert versions(rig) == 1 and [name for name, _cwd in rig.cli.checks] == ["version", "login"]
        assert "claude" not in pushes.kinds() and rig.hub.state()["terminal"]["card"] == NONE_CARD
        assert [e for e in rig.log.events if e[0].startswith("claude.")] == []  # nothing logged either
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


@pytest.mark.parametrize("line, said", [("made-up line", {"outcome": "unreadable"}),
                                        ("2.1.400 (Claude Code)", {"version": "2.1.400", "outcome": "untested"})])
def test_an_unreadable_or_newer_version_is_one_log_line_at_start_and_nothing_in_the_window(tmp_path, line, said):
    # Catches: a newer Claude Code nagged about in the window, a line of another shape read as a verdict, or the
    # version's line written to the log as printed.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        rig.cli.outcomes["version"] = line                                   # what `--version` printed
        pushes = Pushes(rig.hub)                                             # a page's socket
        await launcher.start(rig.backend)                                    # the start's read
        await rig.settle()                                                   # it ran
        rig.cli.list_error = failure(1, "made-up failure of the list")       # later reads, asked by failed polls
        for _ in range(2):                                                   # two spans, each read let run
            await rig.clock.advance(30.0)                                    # a failed poll at its end asks
            await rig.settle()                                               # the read ran
        assert versions(rig) == 3                                            # read again twice meanwhile
        assert [e for e in rig.log.events if e[0].startswith("claude.")] == [("claude.version", said)]  # once
        assert "claude" not in pushes.kinds() and rig.hub.state()["terminal"]["card"] == NO_LIST  # its list's failure alone
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_a_verdict_s_log_line_names_its_kind_only(tmp_path):
    # Catches: anything Claude Code printed carried into the log with a verdict (the adapter keeps it; the log keeps
    # the kind).
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        scripted(rig, "claude-not-logged-in")                                # signed out
        await launcher.start(rig.backend)                                    # the start's read
        await rig.settle()                                                   # it ran
        rig.cli.outcomes["login"] = True                                     # signed in meanwhile
        await rig.clock.advance(30.0)                                        # the next read
        await rig.settle()                                                   # fine again
        assert [e for e in rig.log.events if e[0].startswith("claude.")] == [
            ("claude.verdict", {"state": "claude-not-logged-in"}), ("claude.verdict", {"state": "none"})]
        await launcher.stop(rig.backend)                                     # ended
    asyncio.run(body())


def test_a_list_that_does_not_come_holds_no_start_back_and_is_said_until_it_does(tmp_path):
    # Catches: a page that waits for `claude`; an empty «No session selected» meanwhile; words that stay after the rows
    # came; a read that nobody follows once the start went on.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one listed session
        read, gate = rig.cli.list_raw, asyncio.Event()

        async def slow(*args, **more):
            await gate.wait()                                                # as a `claude` that hangs
            return await read(*args, **more)
        rig.cli.list_raw = slow
        starting = asyncio.ensure_future(launcher.start(rig.backend))
        while not starting.done():
            await rig.clock.advance(0.1)
            await asyncio.sleep(0.001)
        await rig.clock.advance(1.0)                                         # past the moment it is said
        tree = rig.hub.state()
        late = tree["rows_problem"], tree["terminal"]["card"]["title"], [row["key"] for row in tree["rows"]]
        gate.set()
        await rig.settle()
        tree = rig.hub.state()
        after = tree["rows_problem"], tree["terminal"]["card"], [row["key"] for row in tree["rows"]]
        await launcher.stop(rig.backend)                                     # ended
        return late, after
    late, after = asyncio.run(body())
    assert late == ({"kind": "waits", "message": "no answer from Claude Code yet", "raw": None},
                    "No answer from Claude Code yet", [])
    assert after == (None, NONE_CARD, [A])
