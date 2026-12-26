"""An added account at work: the argument `source` of `start`, `resumable`, `account` and `account-login`. What is asked
runs on the account named, with its own line, environment, list and history, and nothing of it on the default one. On
the rig: the real wiring over the fakes. Would catch: a session started, a conversation offered or a login opened on
another account than the one named, a cap that counts one account alone, or a launch that holds back the others'.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a command

from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.own import claimed                                            # the real rule of what is the app's own
from ade.model.resumable import Opening                                      # how a past conversation began
from ade.model.settings import Settings                                      # a cap a person set
from ade.model.source import Check, Start                                    # nothing wrong; what a start asks
from ade.model.starts import LastChoice, Starts                              # what is kept of a person's start
from ade.usecases.commands.table import Caller, Via                          # an outside caller
from tests.fakes.accounts import SIGNED_IN                                   # who is signed in
from tests.usecases.accounts_rig import (ID, KEPT, NAME, OUT, PLACE, denied, done, it, lists, logged, mine,
                                         left, rig_of, started)              # the accounts here
from tests.usecases.test_two_records_start import on_the_clock               # time that passes
from tests.usecases.two_rig import A, B, HERE, drawn, entry, there           # two short ids; a folder

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
C, TALK = "0000000c", "00000000-0000-4000-8000-000000000a09"                 # a third id; a past conversation
ITS = {"MADE_UP_HOME": PLACE}                                                # what every line of the account runs with
WHOSE = "Claude Code (work)"                                                 # the name a person reads


async def with_work(tmp_path, *rows, script=None, claim=None):
    """A running backend whose account `work` lists `rows`, beside Claude Code's `A`; a page shows the pane. `claim` is
    the rule of what is the app's own; none given: whatever is listed."""
    rig = rig_of(tmp_path, A, sources=(KEPT,), work=script or lists(*rows))
    rig.adapters.claim = claim or rig.adapters.claim                         # the rig's, unless one is given
    await started(rig)
    rig.join()                                                               # its terminal
    return rig


def test_a_person_starts_a_session_on_an_account(tmp_path):
    """In the pane, by the account's own line and environment. The new session is looked for in its list alone, before
    and after, whatever the default one lists in the same folder meanwhile; then it is selected and opened there."""
    async def case():
        rig, asked = await with_work(tmp_path, there(C, cwd=HERE)), []
        source = it(rig)
        write = source.start_line
        source.start_line = lambda start: (asked.append(start), write(start))[1]
        begun = asyncio.ensure_future(done(rig, "start", folder=HERE, prompt="made-up words", model="opus",
                                           effort="auto", source=NAME))
        await rig.settle()
        launch = rig.pty                                                     # where a person answers its questions
        rig.cli.entries = [entry(A), entry(C, cwd=HERE)]                     # one new here
        source.rows = (there(C, cwd=HERE), there(B, cwd=HERE))               # and one there, beside the one it had
        launch.end(0)
        answer = await begun
        await rig.settle()
        return rig, asked, launch.opened, answer
    rig, asked, launch, answer = asyncio.run(case())
    assert asked == [Start(HERE, "dark", "made-up words", "opus", None)]     # all a start is given
    assert (launch.argv, launch.cwd, launch.env) == (("made-up", "start", "--", "made-up words"), HERE, ITS)
    assert (answer["key"], answer["session_id"], answer["selected"]) == (mine(B), mine(there(B).session_id), True)
    assert rig.hub.view.selected == mine(B) and rig.pty.opened.argv == ("made-up", "open", B)
    assert rig.pty.opened.env == ITS and rig.settings.get().last_model is None  # the default account's is its own
    assert rig.adapters.starts.starts == Starts(((HERE, ID),), ((ID, LastChoice("opus", None)),))  # and this one's
    assert [(one["name"], one["cwd"]) for one in logged(rig, "launch")] == [(WHOSE, HERE)]  # whose, in the log


def test_a_script_starts_one_there_under_the_one_cap(tmp_path):
    """The cap counts the live sessions of every account; the line is run by the account named, and by no other."""
    async def case():
        rig = await with_work(tmp_path, there(A))
        source = it(rig)
        run, here = source.run, []

        async def ran(line):
            source.rows = (there(A), there(B, cwd=HERE))                     # listed from the next read on
            return await run(line)
        source.run, rig.cli.run_launch = ran, here.append
        asks = {"folder": HERE, "model": "auto", "effort": "auto", "source": ID}  # by its id
        rig.settings.get = lambda: Settings(cap=2)
        full = await rig.table.call("start", asks, SCRIPT)                   # one here, one there: two
        rig.settings.get = lambda: Settings(cap=3)
        return rig, full, len(source.lines), await rig.table.call("start", asks, SCRIPT), here
    rig, full, before, answer, here = asyncio.run(case())
    assert "the cap of 2 live background sessions is reached" in full["error"] and before == 0  # nothing was run
    assert answer["ok"] and answer["result"]["key"] == mine(B) and here == []
    assert [line.argv for line in it(rig).lines] == [("made-up", "start")] and mine(B) in drawn(rig)
    assert [(one["name"], one["caller"]) for one in logged(rig, "launch")] == [(WHOSE, "made-up caller")]


