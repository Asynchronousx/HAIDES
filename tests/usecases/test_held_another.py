"""A person goes on to another session in the terminal of a row: a new one, an older one, a copy, or back
(`usecases/held_ids`, `usecases/held_finder`). Over a source with everything made up. The order of the words is that of
the real programs, read by read: Codex 0.179.0 (`/new`, `/clear`, `/resume`, `/fork`, `/side`) and `agy` 1.6.2
(`/clear`, `/fork`, `/resume`).
Would catch: a row that opens the conversation its person has left, and an afternoon's work that no row leads to.
"""
import asyncio                                                               # openings under way

import pytest                                                                # the tables

from tests.usecases.held_source_rig import LISTED, Filed, Rig                # a source with everything made up

A, B, C = "aaaaaaaa", "bbbbbbbb", "cccccccc"                                 # three of its sessions


async def known(tmp_path) -> Filed:
    """A row whose session has had its first answer, and is known by its name; an older one is in the file as well."""
    rig = Filed(tmp_path)
    rig.writes(C, "an older one")
    await rig.start()
    rig.titled("review this")
    rig.writes(A, "review this")
    rig.says("state=done")
    await rig.looks()
    assert await rig.id() == A
    return rig


async def works(rig: Filed, name: str) -> None:
    """The first words of a new session are sent there: it works, and then its window has their name."""
    rig.says("state=working")
    rig.titled(name)
    await rig.looks()


@pytest.mark.parametrize("name", ["review this", "an older one", "words of its own"])
def test_a_new_session_in_the_same_terminal(tmp_path, name):
    """It is none of those that are there, whatever its words. From its first words on nobody can say which it is, until
    its CLI writes it down; and the row is that one's then."""
    # Catches: the row of a task that opens the one before it, or one of last week, because the words are the same.
    async def test():
        rig = await known(tmp_path)
        rig.leaves()
        rig.says("state=idle")
        await rig.looks()
        assert await rig.id() == A                                           # nothing has been said in the new one
        rig.says("state=working")
        assert await rig.id() is None and not rig.views.get(f"madeup/{(await rig.rows())[-1].key}").kept
        await works(rig, name)
        assert await rig.id() is None
        rig.says("state=blocked:kind=question")                              # looked for again, with each of its words
        await rig.looks()
        assert await rig.id() is None
        rig.writes(B, name)
        rig.says("state=done")
        await rig.looks()
        assert await rig.id() == B
    asyncio.run(test())


@pytest.mark.parametrize("name, id", [("review this", A), ("an older one", C)])
@pytest.mark.parametrize("at_once", [False, True])
def test_an_older_one_is_picked_there(tmp_path, name, id, at_once):
    """Its name is there at once, before a word of what it does, and it is found by that; the same one again too. So it
    is out of a new one in which nothing was said."""
    # Catches: a row without an id, or with that of another, after a look at yesterday's session.
    async def test():
        rig = await known(tmp_path)
        if at_once:                                                          # all in one read, on a busy computer
            rig.ptys[-1].emit(f"\x1b]2;work\x07\x1b]2;{name} | work\x07\x1b]7501;state=working\x07".encode())
        else:
            rig.leaves()
            rig.titled(name)
            rig.says("state=working")                                        # it was at work all the time
        assert await rig.id() == A
        await rig.looks()
        assert await rig.id() == id
        rig.leaves()
        rig.says("state=idle")
        await rig.looks(3)
        rig.titled("an older one")
        await rig.looks()
        assert await rig.id() == C
    asyncio.run(test())


@pytest.mark.parametrize("at_once", [False, True])
def test_a_copy_of_it(tmp_path, at_once):
    """It has the same name, and its line is written before the window says anything."""
    # Catches: a row that comes back as the conversation from before the copy, without what was said since.
    async def test():
        rig = await known(tmp_path)
        rig.writes(B, "review this")
        if at_once:
            rig.ptys[-1].emit(b"\x1b]2;work\x07\x1b]2;review this | work\x07")
        else:
            rig.leaves()
            rig.titled("review this")
        await rig.looks()
        assert await rig.id() == B
    asyncio.run(test())


def test_a_side_conversation(tmp_path):
    """A copy again, shown beside it, and named by its first words. While the person is in it nobody can say which of
    the two the row should open; back in the first one it goes by that. Left without a word, the two have one name."""
    # Catches: a row that has lost its session for good, or has the copy's, after a question asked beside it.
    async def test():
        for asks, id in ((True, A), (False, None)):
            rig = await known(tmp_path / str(asks))
            rig.writes(B, "review this")
            rig.leaves()
            await rig.looks(3)
            assert await rig.id() == A
            if asks:
                rig.says("state=working")
                rig.titled("a question")
                rig.writes(B, "a question")
                rig.says("state=done")
                await rig.looks()
                assert await rig.id() is None
            rig.titled("review this")
            await rig.looks()
            assert await rig.id() == id, asks
    (tmp_path / "True").mkdir(), (tmp_path / "False").mkdir()
    asyncio.run(test())


def test_a_new_one_is_given_a_name_that_others_have(tmp_path):
    """Its window has its first words, then a name that a model has found, and that is written down before it is shown.
    The same words give the same name: what was there before is still not it."""
    # Catches: a task that is sent every day, each row of which opens the first of them.
    async def test():
        rig = await known(tmp_path)
        rig.writes(A, "Review")
        rig.titled("Review")
        await rig.looks()
        assert await rig.id() == A
        rig.leaves()
        rig.says("state=idle")
        await rig.looks(3)
        rig.says("state=working")
        rig.titled("review this")
        await rig.looks(2)
        rig.writes(B, "Review")
        rig.titled("Review")
        await rig.looks(3)
        assert await rig.id() == B
    asyncio.run(test())


