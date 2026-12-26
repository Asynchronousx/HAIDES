"""One more account beside the default one (`usecases/accounts`): added, listed, found again at the next start, refused.
On the rig: the real wiring over the fakes. Would catch: an account added twice, one kept in another's folder, a folder
made for an account that is then refused, an account gone after a restart, a start held up by one, or an address told.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # another number, another line

import pytest                                                                # one case a refusal

from ade import launcher                                                     # the start and the end
from ade.model.account import AccountView                                    # what an account answers
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.record import Record                                          # what an earlier account left
from ade.model.source import Check                                           # nothing wrong
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.model.driving import PtyKind                                        # the login's view
from ade.usecases.commands.table import Caller, Via                          # an outside caller
from tests.fakes.accounts import SIGNED_IN                                   # who is signed in
from tests.usecases.accounts_rig import (DEFAULTS, ID, KEPT, NAME, OUT, PLACE, accounts_of, add, denied, done, it,
                                         left, lists, logged, mine, rig_of, signed_out, started)  # the accounts here
from tests.usecases.rig import Rig                                           # a backend with no list of accounts
from tests.usecases.test_readiness import scripted                           # a CLI that is not there
from tests.usecases.two_rig import A, B, drawn, there                        # two short ids; a page's rows

SCRIPT = Caller(Via.CONTROL, "made-up caller")                               # a script, or another session
STATE = {"source": ID, "name": NAME, "cli": "claude", "folder": PLACE, "problem": None,
         "unnamed": "Claude Code 2"}  # as `accounts` lists it
FIRST = {"source": "", "name": "Claude Code", "cli": "claude", "folder": DEFAULTS, "problem": None}
FAILED = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", "made-up words"))  # of a list
UNSAID = AccountView("unknown", None, None, None)                            # whether anybody is signed in
ONE_MORE = {"cli": "claude", "label": "Claude Code", "program": "claude", "found": True, "added": True, "several": True,
            "called": "Claude Code 2"}


def test_an_added_account_joins_the_list_and_is_kept(tmp_path):
    """Its folder made, its sessions beside the default one's, itself in the file; never who is signed in to it."""
    async def case():
        rig = await started(rig_of(tmp_path, A, work=lists(there(A), there(B))))
        before = [one["id"] for one in rig.hub.state()["sources"]], await accounts_of(rig)
        answer = await add(rig, f"  {NAME} ", f"{PLACE}/")                   # as a person types them
        listed = await rig.table.call("accounts", {}, SCRIPT)                # anybody may ask
        return rig, before, answer, listed
    rig, before, answer, listed = asyncio.run(case())
    assert before == ([""], [FIRST]) and answer == {**STATE, "made": True, "signed_in": True}
    assert listed == {"ok": True, "result": {"accounts": [FIRST, STATE],
        "addable": [{**ONE_MORE, "called": "Claude Code 3"}], "unusable": []}}
    assert drawn(rig) == [mine(B), A, mine(A)]
    store = rig.adapters.added
    assert store.made == [PLACE] and store.writes == [(KEPT,)]               # once, whole
    assert [(one["id"], one["label"]) for one in rig.hub.state()["sources"]] == [
        ("", "Claude Code"), (ID, "Claude Code (work)")]                     # what a page is told
    assert [(one["cli"], one["account"], one.get("name")) for one in rig.hub.state()["sources"]] == [
        ("claude", "", "Claude Code"), ("claude", NAME, None)]               # one CLI, said once; two accounts
    assert logged(rig, "account.added") == [{"name": NAME}]                  # by name alone
    assert SIGNED_IN.who not in f"{answer}{listed}{rig.hub.state()}{rig.log.events}"  # its address, nowhere


def test_the_next_start_has_every_account_and_makes_nothing(tmp_path):
    """Its record is read before its list, its sessions are there with the default one's, and no command was given."""
    async def case():
        first = await started(rig_of(tmp_path / "1", A, work=lists(there(B))))
        await add(first)
        await done(first, "hide", session=mine(B))                           # kept in its own record
        await launcher.stop(first.backend)
        again = rig_of(tmp_path / "2", A, sources=first.adapters.added.sources, record=first.adapters.record,
                       work=lists(there(A), there(B)))
        await started(again)
        return again, await accounts_of(again)
    rig, listed = asyncio.run(case())
    assert drawn(rig) == [A, mine(A)] and listed == [FIRST, STATE]           # what was hidden stays so
    assert (rig.adapters.added.made, rig.adapters.added.writes) == ([], [])  # nothing made, nothing written


