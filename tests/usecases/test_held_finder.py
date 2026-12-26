"""Which session of a CLI's list a terminal shows (`usecases/held_finder`), with made-up lists and a clock that stands.
Would catch: a row that opens another conversation because a list lagged behind, was cut, or two of them were alike.
"""
import asyncio                                                               # each search is a task

from ade.usecases.held_finder import WAITS_S, HeldFinder                     # under test
from tests.fakes.clock import FakeClock                                      # time that a test moves

A, B, C = "aaaaaaaa", "bbbbbbbb", "cccccccc"                                 # three of them


class Rig:
    """A finder over lists that a test writes."""

    def __init__(self, whole: bool = True, **listed: str):
        """`listed`: what the list holds, title by id; `whole`: all of them, and not the latest alone."""
        self.listed, self.asked, self.found, self.clock = dict(listed), 0, [], FakeClock()
        self.finder = HeldFinder(self.look, whole, self.clock, lambda *one: self.found.append(one))
        self.later: "list[dict[str, str] | None]" = []                       # what it holds at the looks to come

    async def look(self) -> "dict[str, str] | None":
        """The list as it is now; None where it cannot be read."""
        self.asked += 1
        self.listed = self.later.pop(0) if self.later else self.listed
        return self.listed

    async def start(self, key: str = "row", new: bool = True, own: "str | None" = None) -> None:
        """A terminal is about to open."""
        await self.finder.before(key, new, own)

    async def told(self, title: str, own: "str | None" = None, seconds: float = sum(WAITS_S) + 1) -> list:
        """It tells a title; what was found once that much time has passed."""
        self.finder.hear("row", title, own)
        await self.passes(seconds)
        return self.found

    async def passes(self, seconds: float) -> None:
        """Time, in steps that let every search go on."""
        for _ in range(int(seconds * 2)):
            await asyncio.sleep(0)
            await self.clock.advance(0.5)
        for _ in range(5):
            await asyncio.sleep(0)


def test_a_new_session_is_the_one_of_its_title_that_was_not_there():
    """An older one with the same words is not it. Two looks agree, and no third is taken."""
    # Catches: yesterday's conversation, opened in the place of today's.
    async def test():
        rig = Rig(aaaaaaaa="mend the bill")
        await rig.start()
        rig.later = [{A: "mend the bill", B: "mend the bill"}]
        assert await rig.told("mend the bill") == [("row", B)] and rig.asked == 1 + 2
    asyncio.run(test())


def test_the_list_may_lag_behind_the_terminal():
    """Its title is not there yet, then it is: that one counts, once it was seen twice."""
    # Catches: «nobody can say» because the first look came a second too early.
    async def test():
        rig = Rig()
        await rig.start()
        rig.later = [{A: "(untitled)"}, {A: "(untitled)"}, {A: "mend the bill"}, {A: "mend the bill"}]
        assert await rig.told("mend the bill") == [("row", A)] and rig.asked == 1 + 4
    asyncio.run(test())


def test_one_look_is_no_answer():
    """Two sessions with one title appear one after the other: at the first look one of them would have been taken."""
    # Catches: two rows, started at the same moment with the same words, that open each other's conversation.
    async def test():
        rig = Rig()
        await rig.start()
        rig.later = [{A: "same"}, {A: "same", B: "same"}, {A: "same", B: "same"}]
        assert await rig.told("same", seconds=1) == [] and await rig.told("same") == [("row", None)]
    asyncio.run(test())


def test_a_list_that_never_settles():
    """It shows one session of that title, then two, then one: nobody can say which, and it is not the one before."""
    # Catches: a row that keeps the id of a conversation its terminal has left.
    async def test():
        rig = Rig(cccccccc="old")
        await rig.start(new=False)
        one, two = {C: "old", A: "t"}, {C: "old", A: "t", B: "t"}
        rig.later = [one, two] * 3
        assert await rig.told("t", C) == [("row", None)] and rig.asked == 1 + len(WAITS_S)
    asyncio.run(test())


