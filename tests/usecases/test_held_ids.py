"""A CLI that tells how a session comes back, but not always, and keeps a file of its sessions (`usecases/held_ids`):
over its file in a folder of the test's own, with a terminal without a program and a clock that stands.
Would catch: a row that never comes back, and one that opens another conversation because its name was looked up.
"""
import asyncio                                                               # openings under way
import json                                                                  # a line of the file

from ade.model.source import Resume                                          # a conversation taken up again
from tests.usecases.held_source_rig import LOOKED, Filed                     # a source with everything made up

A, B, C = "aaaaaaaa", "bbbbbbbb", "cccccccc"                                 # three of its sessions


def test_a_session_is_known_by_its_name_before_its_first_turn_is_over(tmp_path):
    """Its line is written after the terminal has opened. From then on it is opened again by that id."""
    # Catches: a session of an account in another folder, which no click brings back after a restart.
    async def test():
        rig = Filed(tmp_path)
        rig.writes(A, "mend the bill")                                       # one of yesterday, with the same words
        row = await rig.start()
        rig.titled("mend the bill", "\u2839 ")
        await rig.looks(1)
        assert await rig.id() is None                                        # its line is not there yet
        rig.writes(B, "mend the bill")
        await rig.looks()
        assert await rig.id() == B and rig.views.get(f"madeup/{row.key}").kept
        await rig.views.close(f"madeup/{row.key}")
        await rig.source.view((await rig.rows())[-1])
        assert rig.ptys[-1].opened.argv == (rig.program, "resume", B)
    asyncio.run(test())


def test_a_long_first_turn(tmp_path):
    """Its CLI writes a session down once a model has found a name for it (Codex 0.179.0), perhaps long after the last
    look. The word at the end of that turn has it looked for again."""
    # Catches: an hour's work in an account of another folder, whose session no click brings back after a restart.
    async def test():
        rig = Filed(tmp_path)
        await rig.start()
        rig.titled("mend the bill")
        await rig.looks(60)
        assert await rig.id() is None
        rig.writes(A, "mend the bill")
        rig.says("state=done")
        await rig.looks(3)
        assert await rig.id() == A
    asyncio.run(test())


def test_the_same_words_sent_twice(tmp_path):
    """One answers before the other: the only line there may be either's, so neither row takes it. Named by the CLI in
    two ways, each has its own."""
    # Catches: the row of a task in one folder that opens the conversation of the same task in another.
    async def test():
        rig = Filed(tmp_path)
        one, two = (await rig.start()).key, (await rig.start()).key
        ids = lambda rows: {row.key: row.raw["id"] for row in rows}
        for n in (-2, -1):
            rig.titled("review this", n=n)
        rig.writes(B, "review this")                                         # the second one's
        rig.says("state=done")
        await rig.looks()
        assert ids(await rig.rows()) == {one: None, two: None}
        for id, name, n in ((B, "Review of the bill", -1), (A, "review this", -2), (A, "Review of the sums", -2)):
            rig.writes(id, name)
            rig.titled(name, n=n)
        await rig.looks()
        assert ids(await rig.rows()) == {one: A, two: B}
    asyncio.run(test())


def test_one_of_two_alike_is_closed(tmp_path):
    """Its turn was over, the other one's first is not: the only line there is of the one that closed, and nobody can
    know that. So the one that stays is not given it; it is known once it has a name of its own."""
    # Catches: the row of a task that opens the conversation of the same task in another folder, which was closed.
    async def test():
        rig = Filed(tmp_path)
        one, two = (await rig.start()).key, (await rig.start()).key
        for n in (-2, -1):
            rig.titled("review this", n=n)
        rig.writes(A, "review this")                                         # the first one's
        rig.says("state=done", rig.ptys[-2])
        await rig.looks()
        await rig.views.close(f"madeup/{one}")
        for word in ("state=blocked:kind=permission", "state=working"):      # the second one goes on
            rig.says(word)
            await rig.looks()
        assert (await rig.rows())[-1].key == two and await rig.id() is None
        rig.writes(B, "review this"), rig.says("state=done")                 # its own line, by the same name
        await rig.looks()
        assert await rig.id() is None
        rig.writes(B, "Review of the bill"), rig.titled("Review of the bill")
        await rig.looks()
        assert await rig.id() == B
    asyncio.run(test())


def test_the_same_words_again_after_one_that_was_cut_short(tmp_path):
    """The first was never written down and its terminal is closed: it stands in nobody's way."""
    # Catches: a session without an id for as long as the app runs, because one like it was given up before.
    async def test():
        rig = Filed(tmp_path)
        first = await rig.start()
        rig.titled("review this")
        rig.says("state=idle")
        await rig.looks()
        await rig.views.close(f"madeup/{first.key}")
        await rig.start()
        rig.titled("review this")
        rig.writes(B, "review this")
        await rig.looks()
        assert await rig.id() == B
    asyncio.run(test())


