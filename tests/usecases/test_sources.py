"""Every act on a session, its pane and its resume go to the CLI and the account the session runs on, under the key that
source gave it, and to no other. Would catch: a stop sent to another account's session of the same short id (a session
lost), a pane opened with another account's variables, a CLI asked for what it does not do.

Two sources here: Claude Code over its fake, and one with no CLI behind it (`tests/fakes/source`). Each lists a session
of the same short id.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a source under another name

import pytest                                                                # one case an act

from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.source import (BACKGROUND, DELETE, LINE, LOGS, RESTART, STOP, Capabilities, SourceGone,  # one offers
                              full_row, own_row)                             # a row's key, here and there
from ade.model.view import select                                            # a row selected
from ade.usecases.commands.table import _domain, actionable, offered         # a refusal; a command's two checks
from ade.usecases.sources import Sources                                     # under test
from tests.fakes.source import UNTRUSTED, FakeConversations, FakeSource      # the second source, and histories
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

OTHER, A = "made-up", "0000000a"                                             # its id; the short id both use
HERE, THERE = "/home/user/project-1", "/home/user/project-2"                 # the folder of each one's session
OWN = {"MADE_UP_HOME": "/second"}                                            # the second source's variables
ALL = Capabilities(LINE, resume=(BACKGROUND,), acts=frozenset({STOP, RESTART, DELETE, LOGS}), trust=True)
ROW = full_row(OTHER, row_from_entry(entry(A, cwd=THERE)))                   # its session, as the app holds it


async def two(tmp_path, can: Capabilities = ALL) -> "tuple[Rig, FakeSource]":
    """The backend with a second source that lists its own session `A`; Claude Code's list read once, a page open."""
    rig, other = Rig(tmp_path, [entry(A, cwd=HERE)]), FakeSource(OTHER, can, env=OWN)  # one session each
    other.rows = (own_row(ROW),)                                             # under its own key
    rig.backend.sources.add(other)                                           # beside the default one
    rig.settings.load()                                                      # the dark palette
    rig.join()                                                               # a page shows the pane
    await rig.sessions.poll_once()                                           # Claude Code's session
    return rig, other


def ran(rig) -> "list[tuple]":
    """What `claude` was run with, the list's reads left out."""
    return [line.argv[1:] for line in rig.cli.lines if line.argv[1] != "agents"]  # after the program's name


def test_a_key_names_its_source():
    """Every key of today is the default's; another's carries its id; one of a source that is gone is refused."""
    first, second = FakeSource(""), FakeSource(OTHER)                        # the default; another
    sources = Sources({"": first, OTHER: second})                            # as the launcher holds them
    assert [sources.of(key) for key in ("", A, "pid:5151", "sid:00000000-0000-4000-8000-0000000000b1")] == [first] * 4
    assert sources.of(ROW.key) is second and (own_row(ROW).key, ROW.key) == (A, f"{OTHER}/{A}")  # there, and here
    with pytest.raises(SourceGone) as gone:                                  # its account was forgotten
        sources.of("forgotten/1")
    assert _domain(gone.value) and "forgotten/1" in str(gone.value)          # a refusal in words, not a bug
    with pytest.raises((LookupError, ValueError), match="^forgotten: the CLI or the account it runs on is not there"):
        sources.of("forgotten/")                                             # named with no session in it
    with pytest.raises(ValueError):                                          # its rows would be read as the other's
        sources.add(FakeSource(OTHER))
    assert sources.own_folders() == ()                                       # neither keeps a history
    for id, folder in (("a", "/one"), ("b", "/two")):                        # two that do
        sources.add(FakeSource(id, conversations=FakeConversations(folder)))   # each in its account's folder
    assert sources.own_folders() == ("/one/history", "/two/history")         # never a checkout to offer


def test_a_source_is_named_by_its_id_its_account_or_its_label_and_is_the_default_unnamed():
    """What a caller types, whatever the case: an id before a name; one of none lists those there are."""
    first, second, third = FakeSource(""), FakeSource("claude@work"), FakeSource("work")  # an id that is a name too
    second.source = replace(second.source, account="Work", label="Claude Code (Work)")
    sources = Sources({"": first, "claude@work": second, "work": third})
    assert [sources.named(name) for name in (None, "", "claude@WORK", "WORK", "claude code (work)")] == [
        "", "", "claude@work/", "work/", "claude@work/"]                     # what `of` takes
    with pytest.raises(SourceGone) as gone:
        sources.named("home")
    assert str(gone.value) == "no account or CLI is called home: there are Made-up CLI, Work, work"


