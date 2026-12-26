"""The new-session panel's past conversations, read (`resumable`), over the fakes: exactly the chosen folder's, once
each, newest first, the hidden one marked, the refused one counted in words; over the bound the dim line says how many
older files were not searched; nothing is written, and nothing is resumed by a listing, a selection or an outside
caller. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.resumable import RESUMABLE_READ_MAX                           # the bound, by name
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from ade.usecases.record import Recorder                                     # the reader's holder
from tests.fakes.clock import FakeClock                                      # instants
from tests.fakes.env import FakeEnv                                          # a made-up home
from tests.fakes.log import FakeLog                                          # events
from tests.usecases.history_rig import claude                                # Claude Code over the case's reader
from tests.usecases.resume_rig import (HID, LINKED, NEW, OLD, TWICE, folder_rig, line, listing,  # the folder's case
                                       resumed)
from tests.usecases.rig import Rig, entry                                    # a plain rig

OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # another program


def test_the_panel_lists_exactly_the_folders_past_conversations_once_each_newest_first(tmp_path):
    # Catches: a conversation a running row holds offered (a copy would start), another folder's, a subagent's, one
    # with no prompt, one present in two project folders listed twice, one started through the home's link missed,
    # the hidden one not marked, or the refused one dropped in silence.
    async def case():
        rig, folder = await folder_rig(tmp_path)
        return await listing(rig, folder)
    answer = asyncio.run(case())
    assert answer["ok"] is True, answer
    rows = answer["result"]["rows"]                                          # as the panel draws them
    assert [r["session_id"] for r in rows] == [NEW, LINKED, TWICE, HID, OLD]  # newest first, once each
    assert rows[0] == {"session_id": NEW, "name": "00000a08", "folder": "garden", "since": "2h ago",
                       "prompt": "made-up newest question", "mark": ""}
    assert rows[3] == {"session_id": HID, "name": "made-up label", "folder": "garden", "since": "",
                       "prompt": "made-up hidden question", "mark": "hidden"}
    assert rows[1]["folder"] == "garden" and rows[1]["prompt"] == "made-up question through the link"
    assert answer["result"]["note"] == "1 could not be read"                 # the refused one, in words


def test_over_the_bound_the_dim_line_says_how_many_older_files_were_not_searched(tmp_path):
    # Catches: a folder used rarely that lists nothing with no word (the newest files of other folders took the
    # bound), or files past the bound read anyway.
    async def case():
        rig = Rig(tmp_path, [entry("00000001", cwd="/home/user/project-1")])  # one row elsewhere
        reader = rig.transcripts_reader                                      # the fake transcripts
        reader.write("00000000-0000-4000-8000-0000000000aa", line("/home/user/p", "made-up rare question"), "-p")
        for n in range(RESUMABLE_READ_MAX + 7):                              # newer files of another folder
            reader.write(f"00000000-0000-4000-8000-{n:012x}", line("/home/user/project-2", "made-up words"), "-two")
        await rig.sessions.poll_once()                                       # the list read
        answer = await listing(rig, "/home/user/p")                          # the rare folder
        return answer, len(reader.started)                                   # and how many starts were read
    answer, reads = asyncio.run(case())
    assert answer == {"ok": True, "result": {"rows": [], "note": "8 older files not searched"}}  # 7 + the rare one
    assert RESUMABLE_READ_MAX == 500 and reads == 500                        # the bound, and no more


def test_at_fifty_rows_the_search_stops_and_says_what_it_left(tmp_path):
    # Catches: every file read once the list is full, or the rest left unsaid.
    async def case():
        rig = Rig(tmp_path, [])                                              # nothing listed
        for n in range(60):                                                  # sixty of this folder
            rig.transcripts_reader.write(f"00000000-0000-4000-8000-{n:012x}", line("/home/user/p", f"q {n}"), "-p")
        await rig.sessions.poll_once()                                       # the list read
        answer = await listing(rig, "/home/user/p")                          # the folder
        return answer, len(rig.transcripts_reader.started)                   # and the reads
    answer, reads = asyncio.run(case())
    rows = answer["result"]["rows"]                                          # the newest fifty
    assert len(rows) == 50 and rows[0]["prompt"] == "q 59" and rows[-1]["prompt"] == "q 10"
    assert answer["result"]["note"] == "10 older files not searched" and reads == 50


def test_nothing_is_written_and_nothing_resumed_by_a_listing_a_selection_or_an_outside_caller(tmp_path):
    # Catches: a transcript changed by a read, a resume started by the panel's opening or by an arrow, or either
    # command reachable from another program (the listing reads any conversation's opening words).
    async def case():
        rig, folder = await folder_rig(tmp_path)
        before = dict(rig.transcripts_reader.files)                          # every transcript as written
        await listing(rig, folder)                                           # the panel opened
        await rig.table.call("select", {"session": "00000001"}, PAGE_CALLER)  # an arrow onto a row
        await rig.settle()
        outside = [await listing(rig, folder, OUTSIDE),
                   await rig.table.call("resume", {"session_id": NEW, "folder": folder}, OUTSIDE)]
        return rig, before, outside
    rig, before, outside = asyncio.run(case())
    assert rig.transcripts_reader.files == before                            # nothing written, nothing added
    assert resumed(rig) == []                                                # no resume line at all
    assert outside == [{"ok": False, "error": "resumable: only the person does this, in HAIDES's window"},
                       {"ok": False, "error": "resume: only the person does this, in HAIDES's window"}]


def test_a_missing_config_folder_is_said_never_drawn_as_none(tmp_path):
    # Catches: a wrong CLAUDE_CONFIG_DIR answered as an empty list.
    class Missing:
        """A reader whose config folder is gone."""

        async def newest_transcripts(self, limit):
            """As the real one raises."""
            raise FileNotFoundError(2, "Claude Code's config directory is missing", "/made-up/config")

    async def as_given(path: str) -> str:
        """No link."""
        return path                                                          # as given

    record = Recorder(None, claude(Missing()), FakeEnv(tmp_path), FakeClock(), FakeLog())  # in memory
    try:
        asyncio.run(record.resumable("/home/user/p", set(), as_given))       # one listing
    except FileNotFoundError as error:                                       # raised, so the table says it
        assert "config directory is missing" in str(error)
    else:
        raise AssertionError("a missing config folder was read as none")