def test_what_the_program_tells_wins(tmp_path):
    """Before a look, in the middle of one, and after an answer: the id that it signs is its session's, and from then on
    nothing is looked up."""
    # Catches: a row that goes to and fro between two sessions, one of them told and one found.
    async def test():
        rig = Filed(tmp_path)
        for tells_at in (0, 1, LOOKED):
            await rig.start()
            rig.titled(f"after {tells_at}")
            rig.writes(A, f"after {tells_at}")
            await rig.looks(tells_at)
            rig.tells("madeup", "resume", B)
            await rig.looks()
            assert await rig.id() == B, tells_at
            rig.titled("another name")
            rig.writes(C, "another name")
            await rig.looks()
            assert await rig.id() == B, tells_at
            await rig.act("delete", (await rig.rows())[-1])
    asyncio.run(test())


def test_the_file_is_read_only_while_an_id_is_wanted(tmp_path):
    """Before a session starts and until its id is known; never for one opened by its id, while its name stays."""
    # Catches: a file of somebody else's program read again and again, for as long as the app runs.
    async def test():
        rig, reads = Filed(tmp_path), []
        read = rig.source._account.last_lines
        rig.source._account.last_lines = lambda path: (reads.append(path), read(path))[1]  # the real one, counted
        row = await rig.start()
        rig.writes(A, "one")
        rig.titled("one")
        await rig.looks()
        assert await rig.id() == A and reads == ["sessions.jsonl"] * 3       # before it opened, and two looks agree
        for word in ("state=idle", "state=working", "state=done"):
            rig.says(word)
            rig.titled("one", "\u2839 ")
            await rig.looks(2)
        await rig.views.close(f"madeup/{row.key}")
        await rig.source.view((await rig.rows())[-1])
        rig.titled("one")
        rig.says("state=idle")
        await rig.looks()
        assert await rig.id() == A and len(reads) == 3
        rig.titled("two")                                                    # the person goes on to another one
        rig.writes(B, "two")
        await rig.looks()
        assert await rig.id() == B and len(reads) == 5
    asyncio.run(test())


def test_a_conversation_of_the_cli_taken_up_in_a_new_row(tmp_path):
    """The row is new and the session is not: from it the person can go on to any that is written down."""
    # Catches: a row that loses its id over a session of yesterday, because it was made a minute ago.
    async def test():
        rig = Filed(tmp_path)
        rig.writes(A, "one"), rig.writes(C, "two")
        ran = asyncio.ensure_future(rig.source.run(rig.source.resume_line(Resume(A, "/work", "dark"))))
        await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
        rig.says("state=idle")
        assert (await ran).code == 0
        for name, id in (("one", A), ("two", C)):
            rig.titled(name)
            await rig.looks()
            assert await rig.id() == id
    asyncio.run(test())


def test_a_file_that_cannot_be_read(tmp_path):
    """Its sessions start and speak as ever; which they are nobody can say."""
    # Catches: a CLI that cannot be started any more because of a file it keeps for itself.
    async def test():
        rig = Filed(tmp_path)
        rig.file.mkdir()                                                     # something else has its name
        await rig.start()
        rig.titled("mend the bill")
        rig.says("state=done")
        await rig.looks()
        assert await rig.id() is None and (await rig.rows())[-1].raw["state"] == "done"
    asyncio.run(test())


def test_two_that_nobody_can_tell_apart(tmp_path):
    """Two lines with the name that the terminal has: no id is taken, and its terminal is not closed by the app."""
    # Catches: a guess between two conversations.
    async def test():
        rig = Filed(tmp_path)
        row = await rig.start()
        rig.titled("the same words")
        rig.writes(A, "the same words")
        rig.writes(B, "the same words")
        await rig.looks()
        assert await rig.id() is None and not rig.views.get(f"madeup/{row.key}").kept
    asyncio.run(test())


def test_each_account_has_a_file_of_its_own(tmp_path):
    """The one of the folder that the account is in, and not the usual one's."""
    # Catches: two accounts of one CLI, the second one's rows opened by the ids of the first.
    async def test():
        rig = Filed(tmp_path, home=str(tmp_path / "home" / "other"), folder="other")
        usual = rig.env.app_dirs().home / ".madeup"
        usual.mkdir(parents=True)
        (usual / "sessions.jsonl").write_text(json.dumps({"id": A, "called": "mine"}) + "\n", encoding="utf-8")
        await rig.start()
        rig.titled("mine")
        await rig.looks()
        assert await rig.id() is None
        rig.titled("mine too")
        rig.writes(B, "mine too")
        await rig.looks()
        assert await rig.id() == B
    asyncio.run(test())


def test_a_session_picked_in_the_overview_is_found_by_its_name(tmp_path):
    """One at rest gets its row by the file. One at work has none while the name is not among them, however long that
    was looked for: its program may tell it at the end of the turn. One that waits for the person is a row at once."""
    # Catches: a second row for a conversation that is in the list, made because a look came to nothing.
    async def test():
        rig = Filed(tmp_path)
        rig.writes(A, "at rest")
        seen = await rig.source.overview("/work")
        rig.says("state=idle")
        rig.titled("at rest")
        await rig.looks()
        assert rig.source.became(seen.key) == seen.key and await rig.id() == A
        for word, made in (("state=working", False), ("state=blocked:kind=permission", True)):
            seen = await rig.source.overview("/work")
            rig.says("state=idle")
            rig.says(word)
            rig.titled("not in the file")
            await rig.looks()
            assert (rig.source.became(seen.key) == seen.key) == made, word
    asyncio.run(test())
