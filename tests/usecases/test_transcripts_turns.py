"""`Transcripts.turns(row)`: the `user` and `assistant` lines of the row's conversation, kept per file
and merged piece by piece as every other fact; the same read `has_prompt` makes. Expected values written out.
"""
import asyncio                                                               # the use case is async
import json                                                                  # lines as written

from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the panels go
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # made-up entries

SID = "00000000-0000-4000-8000-00000000000a"                                 # the row's conversation (rig.entry)
ROW = row_from_entry(entry("0000000a", state="blocked", status="idle"))      # a question, maybe
PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}}
ANSWER = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up?"}]}}
SYSTEM = {"type": "system", "subtype": "away_summary", "content": "made-up summary"}


def jsonl(*lines) -> bytes:
    """Lines as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # JSON lines


def use() -> tuple[FakeTranscriptReader, Transcripts, FakeLog]:
    """A reader, the use case over it, its log."""
    reader, log = FakeTranscriptReader(), FakeLog()                          # in memory
    return reader, Transcripts(over(reader), ViewHub(FakeClock(), FakeSettingsStore(), FakeLog()), log), log


def test_turns_follow_the_file_as_it_grows_a_cut_line_waits():
    # Catches: a count made once and never again, a cut line counted twice, or a `system` line counted.
    async def body():
        reader, transcripts, _log = use()
        assert await transcripts.turns(ROW) is None                          # no conversation yet: nothing to mark
        whole = jsonl(PROMPT, ANSWER)                                        # two turns
        path = reader.write(SID, whole[:-10])                                # the second cut in the middle
        first = await transcripts.turns(ROW)
        reader.append(path, whole[-10:] + jsonl(SYSTEM))                     # its end, and a line nobody answered
        second = await transcripts.turns(ROW)
        reader.append(path, jsonl(PROMPT))                                   # the person answered
        return first, second, await transcripts.turns(ROW), await transcripts.has_prompt(ROW)
    assert asyncio.run(body()) == (1, 2, 3, True)


def test_none_when_the_row_names_no_conversation_or_its_file_cannot_be_read():
    # Catches: a row marked against a conversation that cannot be read (a guess), or a crash of the poll.
    async def body():
        reader, transcripts, log = use()
        no_id = row_from_entry(entry("0000000b", sessionId=None))           # no conversation named
        bad = row_from_entry(entry("0000000c", sessionId="../escape"))       # not one name: refused by the reader
        return await transcripts.turns(no_id), await transcripts.turns(bad), [e[0] for e in log.events]
    assert asyncio.run(body()) == (None, None, ["transcript.unreadable"])
