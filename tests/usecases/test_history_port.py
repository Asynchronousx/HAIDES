"""Histories read through the port (`usecases/transcripts`, `usecases/record`): each session's own source is asked, a
CLI whose history cannot be read says «not known» and never «nothing», and a session with hundreds of subagents is
looked for once, not once for each.

Would catch: two accounts that hold one conversation id mixed up, a session of a CLI with no history drawn as calm or
its changes called «not the session's», a conversation of it dropped as gone, or a poll that costs a folder's listing
for each subagent.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # what is refused

from ade.model.claude.entry import row_from_entry                            # a session
from ade.model.conversation import Said, Subagent                            # what a history says
from ade.model.fork import JobFile                                           # a fork's parent, as its file names it
from ade.model.record import LOST, Entry, Record                             # a conversation not listed
from ade.model.source import LINE, Capabilities, full_row                    # what a CLI can do; a row's full key
from ade.usecases.changes import Changes                                     # who asks for the touched paths
from ade.usecases.record import Recorder                                     # the record of one source
from ade.usecases.sources import Sources                                     # the source of each row
from ade.usecases.transcripts import Transcripts                             # under test
from ade.usecases.view import ViewHub                                        # where the panels go
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.env import FakeEnv                                          # a made-up home
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.record_store import FakeRecordStore                         # what the last run kept
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.source import FakeConversations, FakeSource                 # a CLI that is not Claude Code
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.changes_rig import ROOT, DiffRig, edit, jsonl, ordinary  # a checkout and its changes
from tests.usecases.history_rig import claude, history                       # Claude Code over a reader; its history
from tests.usecases.rig import entry                                         # made-up entries

OTHER = "made-up"                                                            # the other source's id
PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up words"}}  # one turn of a person
SID = entry("0000000a")["sessionId"]                                         # one conversation id, held by both sources


def row(source: str = "", **fields):
    """A session of `source`, as the app holds it."""
    return full_row(source, row_from_entry(entry("0000000a", cwd=ROOT, **fields)))  # the same id in each


def built(reader, other: FakeSource) -> tuple[Transcripts, ViewHub]:
    """The use case over Claude Code and another source."""
    hub = ViewHub(FakeClock(), FakeSettingsStore(), FakeLog())               # the one view state
    return Transcripts(Sources({"": claude(reader), OTHER: other}), hub, FakeLog()), hub  # nothing read yet


def test_one_conversation_id_in_two_accounts_is_two_conversations():
    """Each session is told what its own account wrote, whoever was asked first: two Claude Code folders, one
    conversation copied from the one to the other and gone on there."""
    reader, second = FakeTranscriptReader(), FakeTranscriptReader()          # each its own files
    reader.write(SID, jsonl(PROMPT, PROMPT))                                 # two turns in the one
    page = {"type": "frame-link", "frameUrl": "https://example.invalid/p", "title": "a page"}  # published in the other
    mode = {"type": "permission-mode", "permissionMode": "plan"}             # and its mode
    second.write(SID, jsonl(PROMPT, PROMPT, PROMPT, page, mode) + b"{not json\n")  # three turns, and a bad line
    use, _hub = built(reader, FakeSource(OTHER, conversations=history(second)))  # both

    async def go():
        """Every way round."""
        assert (await use.turns(row()), await use.turns(row(OTHER)), await use.turns(row())) == (2, 3, 2)  # its own
        assert (await use.artifacts(row()), len(await use.artifacts(row(OTHER)))) == ((), 1)  # no page of the other
        assert (await use.permission_mode(row()), await use.permission_mode(row(OTHER))) == (None, "plan")
        assert use.problem(row()) is None and use.problem(row(OTHER)) is not None  # the bad line is the other's
    asyncio.run(go())                                                        # one loop


def test_a_cli_with_no_history_says_not_known_and_shows_nothing():
    """No answer is made up: whether it was prompted, how far it went and what it touched are not known; there is no
    page, no subagent, no cover."""
    use, hub = built(FakeTranscriptReader(), FakeSource(OTHER))              # it has no history at all
    asleep = row(OTHER, pid=None)                                            # a session that does not run

    async def go():
        """Every question once."""
        assert await use.has_prompt(asleep) is None and await use.turns(asleep) is None  # not known
        assert await use.touched_paths(asleep, ROOT) is None                 # not known, which is not «none»
        assert (await use.worked(asleep), await use.artifacts(asleep), await use.subagents(asleep)) == ((), (), ())
        assert await use.permission_mode(asleep) is None and use.problem(asleep) is None  # nothing said
        with pytest.raises(LookupError, match=r"made-up/0000000a has no subagent 'a1'"):  # by the key a person sees
            await use.subagent_items(asleep, "a1")
        await use.follow(asleep)                                             # selected
        panels = hub.state()["panels"]                                       # what a page draws
        assert (panels["artifacts"], panels["strip"], panels["cover"]) == ([], [], [])  # empty, and no failure
    asyncio.run(go())                                                        # one loop


def test_changes_beside_a_cli_that_names_no_file_are_nobody_s_and_uncounted():
    """The checkout's changes are all drawn, none is called the session's, and its row counts none rather than zero."""
    rig = DiffRig()                                                          # a checkout
    rig.repository(ordinary(b"a.py", b".M"), numstat=b"3\t1\ta.py\0")        # one change in it
    rig.transcripts = Transcripts(Sources({"": claude(rig.reader), OTHER: FakeSource(OTHER)}), rig.hub, rig.log)
    rig.changes = Changes(rig.git, rig.fs, rig.watch, rig.transcripts, rig.clock, rig.hub, rig.log)  # over both
    rig.reader.write(SID, jsonl(edit(f"{ROOT}/a.py", ROOT)))                 # Claude Code's session wrote it

    async def go(session):
        """The Diff tab of a session, and its row's numbers."""
        rig.select(session)                                                  # the person's click
        await rig.changes.refresh(session)                                   # read now
        panel = rig.diff_panel()                                             # as pushed
        return [f["path"] for f in panel["first"]], [f["path"] for f in panel["second"]], rig.changes.counts(session)
    assert asyncio.run(go(row(OTHER))) == ([], ["a.py"], None)               # a change, and no word of whose
    first, second, counts = asyncio.run(go(row()))                           # the session that wrote it
    assert (first, second, counts.added) == (["a.py"], [], 3)                # its own, counted


