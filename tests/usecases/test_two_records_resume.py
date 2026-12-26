"""A past conversation taken up again when two accounts may each hold one of the same id: the name a page sends says
which one is meant, and everything after it (the list read before, the line run, the rows new since, the claim left when
none shows, the folder asked about) is of that account. Would catch: a conversation that goes on under the wrong login,
or a second copy of one that is open.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # one ability more

import pytest                                                                # the two ways a page asks

from ade.model.command_line import CliError, CliResult, CommandLine          # how a list fails
from ade.model.own import claimed                                            # the real rule of what is the app's own
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.source import UNTRUSTED                                     # how the second CLI refuses a folder
from tests.usecases.test_two_records import begun, do, history, sid          # one command; a start's reads
from tests.usecases.test_two_records_start import last_run, on_the_clock     # two starts; time that passes
from tests.usecases.two_rig import A, ALL, B, OTHER, THERE, both, drawn, entry, its, read, there  # the two lists

NEW = "000000e1"                                                             # the short id a resume gives
FAILED = CliError("made-up failure", CliResult(CommandLine((OTHER,), "/"), 1, "", ""))  # a list that fails


def lists(other, *rows) -> None:
    """The next resume of the second CLI lists `rows`."""
    run = other.run                                                          # the fake's own

    async def resumed(line):
        """The line, then its session."""
        other.rows = rows                                                    # listed from the next read on
        return await run(line)
    other.run = resumed                                                      # from now on


async def answered(rig, name: str, steps: int = 6, **args) -> dict:
    """One command of the page that waits on the clock; its answer."""
    call = asyncio.ensure_future(rig.table.call(name, args, PAGE_CALLER))    # as the page sends it
    await on_the_clock(rig, steps)                                           # the reads after the line
    return await call


def test_a_past_conversation_named_by_its_account_goes_on_there(tmp_path):
    """`resume` of one of the second account's, while the first one has its copy open: not held, and run there."""
    async def case():
        store = await last_run(tmp_path, "made-up label")
        rig, other = both(tmp_path, [entry(A)], record=store)                # its copy is open here
        await begun(rig)
        await do(rig, "hide", session=its(A))                                # out of the list
        await do(rig, "forget", session_id=its(sid(A)))                      # and of the record
        run = other.run

        async def resumed(line):
            """The resume, then its session."""
            other.rows = (there(A),)
            return await run(line)
        other.run = resumed
        call = asyncio.ensure_future(do(rig, "resume", session_id=its(sid(A)), folder=THERE))
        await on_the_clock(rig, 2)
        await call
        again = await rig.table.call("resume", {"session_id": its(sid(A)), "folder": THERE}, PAGE_CALLER)
        return other.lines, rig.hub.view.selected, again, [n for n, _ in rig.cli.calls if n != "list_raw"]
    lines, selected, again, here = asyncio.run(case())
    assert [line.argv for line in lines] == [(OTHER, "resume", sid(A))] and selected == its(A) and here == []
    assert again["ok"] is False and "is in the list now" in again["error"]   # it is held by its own row now


def test_a_folder_the_second_cli_does_not_trust_is_asked_about_by_that_cli(tmp_path):
    """The act offered on the card names the account, and pressing it opens that CLI's line, with its variables and the
    person's own name for the session."""
    async def case():
        store = await last_run(tmp_path, "made-up label")
        rig, other = both(tmp_path, [entry(A)], record=store)                # its copy is open here
        other._env = {"MADE_UP_HOME": "/made-up-work"}                       # what makes it the second account
        await begun(rig)
        rig.join()
        other.outcomes["run"] = (1, "", UNTRUSTED)                           # it refuses the folder
        await do(rig, "select", session=its(A), open=True)
        await on_the_clock(rig)
        offer = rig.hub.state()["terminal"]["card"]["control"]["trust"]      # what the page draws
        await do(rig, "hide", session=its(A))                                # no row holds the conversation there
        pressed = asyncio.ensure_future(do(rig, "trust", **offer))           # the copy listed here holds nothing back
        await rig.settle()
        opened = rig.pty.opened
        other.rows = (there(A),)                                             # «yes», typed in the pane
        rig.pty.end(0)
        await on_the_clock(rig)
        await pressed
        said = [fields for event, fields in rig.log.events if event == "trust"]
        return offer, opened, rig.hub.view.selected, said
    offer, opened, selected, said = asyncio.run(case())
    assert offer == {"session_id": its(sid(A)), "folder": THERE}             # whose conversation it is
    assert opened.argv == (OTHER, "resume", sid(A), "--name", "made-up label")  # the line it refused
    assert opened.env["MADE_UP_HOME"] == "/made-up-work"                     # as that account
    assert selected == its(A)                                                # «yes»: the session, its own
    assert [one["name"] for one in said] == ["Made-up CLI"]                  # whose it was, in the log


def test_the_panels_refusal_for_the_folder_names_the_account_too(tmp_path):
    """No row, no card: the answer carries the act, under the name `trust` takes."""
    async def case():
        rig, other = both(tmp_path, [])
        await begun(rig)
        other.outcomes["run"] = (1, "", UNTRUSTED)                           # it refuses the folder
        return await answered(rig, "resume", session_id=its(sid(A)), folder=THERE)
    answer = asyncio.run(case())
    assert answer["trust"] == {"session_id": its(sid(A)), "folder": THERE} and UNTRUSTED.strip() in answer["error"]


