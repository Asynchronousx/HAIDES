"""What nothing brings back is asked about before it goes (`usecases/thrown_away`), in the real wiring over the fakes:
words that wait in a session's terminal, typed and not sent, and a program at work in a shell beside it. Every expected
word is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case an act

from ade.usecases.commands.table import PAGE_CALLER                          # who asks: a page's person
from ade.usecases.unsent import Unsent                                       # what is known of the words
from tests.usecases.accounts_rig import NAME, lists, mine, rig_of, started   # an account the person added
from tests.usecases.accounts_rig import KEPT                                 # as its file keeps it
from tests.usecases.apart_rig import ApartRig, Window, do                    # a session in its own window
from tests.usecases.shell_rig import KEYS                                    # background rows
from tests.usecases.test_lead_acts import L, play                            # a session that leads the others
from tests.usecases.tab_shell_rig import TabShellRig                         # the drawer's shells and the tab's
from tests.usecases.two_rig import A, B, drawn, there                        # two short ids; a page's rows

FIRST, NAMES = KEYS[0], [f"made-up text {key}" for key in KEYS]              # a row; what the rig calls each
SHELL = f"a program still runs in the shell of {NAMES[0]}"
WORDS = f"{NAMES[0]} has words in its terminal that were not sent"


@pytest.fixture
def waiting(monkeypatch):
    """The keys of the sessions in whose terminal words wait: a test's word for what `Unsent` finds out."""
    keys = set()

    async def waits(_self, row):
        """As the test says."""
        return row.key in keys
    monkeypatch.setattr(Unsent, "waits", waits)
    monkeypatch.setattr(Unsent, "over", lambda _self, key: keys.discard(key))
    return keys


async def asked(rig, name: str, caller=PAGE_CALLER, **args) -> str:
    """The command's refusal, "" when it was done."""
    answer = await rig.table.call(name, args, caller)
    return "" if answer["ok"] else answer["error"]


async def with_shells(root, *, drawer: bool = True) -> TabShellRig:
    """Three rows; beside the first a shell of the drawer, or the Shell tab's, a program at work in it."""
    rig = TabShellRig(root)
    await (rig.shown if drawer else rig.tab_shown)(FIRST)
    rig.shell_ptys()[-1].works = True
    return rig


@pytest.mark.parametrize("drawer", (True, False), ids=("drawer", "tab"))
def test_a_hide_that_ends_a_program_in_a_shell_asks_first_and_goes_the_second_time(tmp_path, waiting, drawer):
    # Catches: a build, or an editor with a text not saved, ended by two presses of `d` with no word before.
    async def case():
        rig = await with_shells(tmp_path, drawer=drawer)
        first = await asked(rig, "hide", session=FIRST)
        there_still = rig.row(FIRST) is not None and not rig.shell_ptys()[-1].closed
        again = await asked(rig, "hide", session=FIRST)
        return first, there_still, again, [row["key"] for row in rig.hub.state()["rows"]], rig.shell_ptys()[-1].closed
    first, there_still, again, rows, closed = asyncio.run(case())
    assert first == f"{SHELL}: end it there first, or hide it again to let go of it" and there_still
    assert again == "" and FIRST not in rows and closed


def test_a_shell_at_its_prompt_asks_nothing(tmp_path, waiting):
    # Catches: a question at each hide of a session that has a shell open.
    async def case():
        rig = await with_shells(tmp_path)
        rig.shell_ptys()[-1].works = False
        return await asked(rig, "hide", session=FIRST), rig.shell_ptys()[-1].closed
    assert asyncio.run(case()) == ("", True)


@pytest.mark.parametrize("act,again", (("hide", "hide it"), ("stop", "stop it"), ("restart", "restart it"),
                                       ("delete", "delete it")), ids=str)
def test_words_that_were_not_sent_are_asked_about_by_every_act_that_ends_the_program(tmp_path, waiting, act, again):
    # Catches: a sentence typed and thrown away by a stop, a restart or a hide, unsaid; a question about the shells by
    # an act that leaves them.
    async def case():
        rig = await with_shells(tmp_path)
        waiting.add(FIRST)
        first = await asked(rig, act, session=FIRST)
        if act == "delete":                                                  # its CLI deletes it, and lists it no more
            rig.cli.outcomes["remove"], rig.cli.entries = (0, "", ""), rig.cli.entries[1:]
        return first, await asked(rig, act, session=FIRST), set(waiting)
    first, second, left = asyncio.run(case())
    said = (f"{WORDS}, and a program still runs in its shell: send or copy the words and end the program first"
            if act in ("hide", "delete") else f"{WORDS}: send or copy them first")  # the others leave the shells
    assert first == f"{said}, or {again} again to let go of it"
    assert second == "" and not left