def test_a_start_waits_for_no_account(tmp_path):
    """One that does not answer, one whose list fails: the default one's sessions are there, and each is said."""
    words = "Claude Code (home): made-up failure"                            # whose it is, and what it said

    def slow(source):
        source.held = asyncio.Event()                                        # it does not answer

    def broken(source):
        source.error = FAILED                                                # its list fails
    async def case():
        kept = (KEPT, AddedSource("claude@home", "claude", "home", "/home/user/.claude-home"))
        rig = await started(rig_of(tmp_path, A, sources=kept, work=slow, home=broken))
        return rig, await accounts_of(rig)
    rig, listed = asyncio.run(case())
    assert drawn(rig) == [A] and [one["problem"] for one in listed] == [None, None, words]
    assert rig.hub.state()["rows_problem"]["message"] == words               # in the bar as well


def test_a_start_asks_each_account_and_its_end_ends_that(tmp_path):
    """Nobody is signed in to one of the file: said in the bar by the start itself, asked again while it stands, and not
    once more after the stop."""
    async def case():
        checks = []

        def counted(source):
            left(source)
            check = source.check

            async def asked():
                checks.append(1)
                return await check()
            source.check = asked
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=counted))
        first = len(checks), rig.hub.state()["rows_problem"]["message"]
        await rig.clock.advance(30)
        await rig.settle()
        again = len(checks)
        await launcher.stop(rig.backend)
        await rig.clock.advance(90)
        await rig.settle()
        return first, again, len(checks)
    assert asyncio.run(case()) == ((1, OUT.line), 2, 2)


@pytest.mark.parametrize("name, folder, made", [
    ("work", "/home/user/.claude-work", True), ("Two Words", "/home/user/.claude-two-words", True),
    ("Città", "/home/user/.claude-citta", True), ("日本", "/home/user/.claude-account", True),
    ("mine", "/home/user/.claude-mine", False),                              # there already
    ("taken", "/home/user/.claude-taken-2", True)])                          # another account's
def test_a_folder_nobody_named_is_one_beside_the_usual_account(tmp_path, name, folder, made):
    """As Claude Code's own page on several accounts names it, in letters and digits whatever the name is; one that is
    there is taken as it is, one of another account is left to it."""
    # Catches: a person asked for a path; two accounts in one folder; a folder made in the usual account's own.
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.adapters.accounts.current = "/elsewhere/claude"                  # where the app's own is, set by hand
        rig.adapters.added.folders.add("/home/user/.claude-mine")
        await add(rig, "other", "/home/user/.claude-taken")
        return rig, await done(rig, "account-add", name=name)
    rig, answer = asyncio.run(case())
    assert (answer["folder"], answer["made"], answer["name"]) == (folder, made, name)
    assert rig.adapters.added.sources[-1].home == folder                     # kept so


def test_one_more_of_the_apps_own_cli_is_offered_while_its_program_is_there(tmp_path):
    """`found` as its last check has it."""
    # Catches: a second account of Claude Code offered on a computer that has no Claude Code.
    async def case():
        rig = rig_of(tmp_path, A)
        scripted(rig, "claude-absent")
        await started(rig)
        missing = (await done(rig, "accounts"))["addable"]
        rig.cli.outcomes["version"], rig.cli.list_error = "2.1.332 (Claude Code)", None  # installed meanwhile
        await rig.clock.advance(30); await rig.settle()
        return missing, (await done(rig, "accounts"))["addable"]
    assert asyncio.run(case()) == ([{**ONE_MORE, "found": False}], [ONE_MORE])