def test_a_session_with_many_subagents_is_looked_for_once_a_read():
    """One poll of the selected session: its transcript is found once for its pages and once for its subagents, whose
    folder is listed once, whatever their number; then each file is read from where it stopped, never again whole."""
    reader, asked = FakeTranscriptReader(), {"find_transcript": 0, "subagent_files": 0, "read_from": 0}  # counted
    sizes: list[int] = []                                                    # how much each read gave
    path = reader.write(SID, jsonl(PROMPT))                                  # the conversation
    for n in range(40):                                                      # many helpers
        reader.add_subagent(path, f"a{n:02}", jsonl(PROMPT), {"agentType": "Explore"})  # each with a file

    def counted(name):
        """The fake's own method, each call counted."""
        method = getattr(reader, name)                                       # as it is

        async def call(*args):
            """One more call."""
            asked[name] += 1                                                 # counted
            found = await method(*args)                                      # as served
            sizes.extend([len(found[0])] if name == "read_from" else [])     # a piece's length
            return found
        return call
    for name in asked:                                                       # each way to the disk
        setattr(reader, name, counted(name))                                 # asked through the counter
    use, hub = built(reader, FakeSource(OTHER))                              # Claude Code's session is the one read
    asyncio.run(use.refresh(row()))                                          # as a poll does
    assert len(hub.state()["panels"]["strip"]) == 40                         # all drawn
    assert asked == {"find_transcript": 2, "subagent_files": 1, "read_from": 41}  # never once for each
    sizes.clear()                                                            # the next poll's alone
    asyncio.run(use.refresh(row()))                                          # nothing was added
    assert sizes == [0] * 41                                                 # and nothing is read twice


def test_two_that_ask_at_once_read_a_new_conversation_once():
    """A conversation nobody has read yet, asked about by the list and by the counts together: the second waits and
    reads what was added since, not the whole file again."""
    reader, sizes = FakeTranscriptReader(), []                               # the pieces read
    reader.write(SID, jsonl(PROMPT, PROMPT))                                 # two turns
    read = reader.read_from                                                  # the fake's own

    async def slow(path, offset):
        """The same read, after the others had their turn."""
        await asyncio.sleep(0)                                               # the other asks meanwhile
        data, end = await read(path, offset)                                 # as served
        sizes.append(len(data))                                              # how much
        return data, end
    reader.read_from = slow                                                  # for this reader
    use, _hub = built(reader, FakeSource(OTHER))                             # Claude Code's session

    async def go():
        """Both at once."""
        return await asyncio.gather(use.turns(row()), use.has_prompt(row()), use.worked(row()))
    assert asyncio.run(go()) == [2, True, ()]                                # each line counted once
    assert sizes == [len(jsonl(PROMPT, PROMPT)), 0, 0]                       # the file once, then nothing more


def test_the_record_of_a_cli_with_no_history_proves_nothing_gone(tmp_path):
    """A session of it that is not listed any more stays, asleep: with nothing to look at, nothing says that its
    conversation is gone; it has no first prompt, no past conversation to offer, and no fork of it joins."""
    lost = Entry(SID, "0000000a", None, "background", "made-up", None, ROOT, 1, 1.0, LOST, None)  # asleep
    source = FakeSource(OTHER, can=Capabilities(LINE))                       # no history, no fork's parent
    log = FakeLog()                                                          # what it says of it
    record = Recorder(FakeRecordStore(Record(None, {SID: lost})), source, FakeEnv(tmp_path), FakeClock(), log)

    async def as_given(path: str) -> str:
        """No link."""
        return path                                                          # as given

    async def go():
        """A start, a whole read, and each question of the history."""
        await record.load()                                                  # what the last run kept
        await record.merge([], whole=True)                                   # nothing listed; the prune follows
        assert record.entry(SID) == lost and log.events == []                # kept, and nothing failed
        assert await record.first_prompt(SID) is None and not await record.unwritten(SID, [SID])  # not known
        assert await record.resumable(ROOT, set(), as_given) == {"rows": [], "note": ""}  # none offered
        await record.merge([row_from_entry(entry("0000000b"))], whole=True)  # a new session beside it
        assert record.revealed() == frozenset()                              # taken for nobody's fork
    asyncio.run(go())                                                        # one loop