def test_the_word_for_it_lasts_half_a_minute_and_holds_for_what_was_said(tmp_path, waiting):
    # Catches: a hide an hour later that goes unasked; one act's word taken for another's.
    async def case():
        rig = await with_shells(tmp_path)
        said = [await asked(rig, "hide", session=FIRST)]
        await rig.clock.advance(31)
        said.append(await asked(rig, "hide", session=FIRST))                 # long ago
        waiting.add(FIRST)
        said.append(await asked(rig, "hide", session=FIRST))                 # there is more to lose now
        said.append(await asked(rig, "stop", session=FIRST))                 # another act
        return said
    said = asyncio.run(case())
    assert all(said), said


def test_a_press_made_while_the_line_is_still_looked_at_is_no_answer(tmp_path, waiting, monkeypatch):
    # Catches: `d` `d` pressed once more because nothing seemed to happen, taken for the answer to words that were not
    # shown yet: the look takes a second or two.
    async def case():
        rig, known, seen = await with_shells(tmp_path), Unsent.waits, asyncio.Event()
        waiting.add(FIRST)

        async def slowly(self, row):
            """Known once the terminal has drawn."""
            await seen.wait()
            return await known(self, row)
        monkeypatch.setattr(Unsent, "waits", slowly)
        pressed = [asyncio.create_task(asked(rig, "stop", session=FIRST)) for _ in range(2)]
        await asyncio.sleep(0)
        await rig.clock.advance(1.5)
        seen.set()
        return [await one for one in pressed], await asked(rig, "stop", session=FIRST)
    early, after = asyncio.run(case())
    assert all("were not sent" in said for said in early) and after == ""


def test_another_session_never_throws_away_what_is_the_person_s(tmp_path, waiting):
    # Catches: an agent that asks twice, as it does with any refusal, and ends its person's program or words.
    async def scene(rig, who):
        shells = {A}
        rig.backend.shells.at_work = lambda key: key in shells               # one beside that session
        said = [await asked(rig, "hide", who[L], session=A) for _ in range(3)]
        shells.clear(), waiting.add(A)
        said += [await asked(rig, "stop", who[L], session=A) for _ in range(3)]
        return said, A in drawn(rig)
    said, there_still = play(tmp_path, scene)
    theirs, name = ": that is the person's, who can do this in the window", f"made-up text {A}"
    assert said == [f"a program still runs in the shell of {name}{theirs}"] * 3 \
        + [f"{name} has words in its terminal that were not sent{theirs}"] * 3 and there_still


def test_hiding_all_asks_once_for_all_of_them(tmp_path, waiting):
    # Catches: words of three sessions gone with one press of «hide all», or a question for each.
    async def case():
        rig = await with_shells(tmp_path)
        waiting.update(KEYS[1:3])
        first = await asked(rig, "hide-all")
        kept = len(rig.hub.state()["rows"])
        return first, kept, await asked(rig, "hide-all"), rig.hub.state()["rows"]
    first, kept, second, rows = asyncio.run(case())
    words = f"{NAMES[2]} and {NAMES[1]} have words in their terminals that were not sent"
    assert first.startswith(f"{words}, and {SHELL}: ")
    assert first.endswith(", or hide all again to let go of it") and kept == 3
    assert second == "" and rows == []


def test_forgetting_an_account_asks_about_the_shells_beside_its_sessions(tmp_path, waiting):
    # Catches: a program in a shell ended by an act on an account, whose question names the sessions alone.
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=lists(there(B))))
        shells = {mine(B)}
        rig.backend.shells.at_work = lambda key: key in shells               # one beside that session
        first = await asked(rig, "account-forget", source=NAME)
        kept = drawn(rig)
        return first, kept, await asked(rig, "account-forget", source=NAME), drawn(rig)
    first, kept, second, rows = asyncio.run(case())
    assert "a program still runs in the shell of" in first and "or forget the account again to let go of it" in first
    assert mine(B) in kept and second == "" and rows == [A]


def test_a_window_of_its_own_that_is_closed_over_such_words_gives_its_session_back(tmp_path, waiting):
    # Catches: words thrown away by the desktop's own button, which can ask nothing any more.
    async def case():
        rig = await ApartRig(tmp_path).begin()                               # A and B run
        await do(rig, "out", session=A)
        window = Window(rig, A)
        await rig.clock.advance(1)
        waiting.add(A)
        rig.parent.put_away(A)
        await window.shut()
        await rig.settle()
        await rig.clock.advance(1)
        return sorted(row["key"] for row in rig.hub.state()["rows"]), rig.parent.apart, await do(rig, "history")
    assert asyncio.run(case()) == (sorted((A, B)), [], [])