@pytest.mark.parametrize("name, folder, says", [
    ("Work", "/home/user/.claude-2", "there is an account called Work already"),
    (ID, "/home/user/.claude-2", f"there is an account called {ID} already"),
    ("a" * 41, "/home/user/.claude-2", "an account's name is at most 40 characters that can be read"),
    ("two", "relative", "the folder of an account is a whole path (~ is not read here): 'relative'"),
    ("two", "~/.claude-2", "the folder of an account is a whole path (~ is not read here): '~/.claude-2'"),
    ("two", DEFAULTS, f"that folder is the account Claude Code already: {DEFAULTS}"),
    ("two", f"{DEFAULTS}/projects", f"that folder is inside the folder of the account Claude Code: {DEFAULTS}"),
    ("two", "/home/user", f"the folder of the account Claude Code is inside that folder: {DEFAULTS}"),
    ("two", PLACE, f"that folder is the account work already: {PLACE}"),
    ("two", "/by-link", f"that folder is the account work already: {PLACE}"),
    ("two", "/a-file", "the folder /a-file cannot be made: a file has that name"),
    ("two", "/not/there", "the folder /not/there cannot be made: No such file or directory")])
def test_what_cannot_be_an_account_is_refused_in_words_and_changes_nothing(tmp_path, name, folder, says):
    """A name that is taken, a folder that is no whole path, is another account's in any way, or cannot be made."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        await add(rig)
        store = rig.adapters.added
        store.links["/by-link"] = PLACE                                      # another name of the first one's folder
        store.files.add("/a-file"), store.absent.add("/not/there")           # what the disk refuses
        said = await denied(rig, "account-add", name=name, folder=folder)
        return rig, said, await accounts_of(rig)
    rig, said, listed = asyncio.run(case())
    assert said == says and listed == [FIRST, STATE]                         # in words; the list as it was
    assert rig.adapters.added.made == [PLACE] and len(rig.adapters.added.writes) == 1  # nothing on the disk
    assert logged(rig, "command.error") == []                                # a refusal, no fault


def test_a_list_that_cannot_be_written_adds_nothing_and_forgets_nothing(tmp_path):
    """Said in the system's words; what was there goes on."""
    async def case():
        rig = await started(rig_of(tmp_path, A, work=lists(there(B))))
        await add(rig)
        rig.adapters.added.unwritable = "No space left on device"
        said = [await denied(rig, "account-add", name="two", folder="/home/user/.claude-2"),
                await denied(rig, "account-forget", source=NAME)]
        return rig, said, await accounts_of(rig)
    rig, said, listed = asyncio.run(case())
    assert said == ["the list of accounts cannot be written: No space left on device; it is as it was"] * 2
    assert listed == [FIRST, STATE] and drawn(rig) == [mine(B), A] and "two" not in rig.adapters.accounts.made


def test_two_of_one_name_never_pass_together(tmp_path):
    """Two pages, one press each: one account, one refusal."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        real = rig.adapters.added.real

        async def slow(folders):
            await asyncio.sleep(0)                                           # the disk: the other press runs meanwhile
            return await real(folders)
        rig.adapters.added.real = slow
        both = await asyncio.gather(*(rig.table.call("account-add", {"name": NAME, "folder": folder}, Caller(Via.PAGE))
                                      for folder in (PLACE, "/home/user/.claude-2")))
        return rig, both
    rig, both = asyncio.run(case())
    assert [one["ok"] for one in both] == [True, False] and rig.adapters.added.sources == (KEPT,)


def test_an_id_is_never_given_to_the_folder_of_other_sessions(tmp_path):
    """What an earlier account of that name kept is its own folder's: another folder gets another id."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.adapters.record.of(ID).record = Record("/home/user/.claude-old", {})  # of an account forgotten since

        async def refuse(stamp):
            raise OSError(13, "Permission denied")                           # there, and nobody can say whose
        rig.adapters.record.of("claude@home").read = refuse
        names = {NAME: PLACE, "work 2": "/home/user/.claude-3", "home": "/home/user/.claude-home"}
        return [(await add(rig, name, folder))["source"] for name, folder in names.items()]
    assert asyncio.run(case()) == [f"{ID}-2", f"{ID}-2-2", "claude@home-2"]  # each the plainest that is free