def test_a_title_in_no_list_changes_nothing():
    """After the last look the row keeps the id it had, or has none; no look follows."""
    # Catches: a list that cuts long titles, and with it an id that is lost.
    async def test():
        rig = Rig(aaaaaaaa="cut sho…")
        await rig.start(new=False)
        for _ in range(2):                                                   # told with every state
            assert await rig.told("cut short by the list", A) == [("row", A)] and rig.asked == 1 + len(WAITS_S)
        rig.found.clear()
        assert await rig.told("another one", None) == [("row", None)]
    asyncio.run(test())


def test_the_same_title_again_is_not_looked_for_again():
    """A CLI says it with every state; another title starts another search, and the one before is given up."""
    # Catches: a program run for every word of a turn; an answer to a title that is not the terminal's any more.
    async def test():
        rig = Rig(aaaaaaaa="one", bbbbbbbb="two")
        await rig.start(new=False)
        assert await rig.told("one", A) == [("row", A)]
        asked = rig.asked
        assert await rig.told("one", A) == [("row", A)] and rig.asked == asked
        rig.found.clear()
        rig.finder.hear("row", "one more", A)                                # and at once another
        assert await rig.told("two", A) == [("row", B)]
    asyncio.run(test())


def test_a_list_that_cannot_be_read():
    """Before the terminal opened: nobody can say which are new, so no old one is taken for it. Afterwards: as if the
    title were not there."""
    # Catches: a list that failed once, taken for an empty one.
    async def test():
        rig = Rig()
        rig.later = [None]
        await rig.start()
        rig.listed = {A: "mend the bill"}
        assert await rig.told("mend the bill") == [("row", None)]
        rig = Rig(aaaaaaaa="t")
        await rig.start(new=False)
        rig.later = [None] * len(WAITS_S)
        assert await rig.told("t", B) == [("row", B)]
    asyncio.run(test())


def test_after_an_answer_the_person_may_go_to_an_older_one():
    """The session was new; from then on the terminal can show any."""
    # Catches: a row that cannot follow its terminal to a conversation of yesterday.
    async def test():
        rig = Rig(aaaaaaaa="old")
        await rig.start()
        rig.listed = {A: "old", B: "new"}
        assert await rig.told("new") == [("row", B)]
        assert await rig.told("old", B) == [("row", B), ("row", A)]
    asyncio.run(test())


def test_what_has_come_since_the_last_answer_is_the_new_one():
    """The person starts another session in the same terminal, with the words of one that was there by then."""
    # Catches: «nobody can say» for a session that is the only new one of its title.
    async def test():
        rig = Rig()
        await rig.start()
        rig.listed = {A: "one", C: "t"}                                      # another terminal's has come as well
        assert await rig.told("one") == [("row", A)]
        rig.listed = rig.listed | {B: "t"}
        assert await rig.told("t", A) == [("row", A), ("row", B)]
    asyncio.run(test())


def test_what_is_gone_is_not_looked_for():
    """A terminal that has closed, and the end of the app: nothing is found, and nothing is run."""
    # Catches: a search that goes on after the app has written its last file.
    async def test():
        for stop in (lambda rig: rig.finder.forget("row"), lambda rig: rig.finder.close()):
            rig = Rig(aaaaaaaa="t")
            await rig.start(new=False)
            await rig.told("t", A, seconds=1)
            stop(rig)
            asked = rig.asked
            await rig.passes(sum(WAITS_S))
            assert (rig.found, rig.asked) == ([], asked)
    asyncio.run(test())


def test_the_first_title_of_one_opened_by_its_id_is_its_own():
    """Where only the latest sessions are written down, that one may be too old to be among them. Nothing is looked at
    then: no id is wanted."""
    # Catches: a conversation of today, taken for the old one with the same words that a person has just opened.
    async def test():
        rig = Rig(whole=False, bbbbbbbb="mend the bill")
        await rig.start(new=False, own=A)
        assert await rig.told("mend the bill", A) == [] and rig.asked == 0
        rig.listed = {B: "mend the bill", C: "another"}
        assert await rig.told("another", A) == [("row", C)] and rig.asked == 2  # the person has gone on
        rig.finder.forget("row")
        await rig.start(new=False, own=C)                                    # opened again: as before
        assert await rig.told("mend the bill", C) == [("row", C)] and rig.asked == 2
    asyncio.run(test())