def test_a_session_that_shows_late_is_the_apps_own_in_its_account(tmp_path):
    """None is listed in time: said so. Listed a moment later, it is known by the claim that the start left on its
    folder, in that account and in no other."""
    async def case():
        rig = await with_work(tmp_path, claim=claimed)                       # the real rule
        asked = asyncio.ensure_future(rig.table.call("start", {"folder": HERE, "source": NAME}, SCRIPT))
        await on_the_clock(rig, 14)
        answer, it(rig).rows = await asked, (there(B, cwd=HERE),)
        await rig.sessions.poll_once(mine(B))
        return answer["ok"], drawn(rig)
    assert asyncio.run(case()) == (False, [mine(B), A])


def test_a_launch_of_one_account_holds_back_no_start_of_another(tmp_path):
    """Its question waits in the pane for the person; meanwhile a script starts a session of the default account in the
    very same folder."""
    async def case():
        rig = await with_work(tmp_path)
        waiting = asyncio.ensure_future(done(rig, "start", folder=HERE, source=NAME))
        await rig.settle()
        launch, own = rig.pty, rig.cli.run_launch

        async def ran(line):
            rig.cli.entries = [entry(A), entry(B)]
            return await own(line)
        rig.cli.run_launch = ran
        other = asyncio.ensure_future(rig.table.call("start", {"folder": HERE}, SCRIPT))
        for _ in range(4):
            await rig.settle()
        seen = waiting.done(), other.done() and other.result()["result"]["key"]
        launch.end(1)                                                        # the person said no
        await on_the_clock(rig, 1)
        with pytest.raises(AssertionError, match="not started"):
            await waiting
        await on_the_clock(rig, 1)
        return seen, (await other)["ok"], drawn(rig)
    assert asyncio.run(case()) == ((False, B), True, [B, A])


def test_the_past_conversations_of_an_account_are_offered_and_go_on_there(tmp_path):
    """A copied folder: both accounts hold a conversation of one id. Each is offered as its own, one that a row holds is
    not, and going on with it is run by its account."""
    async def case():
        rig = await with_work(tmp_path)
        source = it(rig)
        source.conversations.openings = {id: Opening(id, HERE, f"made-up {id[-3:]}", None)
                                         for id in (TALK, there(B).session_id)}
        rig.cli.entries, source.rows = [entry(A, sessionId=TALK)], (there(B),)  # one held here, the other there
        await rig.sessions.poll_once(), await rig.sessions.poll_once(mine(B))
        offered = [await done(rig, "resumable", folder=HERE, **whose) for whose in ({}, {"source": NAME})]
        run = source.run

        async def ran(line):
            source.rows = (there(B), there(C, cwd=HERE, sessionId=TALK))
            return await run(line)
        source.run = ran
        begun = asyncio.ensure_future(done(rig, "resume", session_id=offered[1]["rows"][0]["session_id"], folder=HERE))
        await on_the_clock(rig, 2)
        return rig, [[(row["session_id"], row["name"]) for row in one["rows"]] for one in offered], await begun
    rig, offered, answer = asyncio.run(case())
    assert offered == [[], [(mine(TALK), TALK[:8])]]                         # named by its account; read by its own id
    assert answer["key"] == mine(C) == rig.hub.view.selected
    assert [line.argv for line in it(rig).lines] == [("made-up", "resume", TALK)]
    assert [one["name"] for one in logged(rig, "resume")] == [WHOSE]


def test_who_is_signed_in_is_asked_of_the_account_named(tmp_path):
    """The menu's facts, each account's own; the credential it does not run with is said beside an added one's alone."""
    async def case():
        rig = await with_work(tmp_path)
        rig.cli.outcomes["auth_status"] = {"loggedIn": True, "email": "first@example.invalid"}
        plain = await done(rig, "account"), await done(rig, "account", source=NAME)
        rig.adapters.accounts.signed = ("MADE_UP_KEY",)                      # the app was started with it
        return plain, (await done(rig, "account"), await done(rig, "account", source=NAME))
    (first, work), (again, noted) = asyncio.run(case())
    assert (first["who"], work["who"]) == ("first@example.invalid", SIGNED_IN.who) and "note" not in work
    assert again == first and noted["note"].startswith("MADE_UP_KEY: set where HAIDES was started")


