"""What a session's conversation said is kept while its list holds the session, listed or drawn, and goes with it
(`Transcripts.keep_only`, called after every whole read of a list, for that list's own): a session that comes back is
read again from its start, one that stayed goes on from where its last read ended. Judged by where each read begins,
never from inside.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # lines as written

from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.conversation import Said                                      # what a conversation said
from ade.model.source import DEFAULT                                         # Claude Code's id
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the panels go
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.source import FakeConversations                             # a history with no CLI behind it
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries
from tests.usecases.test_recorded_rows import A, B, L, NEEDS, T, UNREAD, after, before, restarted  # an asleep row
from tests.usecases.two_rig import both, its, there                          # a second source beside it

STAYS, LEAVES = row_from_entry(entry("0000000a")), row_from_entry(entry("0000000b"))  # two sessions of the list
PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}}
ANSWER = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up"}]}}


def jsonl(*lines) -> bytes:
    """Lines as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # JSON lines


def use() -> tuple[FakeTranscriptReader, Transcripts]:
    """A reader and the use case over it."""
    reader = FakeTranscriptReader()                                          # in memory
    return reader, Transcripts(over(reader), ViewHub(FakeClock(), FakeSettingsStore(), FakeLog()), FakeLog())


def begun(reader) -> list:
    """Every read from now on: the file's name and the offset it begins at, in order."""
    out, read = [], reader.read_from                                         # the fake's own read

    async def read_from(path, offset):
        """The fake's read, where it begins kept."""
        out.append((path.stem, offset))                                      # asked for
        return await read(path, offset)                                      # as served
    reader.read_from = read_from                                             # the use case calls it by attribute
    return out                                                               # filled as the reads go


def test_what_the_files_said_goes_with_the_session_and_its_subagents_too():
    # Catches: facts kept for every session there ever was (a run of weeks holds them all), a subagent's left behind;
    # or the facts of a session still there dropped with the others', and its whole file read at every poll.
    async def body():
        reader, transcripts = use()
        for row in (STAYS, LEAVES):                                          # each with one subagent
            path = reader.write(row.session_id, jsonl(PROMPT, ANSWER))
            reader.add_subagent(path, f"of-{row.key}", jsonl(PROMPT), {"agentType": "Explore"})
            await transcripts.worked(row)                                    # both files read
        reads = begun(reader)
        transcripts.keep_only(DEFAULT, [STAYS])                                       # the list, as it is now
        for row in (STAYS, LEAVES):                                          # asked again: one comes back
            await transcripts.worked(row)
        return reads, await transcripts.turns(LEAVES)
    reads, turns = asyncio.run(body())
    whole, sub = len(jsonl(PROMPT, ANSWER)), len(jsonl(PROMPT))              # where the first reads ended
    assert reads[:4] == [(STAYS.session_id, whole), ("agent-of-0000000a", sub),  # gone on from there
                         (LEAVES.session_id, 0), ("agent-of-0000000b", 0)]   # read from the start
    assert turns == 2                                                        # and it says the same as before


def test_a_read_under_way_when_its_session_leaves_shares_nothing_with_the_next_one():
    # Catches: one answer gone on from by two readers at once (a history may move its answer on in place: the same lines
    # would count twice, and a question then never reads «seen»), when a session leaves while one caller reads it and
    # another waits, and comes back at once.
    async def body():
        reader = FakeTranscriptReader()                                      # in memory
        reader.write(LEAVES.session_id, jsonl(PROMPT, ANSWER))               # two turns
        sources = over(reader)
        transcripts = Transcripts(sources, ViewHub(FakeClock(), FakeSettingsStore(), FakeLog()), FakeLog())
        history = sources.of(LEAVES.key).conversations                       # where each read is asked
        read, gates, held_at, twice = history.read, [], [], []               # its own read; what the check notes

        async def held(conversation, since=None, agent=None):
            """The history's own read, held until its gate opens; two readers of one answer are noted."""
            twice.extend(1 for other in held_at if other is since and since is not None)
            gate, at = asyncio.Event(), len(held_at)                         # its gate; its place among the reads
            gates.append(gate); held_at.append(since)
            await gate.wait()
            held_at[at] = None                                               # no longer read from
            return await read(conversation, since, agent)
        history.read = held

        async def asked(count: int):
            """The loop run until `count` reads were asked for."""
            while len(gates) < count:
                await asyncio.sleep(0)
        first = asyncio.create_task(transcripts.turns(LEAVES))               # reads, held
        await asked(1)
        waiting = asyncio.create_task(transcripts.turns(LEAVES))             # waits for it
        await asyncio.sleep(0); await asyncio.sleep(0)
        transcripts.keep_only(DEFAULT, [STAYS])                              # it left
        back = asyncio.create_task(transcripts.turns(LEAVES))                # and is back: read from the start
        await asked(2); gates[1].set(); said = [await back]                  # an answer of its own
        again = asyncio.create_task(transcripts.turns(LEAVES))               # gone on from, held
        await asked(3)
        gates[0].set(); said.append(await first)                             # the first ends: the one that waited reads
        await asked(4)
        gates[2].set(); gates[3].set()                                       # both at once
        return [*said, await again, await waiting], twice
    assert asyncio.run(asyncio.wait_for(body(), 10)) == ([2, 2, 2, 2], [])