def test_a_title_that_is_not_among_the_latest_is_an_older_one():
    """The person has gone on to a session of long ago: nobody can say whose it is, and it is not the one before. A
    file that is not there, or cannot be read, says nothing at all."""
    # Catches: the row of one conversation over the terminal of another; an id that is lost with a file.
    async def test():
        for listed, found in (({B: "t"}, None), ({}, A), (None, A)):
            rig = Rig(whole=False)
            await rig.start(new=False, own=A)
            rig.listed = listed
            assert await rig.told("first", A) == [] and await rig.told("old", A) == [("row", found)], listed
    asyncio.run(test())


def test_what_the_program_says_itself_ends_the_look():
    """Its row knows it from there on; the same title is not looked up again, nor one that was nowhere."""
    # Catches: an answer that comes late, and takes the place of the id that the program has told.
    async def test():
        rig = Rig(whole=False)
        await rig.start()
        rig.listed = {B: "t"}
        assert await rig.told("t", seconds=1) == []                          # the first look was taken
        rig.finder.rest("row")
        await rig.passes(20)
        assert rig.found == [] and rig.asked == 2 and await rig.told("t") == []
        assert await rig.told("nowhere") == [("row", None)]                  # it would be, with the next word
        rig.finder.rest("row")
        assert await rig.told("nowhere") == [("row", None)] and rig.asked == 2 + len(WAITS_S)
    asyncio.run(test())


def test_a_session_that_is_written_down_long_after_it_began():
    """However long that takes: with the next word of its program it is looked for again, and what was there before it
    started is still not it, by whatever name. Without a word nothing is looked at."""
    # Catches: a long first turn whose session nobody ever finds; one of yesterday, taken for it in the meantime.
    async def test():
        rig = Rig(whole=False, aaaaaaaa="mend the bill", cccccccc="Mend the bill's sum")
        await rig.start()
        assert await rig.told("mend the bill") == [("row", None)] and rig.asked == 1 + 5
        await rig.passes(60)
        assert rig.asked == 6
        assert await rig.told("Mend the bill's sum") == [("row", None)] * 2  # its CLI gives it another name
        rig.listed = rig.listed | {B: "Mend the bill's sum"}
        assert (await rig.told("Mend the bill's sum"))[2:] == [("row", B)] and rig.asked == 1 + 5 + 5 + 2
        assert len(await rig.told("Mend the bill's sum", B)) == 3 and rig.asked == 13  # found once
    asyncio.run(test())


def test_a_title_that_only_the_last_look_finds():
    """One more look follows, as after any other. A word that comes while the last one is taken starts it again."""
    # Catches: a session that was found, and dropped because no look was left to agree; a word that nobody hears.
    async def test():
        rig = Rig(whole=False)
        await rig.start()
        rig.later = [{}, {}, {}, {}, {A: "t"}]
        assert await rig.told("t") == [] and await rig.told("t", seconds=2) == [("row", A)]
        assert rig.asked == 1 + len(WAITS_S) + 1                             # the word in between started nothing
        rig = Rig(whole=False)
        await rig.start()
        look, rig.asked = rig.look, 0

        async def last():
            """The fifth look has just missed the line that is written now, with the word that goes with it."""
            seen = await look()
            if rig.asked == len(WAITS_S):
                rig.listed = {A: "t"}
                asyncio.get_running_loop().call_soon(rig.finder.hear, "row", "t", None)
                await asyncio.sleep(0)                                       # the answer is under way
            return seen
        rig.finder._look = last
        assert await rig.told("t", seconds=sum(WAITS_S) + 3) == [("row", A)]
    asyncio.run(test())