def test_a_source_that_leaves_is_named_by_nobody_and_said_to_who_listens():
    """Its keys are refused from then on, the others' are not; the default one never leaves."""
    first, second, told = FakeSource(""), FakeSource(OTHER), []
    sources = Sources({"": first, OTHER: second})
    sources.on_added(lambda source: told.append(("in", source.source.id)))
    sources.on_removed(lambda source: told.append(("out", source.source.id)))
    sources.remove(OTHER)
    assert sources.all() == (first,) and told == [("out", OTHER)] and sources.of(A) is first
    for ask in (lambda: sources.of(ROW.key), lambda: sources.remove(OTHER)):  # gone, and gone twice
        with pytest.raises(SourceGone, match=f"^{OTHER}"):
            ask()
    with pytest.raises(ValueError, match="is the default one: it cannot be left out"):
        sources.remove("")
    sources.add(second)                                                      # and back
    assert sources.of(ROW.key) is second and told[-1] == ("in", OTHER) and len(told) == 2  # each said once


@pytest.mark.parametrize("verb, use, words", [(STOP, "stop", ("stop", A)), (RESTART, "restart", ("respawn", A)),
                                              (DELETE, "delete", ("rm", A))])
def test_an_act_reaches_the_session_it_was_asked_for(tmp_path, verb, use, words):
    """The same short id in both: the other source's session first, then Claude Code's; each reached once."""
    async def case():
        rig, other = await two(tmp_path)
        await getattr(rig.lifecycle, use)(ROW)                               # the second source's
        before = list(ran(rig))                                              # what reached Claude Code by then
        await getattr(rig.lifecycle, use)(rig.row(A))                        # Claude Code's
        return before, ran(rig), other.acts
    before, after, acts = asyncio.run(case())
    assert (before, after, acts) == ([], [words], [(verb, A)])               # under its own key


def test_the_pane_runs_the_line_of_the_rows_source_with_its_variables(tmp_path):
    """A click on the other source's session, then on Claude Code's of the same short id."""
    async def case():
        rig, _other = await two(tmp_path)
        rig.hub.apply(lambda view: select(view, ROW.key))                    # its row
        await rig.terminal.attach_now(ROW)                                   # a click
        there = rig.pty.opened                                               # what the pane ran
        assert rig.hub.state()["terminal"]["session"] == ROW.key             # by the key it has here
        rig.hub.apply(lambda view: select(view, A))                          # the other row
        await rig.terminal.attach_now(rig.row(A))
        return there, rig.pty.opened
    there, here = asyncio.run(case())
    assert (there.argv, there.cwd, dict(there.env)) == ((OTHER, "open", A), THERE, OWN)  # its line, folder, variables
    assert here.argv == ("claude", "attach", A) and "MADE_UP_HOME" not in here.env  # nothing of the other's


def test_a_resume_is_run_and_judged_by_the_source_of_its_row(tmp_path):
    """A refusal in one CLI's words means nothing in another's."""
    async def case():
        rig, other = await two(tmp_path)
        other.outcomes["run"] = (1, "", UNTRUSTED)                           # it refuses the folder
        result = await rig.lifecycle.resume("made-up-conversation", THERE, None, ROW.key)  # a wake of its row
        return rig, other, result
    rig, other, result = asyncio.run(case())
    assert [line.argv for line in other.lines] == [(OTHER, "resume", "made-up-conversation")] and ran(rig) == []
    assert rig.lifecycle.untrusted(result, ROW.key) and not rig.lifecycle.untrusted(result)  # its own words alone


def test_what_a_cli_does_not_offer_is_refused_in_words_and_never_asked(tmp_path):
    """A CLI that opens its sessions and does nothing else: each act named, with the CLI's own name."""
    rig, other = asyncio.run(two(tmp_path, Capabilities(LINE)))              # no act, no bring
    sources = rig.backend.sources
    for what in (STOP, LOGS, "bring"):                                       # two acts, and the one that ends a process
        with pytest.raises(ValueError) as said:
            offered(ROW, what, sources)
        assert str(said.value).startswith(f"made-up text {A} runs with Made-up CLI, which ")
        assert offered(rig.row(A), what, sources) is rig.row(A)              # Claude Code offers them all
    with pytest.raises(ValueError):                                          # what a command asks first
        actionable(ROW, STOP, sources)
    assert other.acts == [] and actionable(rig.row(A), STOP, sources) is rig.row(A)  # nothing was asked of it
    with pytest.raises(AttributeError):                                      # a slip in a name is not a silent no
        ALL.offers("brings")