def test_only_a_whole_read_of_the_list_lets_go_and_a_drawn_session_keeps_its_own(tmp_path):
    # Catches: a failed read that drops every session's facts (each file read whole again at the next one), a session
    # drawn asleep read whole at each look, and one that ended kept for the rest of the run.
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # A and B listed, L drawn asleep
        rows = {row.key: row for row in rig.sessions.shown_rows()}           # as the first read gave them
        for key in (B, L):                                                   # each one's conversation
            rig.transcripts_reader.write(rows[key].session_id, jsonl(PROMPT, ANSWER))
            await rig.transcripts.turns(rows[key])                           # read once
        reads, seen = begun(rig.transcripts_reader), []

        async def polled() -> None:
            """One read of the list; then where B's and L's files are read from."""
            await rig.sessions.poll_once()
            reads.clear()                                                    # the poll's own reads apart
            for key in (B, L):
                await rig.transcripts.turns(rows[key])
            seen.append([offset for _name, offset in reads])
        rig.cli.list_error = UNREAD                                          # a read that fails
        await polled()
        rig.cli.list_error, rig.cli.entries = None, [entry(A, startedAt=T + 300, **NEEDS)]  # whole: B ended
        await polled()
        return seen
    end = len(jsonl(PROMPT, ANSWER))                                         # where the first reads ended
    assert asyncio.run(body()) == [[end, end], [0, end]]


def test_a_whole_read_of_one_list_lets_go_of_nothing_of_another_s(tmp_path):
    # Catches: one list read, and what every other list's sessions said dropped with it (each of their conversations
    # read whole again at every poll); or a session that left kept, because the other list has a conversation of its id.
    async def body():
        rig, other = both(tmp_path, [entry(A), entry(B)], there(A), there(B))  # the same ids in both lists
        other.conversations = FakeConversations()                            # its own history
        await rig.sessions.poll_once(); await rig.sessions.poll_once(its(A))  # each list read
        rows = {row.key: row for row in rig.sessions.shown_rows()}           # four sessions
        rig.transcripts_reader.write(rows[B].session_id, jsonl(PROMPT, ANSWER))
        other.conversations.said[rows[its(B)].session_id] = Said(prompt=True, turns=2)
        went_on: dict[str, bool] = {}                                        # whether the last read began at an answer
        for key in (B, its(B)):                                              # each history, its reads watched
            history = rig.backend.sources.of(key).conversations

            async def read(conversation, since=None, agent=None, key=key, asked=history.read):
                """The history's own read, whether it goes on from an answer kept."""
                went_on[key] = since is not None
                return await asked(conversation, since, agent)
            history.read = read
        seen = []

        async def look() -> None:
            """Both conversations read; what each read went on from."""
            assert [await rig.transcripts.turns(rows[key]) for key in (B, its(B))] == [2, 2]
            seen.append((went_on[B], went_on[its(B)]))
        await look(); await look()                                           # from the start, then on
        rig.cli.entries = [entry(A)]                                         # Claude Code's B ended
        await rig.sessions.poll_once(); await look()                         # the other's is as it was
        other.rows = (there(A),)                                             # and now the other's
        await rig.sessions.poll_once(its(A)); await look()
        return seen
    assert asyncio.run(body()) == [(False, False), (True, True), (False, True), (True, False)]