def test_the_record_asks_its_own_source_where_its_history_is(tmp_path):
    """A record with no folder takes its source's, not the one Claude Code uses; and only that folder's silence makes a
    conversation gone."""
    listed, gone = row_from_entry(entry("0000000b")), "00000000-0000-4000-8000-00000000dead"  # one listed, one not
    history = FakeConversations(folder="/account/two")                       # another account's folder
    history.said[listed.session_id] = Said()                                 # written there; the other is not
    source = FakeSource(OTHER, can=Capabilities(LINE, conversation=True), conversations=history)  # its history

    def record(folder):
        """The record of a last run over `folder`, holding both."""
        entries = {sid: Entry(sid, key, None, "background", "made-up", None, ROOT, 1, 1.0, LOST, None)
                   for sid, key in ((listed.session_id, listed.key), (gone, "0000000c"))}  # both asleep
        store = FakeRecordStore(Record(folder, entries))                     # as the last run left it
        return Recorder(store, source, FakeEnv(tmp_path), FakeClock(), FakeLog()), store

    async def go(folder):
        """A start and one whole read; what is kept, and under which folder it is written."""
        kept, store = record(folder)
        await kept.load()                                                    # read back
        await kept.merge([listed], whole=True)                               # one is listed: its folder is seen
        return sorted(store.record.entries), store.record.folder
    assert asyncio.run(go(None)) == ([listed.session_id], "/account/two")    # taken, vouched for, and one is gone
    assert asyncio.run(go("/account/one")) == (sorted([listed.session_id, gone]), "/account/one")  # proves nothing


def test_a_fork_in_another_account_joins_by_that_account_s_word(tmp_path):
    """The job file of a new session is asked under the key its source knows; the fork is taken in under the app's."""
    history = FakeConversations()                                            # the account's files, by its own keys
    history.parents["0000000b"] = JobFile(SID)                               # the new one was copied from the first
    can = Capabilities(LINE, conversation=True, fork_parent=True)            # it names a fork's parent
    source = FakeSource(OTHER, can=can, conversations=history)               # that account
    record = Recorder(None, source, FakeEnv(tmp_path), FakeClock(), FakeLog())  # its own record
    fork = full_row(OTHER, row_from_entry(entry("0000000b", cwd=ROOT, name="made-up fork")))  # as the app holds it

    async def go():
        """The first one made own, then the second listed beside it."""
        await record.merge([row(OTHER)], whole=True)                         # the run's first whole read
        await record.mark([row(OTHER)])                                      # the app's own
        await record.merge([row(OTHER), fork], whole=True)                   # the fork shows
        return record.revealed(), record.entry(fork.session_id).label
    assert asyncio.run(go()) == ({f"{OTHER}/0000000b"}, "made-up text 0000000a - Fork")  # own, under its label


def test_what_a_view_of_another_account_took_is_named_as_the_app_names_it(tmp_path):
    """A session dispatched from the view: own from the read that lists it, and the one the view's end selects."""
    record = Recorder(None, FakeSource(OTHER), FakeEnv(tmp_path), FakeClock(), FakeLog(), lambda *_: frozenset())
    fresh = full_row(OTHER, row_from_entry(entry("0000000b", cwd=ROOT)))     # as the app holds it

    async def go():
        """The list before the view, the view, the list with one more."""
        await record.merge([row(OTHER)], whole=True)                         # its baseline: a stranger there
        record.claim_view(lambda: True)                                      # open from now on
        await record.merge([row(OTHER), fresh], whole=True)                  # dispatched from it
        return record.claimed_since_view(), record.revealed()
    assert asyncio.run(go()) == ((f"{OTHER}/0000000b",), {f"{OTHER}/0000000b"})  # never the stranger


def test_a_subagent_s_view_is_its_own_words():
    """The one asked for is read, by its id, from the session's own source."""
    said = FakeConversations()                                               # the other source's history
    said.helpers[SID] = (Subagent("a1", "Explore", "", False, None, "one"), Subagent("a2", "", "", True, None, "two"))
    said.pieces[(SID, "a2")] = ("the second's words",)                       # what it said
    use, _hub = built(FakeTranscriptReader(), FakeSource(OTHER, conversations=said))  # both
    assert asyncio.run(use.subagent_items(row(OTHER), "a2")) == ("the second's words",)  # not the first's
