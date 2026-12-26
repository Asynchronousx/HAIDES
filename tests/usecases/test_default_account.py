"""The default account (`account-default`, `usecases/last_starts`): New session, and every start of the person's that names
none, runs on it in every folder. On the rig: the real wiring over the fakes. Would catch: a default that a folder's own
account wins over, that a session's own start takes, that goes with a sign-out or stays with an account that left, or
one that the next start of the app does not know."""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a row

from ade.model.source import PROGRAM, Check, Verdict                         # its program is gone
from ade.model.starts import Starts, parsed, stored                          # the file
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who starts
from tests.usecases.accounts_rig import ID, KEPT, NAME, OUT, add, denied, done, it, rig_of, started  # an account
from tests.usecases.test_last_starts import HERE, NOTES, STORED, THERE, says, two  # folders; what New session begins with
from tests.usecases.two_rig import A                                         # a session

SCRIPT = Caller(Via.CONTROL, None, "a script")                               # the person's own terminal
SESSION = Caller(Via.CONTROL, "a session", "a session")                      # any other caller
GONE = Check(Verdict("absent", "made-up line", "made-up title", (), lacks=PROGRAM))  # not on this computer


def told(rig) -> list:
    """The accounts a page draws as the default one."""
    return [one["id"] for one in rig.hub.state()["sources"] if one.get("default")]


def test_it_is_what_every_folder_begins_with_until_it_is_taken_back(tmp_path):
    """A known folder, a new one, a list narrowed to another account; what the person picks counts for that start. Kept
    in the file, told to the pages; taken back, each folder has its own again."""
    async def case():
        rig = await two(tmp_path, stored=STORED)                             # `HERE` was last used on `work`
        before = [await says(rig, HERE), await says(rig, NOTES), told(rig)]
        answer = await done(rig, "account-default")                          # the one the app runs on
        now = [await says(rig, HERE), await says(rig, NOTES), await says(rig, NOTES, narrowed=NAME),
               await says(rig, HERE, source=NAME), told(rig)]
        file = rig.adapters.starts.starts
        await done(rig, "account-default", source=NAME); moved = await says(rig, THERE), told(rig)
        other = await done(rig, "account-default", on=False)                 # not the one that is: nothing changes
        back = await done(rig, "account-default", source=NAME, on=False)
        return before, answer, now, file, moved, other, back, [await says(rig, HERE), told(rig)], rig.adapters.starts.starts
    before, answer, now, file, moved, other, back, after, last = asyncio.run(case())
    assert before == [(ID, False), (ID, True), []] == [*after[:1], (ID, True), after[1]]
    assert answer == {"default": ""} and now == [("", False), ("", False), ("", False), (ID, False), [""]]
    assert file == Starts(STORED.folders, STORED.accounts, "") and last == STORED  # the rest untouched
    assert moved == ((ID, False), [ID]) and other == {"default": ID} and back == {"default": None}


@pytest.mark.parametrize("what", ["signed out", "gone", "forgotten"])
def test_an_account_that_cannot_start_now(tmp_path, what):
    """Signed out it stays chosen. Its program gone, it is as if there were none, until it is back. Forgotten, nobody
    is chosen, in the file too."""
    async def case():
        rig = await two(tmp_path)
        await done(rig, "account-default", source=NAME)
        if what == "forgotten":
            await done(rig, "account-forget", source=NAME); await add(rig)
        else:
            it(rig).checked = Check(OUT) if what == "signed out" else GONE
            rig.backend.accounts.again(ID); await rig.settle()
        return (await says(rig, NOTES))[0], told(rig), rig.adapters.starts.starts.default, rig.backend.last_starts.default()
    source, page, file, key = asyncio.run(case())
    assert source == (ID if what == "signed out" else "")
    assert (page, file) == (([], None) if what == "forgotten" else ([ID], ID))
    assert key == (f"{ID}/" if what == "signed out" else "")


@pytest.mark.parametrize("caller, runs", [(PAGE_CALLER, ID), (SCRIPT, ID)])
def test_a_start_that_names_none_runs_on_it(tmp_path, caller, runs):
    """The person's, from the window and from a terminal; one that names the first account runs there."""
    async def case(**named):
        rig = await two(tmp_path / str(len(named)))
        await done(rig, "account-default", source=NAME)
        asked = []
        for name, source in (("", rig.backend.sources.default), (ID, it(rig))):
            write = source.start_line
            source.start_line = lambda start, name=name, write=write: (asked.append(name), write(start))[1]
        ask = asyncio.ensure_future(rig.table.call("start", {"folder": NOTES, **named}, caller))
        await rig.settle()
        if rig.pty is not None and not ask.done(): rig.pty.end(1)
        for _ in range(8): await rig.settle(), await rig.clock.advance(1)    # a script's: it lists no session, no matter
        await ask
        return asked
    for n in (0, 1): (tmp_path / str(n)).mkdir()
    assert asyncio.run(case()) == [runs] and asyncio.run(case(source="")) == [""]


def test_a_session_that_starts_another_keeps_its_own_rule():
    """The default is for the person's starts."""
    from ade.usecases.commands.run import _whose

    class Deps:
        """A backend where the default account is another one."""
        class last_starts:
            """Its choice."""
            default = staticmethod(lambda: f"{ID}/")
    assert _whose(Deps, None, SESSION) == "" and _whose(Deps, None, SCRIPT) == f"{ID}/"


def test_the_next_start_of_the_app_knows_it_and_only_the_person_chooses(tmp_path):
    """Told to the first page there is. A script and a session are refused; so is a choice among one account, and one the
    disk does not take, with nothing changed."""
    async def case():
        rig = await two(tmp_path, stored=Starts(default=ID))
        first = told(rig)
        others = [(await rig.table.call("account-default", {}, caller))["ok"] for caller in (SCRIPT, SESSION)]
        rig.adapters.starts.unwritable = OSError(28, "made up")
        refused = await denied(rig, "account-default"), told(rig), await says(rig, NOTES)
        (tmp_path / "one").mkdir()
        alone = await started(rig_of(tmp_path / "one", A))
        return first, others, refused, await denied(alone, "account-default"), alone.adapters.starts.reads
    first, others, refused, alone, reads = asyncio.run(case())
    assert first == [ID] and others == [False, False]
    assert "cannot be written" in refused[0] and refused[1:] == ([ID], (ID, False))
    assert "one account" in alone and reads == 0


def test_a_second_account_brings_the_default_back(tmp_path):
    """Kept from a day with two; with one alone nothing was read, and the page is told once another one is added."""
    async def case():
        rig = rig_of(tmp_path, A); rig.adapters.starts.starts = Starts(default="")
        await started(rig)
        before = told(rig), rig.adapters.starts.reads
        await add(rig)
        return before, told(rig)
    assert asyncio.run(case()) == (([], 0), [""])


def test_the_file_of_a_version_before_it_and_after(tmp_path):
    """No word where nobody chose; one that is no id is a damaged file."""
    assert "default" not in stored(STORED) and parsed(stored(STORED)) == STORED
    chosen = Starts(STORED.folders, STORED.accounts, ID)
    assert parsed(stored(chosen)) == chosen and chosen.after(HERE, "", None).default == ID
    with pytest.raises(ValueError):
        parsed({**stored(STORED), "default": "Not An Id"})