def test_after_it_was_opened_by_its_id(tmp_path):
    """What the file held before is not known then: a copy may be either of two, and nobody can say. A new one is found
    all the same, for the file is read when the window loses the name."""
    # Catches: a guess between a session and its copy.
    async def test():
        for name, line, id in (("review this", B, None), ("an older one", None, C)):
            rig = await known(tmp_path / name)
            row = (await rig.rows())[-1]
            await rig.views.close(f"madeup/{row.key}")
            await rig.source.view((await rig.rows())[-1])
            rig.titled("review this")
            rig.says("state=idle")
            await rig.looks()
            assert await rig.id() == A
            rig.writes(line, name) if line else None
            rig.leaves()
            rig.titled(name)
            await rig.looks()
            assert await rig.id() == id
            rig.leaves()
            await rig.looks(1)
            await works(rig, "review this")
            assert await rig.id() is None
            rig.writes("dddddddd", "review this")
            rig.says("state=done")
            await rig.looks()
            assert await rig.id() == "dddddddd"
    (tmp_path / "review this").mkdir(), (tmp_path / "an older one").mkdir()
    asyncio.run(test())


def test_the_same_words_were_sent_elsewhere_meanwhile(tmp_path):
    """That line was there when the new one began here, so it is not its."""
    # Catches: the row of one folder that opens the session of another, begun an hour later with the same words.
    async def test():
        rig = await known(tmp_path)
        rig.writes(B, "review this")                                         # by nobody the app knows
        rig.leaves()
        rig.says("state=idle")
        await rig.looks(1)
        await works(rig, "review this")
        assert await rig.id() is None
        rig.writes("dddddddd", "review this")
        rig.says("state=done")
        await rig.looks()
        assert await rig.id() == "dddddddd"
    asyncio.run(test())


def test_what_its_program_tells_goes_with_the_session(tmp_path):
    """It takes back how it can be brought back, and says it again at the end of the first turn of the new one."""
    # Catches: a first turn of an hour whose row, after a restart, opens the session from before.
    async def test():
        rig = Filed(tmp_path)
        await rig.start()
        rig.titled("review this")
        rig.tells("madeup", "resume", A)
        assert await rig.id() == A
        rig.leaves()
        rig.tells()
        rig.says("state=idle")
        await rig.looks(1)
        assert await rig.id() == A
        await works(rig, "review this")
        assert await rig.id() is None
        rig.tells("madeup", "resume", B)
        assert await rig.id() == B
    asyncio.run(test())


def test_a_cli_that_names_its_sessions_in_its_reports_and_a_list(tmp_path):
    """A state without a name, after one with it: another conversation. Its list holds all of them at once."""
    # Catches: a row that opens the conversation from before `/clear`, since the new one was given the same name.
    async def test():
        rig = Rig(tmp_path, LISTED)
        prints = lambda **titles: rig.lines.prints.update({("list",): (0, "".join(
            f"{id}  1.0 KB  {title}\n" for id, title in titles.items()))})
        name = "title=UmV2aWV3IHRoaXM="                                      # Review this
        prints(cccccccc="Older")
        await rig.start()
        prints(cccccccc="Older", aaaaaaaa="Review this")
        for word in (f"state=working:{name}", f"state=done:{name}"):
            rig.says(word)
        ids, looks = [], range(40)
        for word, lists in (("state=idle", {A: "Review this", B: "(untitled)"}), ("state=working", None),
                            (f"state=working:{name}", {A: "Review this", B: "Review this"}),
                            ("state=idle", None), ("state=working", None), ("state=done", None)):
            for _ in looks:
                await rig.passes(0.5)
            ids.append((await rig.rows())[-1].raw["id"])
            prints(cccccccc="Older", **(lists or {A: "Review this", B: "Review this"}))
            rig.says(word)
        await rig.passes(0.5)
        ids.append((await rig.rows())[-1].raw["id"])
        assert ids == [A, A, None, B, B, None, None]                         # a copy has no name there, ever
    asyncio.run(test())


def test_the_overview_goes_on_to_one_that_nobody_knows(tmp_path):
    """The session of a row was picked in it, and then one at work that has no name yet: it is no row's, so its terminal
    stays open until it says which it is."""
    # Catches: a terminal that is closed as one of the list's, with a session in it that no row leads to.
    async def test():
        rig = await known(tmp_path)
        row = (await rig.rows())[-1]
        await rig.views.close(f"madeup/{row.key}")
        seen = await rig.source.overview("/work")
        rig.says("state=idle")
        rig.titled("review this")
        await rig.looks()
        view = rig.views.get(f"madeup/{seen.key}")
        assert rig.source.became(seen.key) == row.key and view.passing
        rig.leaves()
        rig.says("state=working")
        assert rig.source.became(seen.key) is None and not view.passing and len(await rig.rows()) == 1
    asyncio.run(test())


def test_a_row_of_the_overview_goes_on_to_another(tmp_path):
    """The session picked in it was in no list, so it became a row. It is that terminal's row still when a new session
    is begun there, and when one is picked that another row has."""
    # Catches: a terminal that no row leads to any more, once its person has gone on in it.
    async def test():
        rig = await known(tmp_path)
        first = (await rig.rows())[-1].key
        seen = await rig.source.overview("/work")
        rig.says("state=idle")
        rig.titled("an older one")
        await rig.looks()
        assert await rig.id() == C and rig.source.became(seen.key) == seen.key
        rig.leaves()
        rig.says("state=working")
        assert await rig.id() is None and rig.source.became(seen.key) == seen.key
        rig.titled("words of its own")
        await rig.looks()
        rig.leaves()
        rig.titled("review this")
        await rig.looks()
        assert rig.source.became(seen.key) == first
    asyncio.run(test())