def test_a_new_terminal_of_the_row_ends_the_look_for_the_one_before():
    """What was looked for there is over, though nobody has said that it closed."""
    # Catches: the session of a terminal that is gone, told for the one that was opened after it.
    async def test():
        rig = Rig(aaaaaaaa="t")
        await rig.start(new=False)
        assert await rig.told("t", seconds=1) == []                          # the first look was taken
        await rig.start(new=False)
        await rig.passes(20)
        assert rig.found == []
    asyncio.run(test())


def test_the_title_goes_and_comes_back_before_anything_was_read():
    """All of it in one read, on a busy computer: what was there before the new one is not known, so nobody can say."""
    # Catches: the row of a new session that opens the last one with the same words.
    async def test():
        rig = Rig(whole=False, aaaaaaaa="t")
        await rig.start(new=False, own=A)
        assert rig.finder.hear("row", "t", A) and rig.asked == 0
        assert not rig.finder.hear("row", "t", A, 1, True)
        await rig.passes(3)
        assert rig.found == [("row", None)]
    asyncio.run(test())


def test_what_is_written_down_cannot_be_read_as_the_title_goes():
    """Then no line of that title can be told from one that was there."""
    # Catches: the conversation from before, taken for the new one after a file that was being written.
    async def test():
        rig = Rig(whole=False, aaaaaaaa="t")
        await rig.start(new=False, own=A)
        rig.finder.hear("row", "t", A)
        rig.later = [None, {A: "t"}]
        rig.finder.hear("row", "", A, 1)
        await rig.passes(1)
        rig.finder.hear("row", "", A, 1, True), rig.finder.hear("row", "t", None, 1, True)
        await rig.passes(3)
        assert rig.found == [("row", None)]
    asyncio.run(test())


def test_a_row_that_was_never_known_goes_on_to_the_next():
    """Its session was cut short and is in no list. The next one with the same words is found, once: from then on its
    id is the row's, and no look is taken for what the terminal says again."""
    # Catches: a row without an id for good, because its first session was given up.
    async def test():
        rig = Rig(whole=False)
        await rig.start()
        assert await rig.told("t") == [("row", None)]
        rig.finder.hear("row", "", None, 1)
        await rig.passes(1)
        assert not rig.finder.hear("row", "t", None, 1, True)
        rig.listed = {B: "t"}
        await rig.passes(3)
        assert rig.found[1:] == [("row", B)]
        asked = rig.asked
        assert rig.finder.hear("row", "t", B, 1, True)
        await rig.passes(3)
        assert rig.asked == asked
    asyncio.run(test())


def test_a_title_that_goes_while_it_is_looked_for():
    """The session it was the title of may still be found a second later: it is not the one that is shown by then."""
    # Catches: the conversation that a person has left, taken for the one they have just begun.
    async def test():
        rig = Rig(whole=False)
        await rig.start()
        rig.listed = {A: "t"}
        assert await rig.told("t", seconds=1) == []                          # the first look was taken
        assert rig.finder.hear("row", "", None, 1)
        await rig.passes(20)
        assert rig.found == []
    asyncio.run(test())


def test_one_of_two_alike_goes_on_to_another_session():
    """Nobody knew which session it showed. A line of that title that comes then may be of the session it has left: the
    terminal that stays is not given it. Known before it goes on, or called otherwise, it is no rival."""
    # Catches: a task that opens the conversation of another one, which was given up for a third.
    async def test():
        for title, known, answer in (("t", False, None), ("t", True, B), ("another", False, B)):
            rig = Rig(whole=False)
            await rig.start("one")
            rig.finder.hear("one", title, None)
            rig.listed = {A: "t"} if known else {}
            await rig.passes(3)
            await rig.start("two")
            rig.finder.hear("two", "t", None)
            rig.finder.hear("one", "", A if known else None, 1)
            rig.listed = rig.listed | {B: "t"}
            await rig.passes(sum(WAITS_S) + 1)
            assert rig.found == [("one", A)] * known + [("two", answer)]
    asyncio.run(test())