def test_a_list_that_cannot_be_read_is_put_aside_or_never_written_over(tmp_path):
    """Damaged: said in the log, none joins, one can be added. Not even put aside: nothing is written over it."""
    async def case():
        damaged, stuck = rig_of(tmp_path / "1", A), rig_of(tmp_path / "2", A)
        damaged.adapters.added.unreadable = "made-up damage"
        await started(damaged), await add(damaged)

        async def refuse(stamp):
            raise OSError(13, "Permission denied")                           # the rename, refused
        stuck.adapters.added.read = refuse
        await started(stuck)
        said = await denied(stuck, "account-add", name=NAME, folder=PLACE)
        also = await denied(stuck, "account-forget", source=NAME)
        return damaged, stuck, (said, also), [await accounts_of(rig) for rig in (damaged, stuck)]
    damaged, stuck, (said, also), (mended, listed) = asyncio.run(case())
    assert "made-up damage" in logged(damaged, "sources.unreadable")[0]["error"]
    assert damaged.adapters.added.sources == (KEPT,) and mended[1] == STATE  # a list of its own again
    assert mended[0]["note"].startswith("the list of accounts could not be read, and was put aside: sources.json.unr")
    assert said == also == "the list of accounts cannot be read, nor put aside: [Errno 13] Permission denied"
    assert stuck.adapters.added.writes == stuck.adapters.added.made == []    # nothing on the disk
    assert listed == [{**FIRST, "note": said}] and drawn(stuck) == [A]       # the default one goes on


def test_an_account_this_start_cannot_use_is_kept_and_said(tmp_path):
    """Of a CLI it knows nothing of, or the very folder the app runs on now: none joins, no line of the file is lost."""
    odd = AddedSource("other@x", "other", "x", "/x", number=1)               # a later version's
    same = AddedSource("claude@me", "claude", "me", DEFAULTS, number=2)      # the app was started on it
    none = AddedSource("claude@none", "claude", "none", None, number=3)      # no folder to run it with
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(odd, same, none)))
        listed = await accounts_of(rig)
        await add(rig)                                                       # the file is written whole
        kept = rig.adapters.added.sources
        assert "called ME already" in await denied(rig, "account-add", name="ME", folder="/home/user/.claude-x")
        left = await done(rig, "account-forget", source="ME")                # by its name, whatever the case
        return rig, listed, kept, left, rig.adapters.added.sources, await add(rig, "me", "/home/user/.claude-me")
    rig, listed, kept, left, after, mended = asyncio.run(case())
    assert [(one["name"], one["problem"]) for one in listed] == [
        ("Claude Code", None), ("x", "no file describes a coding CLI called other; those described: none"),
        ("me", "its folder is the one the app already runs on here: its sessions are in the list as that one's"),
        ("none", "made-up: a folder is needed")]
    assert kept == (odd, same, none, replace(KEPT, number=4)) and after == (odd, none, kept[3])    # in order
    assert (mended["source"], mended["problem"]) == ("claude@me", None)      # nothing is said of the one before it
    assert [one["name"] for one in left] == ["Claude Code", "x", "none", NAME] and drawn(rig) == [A]
    assert [fields["name"] for fields in logged(rig, "sources.unused")] == ["x", "me", "none"]  # once each


def test_an_account_nobody_is_signed_in_to_is_said_until_somebody_is(tmp_path):
    """The answer says it, the bar says it by its name; a login that ends asks at once, and so does the clock."""
    async def case():
        rig = await started(rig_of(tmp_path, A, work=left, home=signed_out))
        answers = [await add(rig), await add(rig, "home", "/home/user/.claude-home")]
        said = [rig.hub.state()["rows_problem"]]                             # in the bar
        it(rig).checked = Check()                                            # somebody signed in
        rig.backend.accounts._view_ended(PtyKind.LOGIN)                      # in the pane
        await rig.settle()
        listed = await accounts_of(rig)
        it(rig, "home").checked = Check()                                    # or in a terminal
        await rig.clock.advance(30)                                          # asked again
        await rig.settle()
        return answers, [*said, rig.hub.state()["rows_problem"]], listed, logged(rig, "claude.verdict")
    answers, said, listed, verdicts = asyncio.run(case())
    assert [(one["signed_in"], one["problem"]) for one in answers] == [(False, OUT.line)] * 2
    assert said == [{"kind": "claude", "message": OUT.line, "raw": None}, None]  # then nothing
    assert [one["problem"] for one in listed] == [None, None, OUT.line]      # the other one still
    assert [(one["name"], one["state"]) for one in verdicts] == [
        ("Claude Code (work)", OUT.kind), ("Claude Code (home)", OUT.kind), ("Claude Code (work)", "none"),
        ("Claude Code (home)", "none")]                                      # whose each one is