@pytest.mark.parametrize("name", ["resume", "trust"])
def test_a_conversation_opened_there_meanwhile_is_not_resumed(tmp_path, name):
    """Its list, read again before the line, holds it: a resume would start a copy. The copy in the first account's list
    says nothing."""
    async def case():
        rig, other = both(tmp_path, [entry(A)])
        await begun(rig)
        other.rows = (there(A),)                                             # opened in a terminal a moment ago
        answer = await answered(rig, name, session_id=its(sid(A)), folder=THERE)
        return answer, other.lines, rig.ptys
    answer, lines, ptys = asyncio.run(case())
    assert answer["ok"] is False and "is open now: nothing was resumed" in answer["error"]
    assert lines == [] and ptys == []                                        # nothing was run, nor opened


def test_one_that_was_put_away_there_is_restored_and_no_copy_is_started(tmp_path):
    """The panel offers a conversation the second account's history holds: one path to one conversation."""
    async def case():
        rig, other = both(tmp_path, [], there(A))
        await begun(rig)
        await do(rig, "hide", session=its(A))
        answer = await answered(rig, "resume", session_id=its(sid(A)), folder=THERE)
        return answer["result"], other.lines, drawn(rig)
    answer, lines, rows = asyncio.run(case())
    assert answer == {"key": its(A), "session_id": its(sid(A)), "restored": True} and lines == [] and rows == [its(A)]


@pytest.mark.parametrize("breaks, says", [
    (0, "the list could not be read before the resume: Made-up CLI: made-up failure; nothing was started"),
    (1, "not known whether a session started: the list could not be read after the launch: Made-up CLI: made-up")])
def test_a_list_that_fails_there_is_said_and_nothing_is_guessed(tmp_path, breaks, says):
    """Before the line: nothing is run. After it: never «not started»."""
    async def case():
        rig, other = both(tmp_path, [entry(B)])                              # the first account's list goes on well
        await begun(rig)
        whole, reads = other.read_rows, []

        async def read_rows():
            """Whole `breaks` times more, then not at all."""
            reads.append(1)
            if len(reads) > breaks:
                raise FAILED
            return await whole()
        other.read_rows = read_rows
        return await answered(rig, "resume", steps=30, session_id=its(sid(A)), folder=THERE), len(other.lines)
    answer, ran = asyncio.run(case())
    assert answer["ok"] is False and says in answer["error"] and ran == breaks


def test_a_second_try_is_of_one_copy_alone(tmp_path):
    """Its CLI refused the resume; ↵ tries again. Meanwhile that row cannot be put away, and its copy can."""
    async def case():
        store = await last_run(tmp_path)
        rig, other = both(tmp_path, [entry(A)], record=store)
        await begun(rig)
        rig.join()
        other.outcomes["run"] = (1, "", "made-up refusal\n")
        await do(rig, "select", session=its(A), open=True)
        await on_the_clock(rig)
        kind = rig.hub.state()["terminal"]["card"]["kind"]
        other.held = asyncio.Event()                                         # its list is slow: the try goes on
        await do(rig, "select", session=its(A), open=True)                   # ↵ on the card
        await rig.settle()
        no = await rig.table.call("hide", {"session": its(A)}, PAGE_CALLER)
        await do(rig, "hide", session=A)                                     # the copy: at once
        other.held.set()
        await on_the_clock(rig)
        return kind, no, drawn(rig), len(other.lines)
    kind, no, rows, tries = asyncio.run(case())
    assert kind == "not_woken" and no["ok"] is False and rows == [its(A)] and tries == 2


def test_of_two_new_sessions_the_resumed_one_is_selected(tmp_path):
    """Another one started in the same folder at the same moment."""
    async def case():
        rig, other = both(tmp_path, [])
        await begun(rig)
        lists(other, there(B, cwd=THERE), there(NEW, sessionId=sid(A)))
        answer = await answered(rig, "resume", session_id=its(sid(A)), folder=THERE)
        return answer["result"]["key"], answer["result"]["session_id"], rig.hub.view.selected
    assert asyncio.run(case()) == (its(NEW), its(sid(A)), its(NEW))          # under the name that was asked for


def test_a_resume_that_shows_no_session_leaves_its_claim_in_its_own_account(tmp_path):
    """It is listed late: the app's own then, by the claim on its folder. A stranger that was there before stays one,
    and nothing of the folder is claimed in the first account."""
    async def case():
        rig, other = both(tmp_path, [], there(B), can=replace(ALL, elsewhere=True), claim=claimed)  # the real rule
        await begun(rig)
        first = await answered(rig, "resume", steps=30, session_id=its(sid(A)), folder=THERE)  # its reads are over
        other.rows = (there(B), there(NEW, sessionId=sid(A)))                # a moment later
        rig.cli.entries = [entry(NEW, cwd=THERE)]                            # one of a terminal, in the first account
        await read(rig)
        return first["ok"], drawn(rig), rig.adapters.record
    ok, rows, store = asyncio.run(case())
    assert ok is False and rows == [its(NEW)]                                # said so; then listed, and own
    assert list(store.of(OTHER).record.entries) == [sid(A)] and store.record.entries == {}  # in its own file