def test_two_alike_in_a_list_of_them_all():
    """It has held both from their start, so nobody can say which is whose; that is known after two looks, and the id a
    terminal had is not that of what it shows now. Nor is such a list asked as soon as a title goes."""
    # Catches: a row that keeps the id of the conversation its terminal has left, because another has the same words.
    async def test():
        rig = Rig(cccccccc="old")
        await rig.start("one", new=False), await rig.start("two")
        rig.finder.hear("one", "old", C)
        await rig.passes(3)
        rig.listed = {C: "old", A: "t", B: "t"}
        rig.finder.hear("one", "t", C), rig.finder.hear("two", "t", None)
        await rig.passes(3)
        assert rig.found[0] == ("one", C) and sorted(rig.found[1:]) == [("one", None), ("two", None)]
        asked = rig.asked
        rig.finder.hear("one", "t", None)                                    # the same again: nor would more looks say
        await rig.passes(3)
        rig.finder.hear("one", "", None, 1)
        await rig.passes(3)
        assert rig.asked == asked
    asyncio.run(test())


def test_two_terminals_with_the_same_first_words():
    """The first line of that title may be either's, for the other one is not written down yet: neither is given it.
    Each is known by a name of its own, or once the other one is; and one that is known is nobody's rival."""
    # Catches: the same words sent in two folders, and the row of one that opens the conversation of the other.
    async def test():
        rig = Rig(whole=False)
        for key in ("one", "two"):
            await rig.start(key)
            rig.finder.hear(key, "mend the bill", None)
        rig.listed = {B: "mend the bill"}                                    # the second one answers first
        await rig.passes(sum(WAITS_S) + 1)
        assert sorted(rig.found) == [("one", None), ("two", None)]
        rig.listed, rig.found = {A: "mend the bill", B: "Another name"}, []
        rig.finder.hear("two", "Another name", None)
        await rig.passes(3)
        rig.finder.hear("one", "mend the bill", None)                        # it says something
        await rig.passes(3)
        assert rig.found == [("two", B), ("one", A)]
        await rig.start("three")
        rig.listed = rig.listed | {C: "mend the bill"}
        rig.finder.hear("three", "mend the bill", None)
        await rig.passes(3)
        assert rig.found[2:] == [("three", C)]
    asyncio.run(test())


def test_one_whose_program_has_said_which_it_is_is_nobodys_rival():
    """The line of that title is the other one's, then, and not only once a turn of it is over."""
    # Catches: a session without an id, for as long as another terminal with the same words is open.
    async def test():
        rig = Rig(whole=False)
        for key in ("one", "two"):
            await rig.start(key)
            rig.finder.hear(key, "mend the bill", None)
        rig.finder.rest("one")
        rig.listed = {B: "mend the bill"}
        await rig.passes(5)
        assert rig.found == [("two", B)]
    asyncio.run(test())


def test_a_terminal_that_has_left_its_session_is_a_rival():
    """It was opened by an id, and its person has started another with the same words: that line may be of this one."""
    # Catches: the row of one task that opens the conversation of the other, because the first was known an hour ago.
    async def test():
        rig = Rig(whole=False, aaaaaaaa="first")
        await rig.start("one", new=False, own=A)
        rig.finder.hear("one", "first", A)
        await rig.start("two")
        rig.finder.hear("one", "mend the bill", A), rig.finder.hear("two", "mend the bill", None)
        rig.listed = rig.listed | {B: "mend the bill"}
        await rig.passes(sum(WAITS_S) + 1)
        assert sorted(rig.found) == [("one", None), ("two", None)]
    asyncio.run(test())


def test_the_session_a_terminal_had_is_still_there_under_its_new_name():
    """Its own line says so, whatever another terminal tells meanwhile."""
    # Catches: two conversations that a CLI names alike, and an id that is lost over it.
    async def test():
        rig = Rig(whole=False, aaaaaaaa="first")
        await rig.start("one", new=False, own=A)
        await rig.start("two")
        rig.finder.hear("one", "first", A)
        rig.listed = {A: "Mend the bill"}
        rig.finder.hear("two", "Mend the bill", None)
        rig.finder.hear("one", "Mend the bill", A)
        await rig.passes(3)
        assert rig.found == [("one", A)]
    asyncio.run(test())