def test_two_accounts_signed_out_are_one_line_in_the_bar_and_one_alone_says_how(tmp_path):
    """Both have a session in the list: one line counts them, until one of them is signed in to."""
    def other(source):
        signed_out(source)
        source.rows = (there("cccccccc"),)                                      # a session of its own
    async def case():
        rig = await started(rig_of(tmp_path, A, work=left, home=other))
        said = []                                                            # after each step
        for name, folder in (("work", PLACE), ("home", "/home/user/.claude-home")):
            await add(rig, name, folder)                                     # nobody is signed in to it
            said.append(rig.hub.state()["rows_problem"])
        it(rig).checked = Check()                                            # somebody signs in to the first
        await rig.clock.advance(30)                                          # asked again
        await rig.settle()
        return *said, rig.hub.state()["rows_problem"]
    alone = {"kind": "claude", "message": OUT.line, "raw": None}             # what to run
    assert asyncio.run(case()) == (alone, {"kind": "accounts", "message": "2 accounts are signed out", "raw": None}, alone)


def test_an_account_whose_list_fails_is_asked_why(tmp_path):
    """Its login ended while the app runs: the bar says how to sign in, not that a list failed. And an account that does
    not say whether anybody is signed in is answered as one of neither kind."""
    def unsaid(source):
        source.signed_in, source.rows = UNSAID, (there(B),)                  # it has a session in the list
    async def case():
        rig = await started(rig_of(tmp_path, A, work=unsaid))
        answer = await add(rig)
        await rig.clock.advance(30)                                          # long after it was asked
        await rig.settle()
        fine = rig.hub.state()["rows_problem"]
        it(rig).error, it(rig).checked = FAILED, Check(OUT)
        await rig.clock.advance(30)                                          # its next reads fail
        await rig.settle()
        return answer["signed_in"], fine, rig.hub.state()["rows_problem"]["message"]
    assert asyncio.run(case()) == (None, None, OUT.line)


def test_an_account_that_reads_another_folder_is_said_and_never_used(tmp_path):
    """Its answer says which folder; it stays in the list, unused, to be mended or forgotten."""
    words = "Claude Code (work): it reads /other, not that: nothing of it is used"  # as its adapter says it

    def wrong(source):
        async def account():
            raise ValueError(words)                                          # no answer of another account's
        source.account, source.error = account, CliError(words, CliResult(CommandLine(("x",), "/"), 0, "", ""))
    async def case():
        rig = await started(rig_of(tmp_path, A, work=wrong))
        return rig, await add(rig), await accounts_of(rig)
    rig, answer, listed = asyncio.run(case())
    assert (answer["signed_in"], answer["problem"], answer["made"]) == (None, words, True)
    assert "nothing of it is used" in listed[1]["problem"] and rig.adapters.added.sources == (KEPT,)


def test_a_credential_of_the_start_is_said_and_never_shown(tmp_path):
    """The account does not run with it: its name is said wherever the account is, and not for the default one."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.adapters.accounts.signed = ("MADE_UP_KEY",)
        return await add(rig), await accounts_of(rig)
    answer, (first, listed) = asyncio.run(case())
    assert answer["note"] == listed["note"] and answer["note"].startswith("MADE_UP_KEY: set where HAIDES was started")
    assert "note" not in first                                               # it runs as the app was started


def test_a_backend_with_no_list_of_accounts_says_so(tmp_path):
    """Built without the file: the default account alone, listed; one more is refused."""
    async def case():
        rig = Rig(tmp_path)
        rig.backend.accounts._store = None                                   # as a build without it
        await started(rig)
        words = (await denied(rig, "account-add", name=NAME, folder=PLACE),
                 await denied(rig, "account-forget", source=NAME))
        return await done(rig, "accounts"), words
    listed, words = asyncio.run(case())
    assert (listed["accounts"], listed["addable"]) == ([FIRST], [])          # and none is offered
    assert words == ("this backend keeps no account but the one it already runs on",) * 2