def test_a_login_opens_as_the_account_named_and_its_end_asks_again(tmp_path):
    """In the pane, with its environment, and its name beside it; signed in, the bar has nothing more to say."""
    async def case():
        rig = await with_work(tmp_path, script=left)
        said = rig.hub.state()["rows_problem"]["message"]
        await done(rig, "account-login", source="WORK")                      # whatever the case
        pane, opened, kind = rig.hub.state()["terminal"], rig.pty.opened, rig.terminal.kind
        it(rig).checked = Check()                                            # somebody signed in
        rig.pty.end(0)
        await rig.settle(), await rig.settle()
        return said, pane, opened, kind, rig.hub.state()["rows_problem"]
    said, pane, opened, kind, after = asyncio.run(case())
    assert said == OUT.line and kind is PtyKind.LOGIN and pane["note"].startswith(f"{WHOSE} login")
    assert (opened.argv, opened.env) == (("made-up", "login"), ITS) and after is None


def test_another_terminal_is_said_only_when_its_account_can_be_told(tmp_path):
    """A `claude attach` line does not say its account. While both list a session of that short id, the app's own or
    not, nothing is said of another terminal and a return tells no size again; said when it can be of no other."""
    async def case():
        rig = await with_work(tmp_path, claim=claimed)                       # what shows later is not its own
        rig.adapters.clients.clients = {A: [9001], B: [9002]}                # each in another terminal too
        note = lambda: (rig.hub.state()["terminal"]["note"] or "")[:13]

        async def later():
            await rig.sessions.poll_once(mine(A)), await rig.clock.advance(10)  # the lists, then the next ask
            return note(), len(rig.adapters.clients.asked)
        await done(rig, "select", session=A, now=True)
        await rig.settle()
        said = [await later()]
        it(rig).rows = (there(A),)
        said.append(await later())
        rig.pty.sizes.clear()
        rig.backend.clients.visible(False), rig.backend.clients.visible(True)  # the person comes back
        told = list(rig.pty.sizes)
        apart = drawn(rig), len(rig.sessions.rows())                         # two sessions, one of them drawn
        it(rig).rows = (there(B),)
        said.append(await later())
        await done(rig, "adopt", session=mine(B)), await done(rig, "select", session=mine(B), now=True)
        await rig.settle()
        return said, told, apart, note(), rig.adapters.clients.asked[-1][0]
    said, told, apart, last, asked = asyncio.run(case())
    assert [words for words, _ in said] == ["also attached", "", "also attached"] and said[1][1] == said[0][1]
    assert told == [] and apart == ([A], 2)
    assert (last, asked) == ("also attached", B)                             # the account's own, by its own short id


def test_an_account_forgotten_while_its_launch_waits_leaves_the_launch_to_the_person(tmp_path):
    """It stays open in the pane, to be answered. What it starts is in no list that is read any more: said in words, and
    nothing is selected."""
    async def case():
        rig = await with_work(tmp_path)
        begun = asyncio.ensure_future(denied(rig, "start", folder=HERE, source=NAME))
        await rig.settle()
        await done(rig, "account-forget", source=NAME)
        waits = not rig.pty.closed and not begun.done()
        rig.pty.end(0)                                                       # answered, and started there
        return rig, waits, await begun
    rig, waits, said = asyncio.run(case())
    assert waits and said == f"{ID}: the CLI or the account it runs on is not there any more"
    assert rig.hub.view.selected is None and drawn(rig) == [A] and logged(rig, "command.error") == []
@pytest.mark.parametrize("command, args", [
    ("start", {"folder": HERE}), ("resumable", {"folder": HERE}), ("account", {}), ("account-login", {})])
def test_no_such_account_is_said_and_nothing_is_run(tmp_path, command, args):
    """A name of none, and the name of one forgotten since: in words, with the names there are."""
    async def case():
        rig = await with_work(tmp_path, there(B))
        source, first = it(rig), await denied(rig, command, **args, source="nobody")
        await done(rig, "account-forget", source=NAME)
        return rig, source, first, await denied(rig, command, **args, source=NAME)
    rig, source, first, later = asyncio.run(case())
    assert first.endswith("no account or CLI is called nobody: there are Claude Code, work")
    assert later.endswith("no account or CLI is called work: there are Claude Code")
    assert source.lines == [] and rig.ptys == [] and logged(rig, "command.error") == []  # a refusal, no fault


@pytest.mark.parametrize("command", ["account", "account-login"])
def test_an_account_that_reads_another_folder_is_asked_nothing_more(tmp_path, command):
    """Its adapter refuses: the words name both folders, no address is answered and no login opens."""
    words = f"{WHOSE}: it reads /other, not {PLACE}: nothing of it is used"

    def wrong(source):
        async def account():
            raise ValueError(words)

        def login_line():
            raise ValueError(words)
        source.account, source.login_line = account, login_line
    async def case():
        rig = await with_work(tmp_path, script=wrong)
        return await denied(rig, command, source=NAME), rig.ptys
    said, ptys = asyncio.run(case())
    assert said.endswith(words) and ptys == []
