"""Whose a changed file is (`usecases.changes`), as people met it on their own computers: in one folder a session changed
`notes.md`, and the row of another one, which had read that file and was refused to edit it, showed the change as its own.
The pairing of a call with its answer is tested in `test_worked_paths.py`."""
import asyncio                                                               # the use case is async
import json                                                                  # lines as written

import pytest                                                                # a refusal, and a question that stands

from ade import launcher                                                     # the real wiring
from ade.model.source import DEFAULT, full_row                               # Claude Code's source; a row of another
from ade.model.view import select                                            # the person's click
from ade.usecases.changes import Changes                                     # under test
from ade.usecases.sources import Sources                                     # whose a row is
from ade.usecases.transcripts import Transcripts                             # what a conversation says
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # a fake for every adapter
from tests.fakes.scenes import diff                                          # a checkout, its git, its session
from tests.fakes.source import FakeSource                                    # another CLI
from tests.unit.model.test_worked_paths import call, result                  # one tool's call, and its answer
from tests.usecases.changes_rig import ROOT, STATUS, DiffRig, ordinary       # a checkout and its changes
from tests.usecases.history_rig import claude                                # Claude Code's history over a reader

NOTES, HELLO, BOOK = f"{ROOT}/notes.md", f"{ROOT}/hello.py", f"{ROOT}/book.ipynb"  # the changed files
ONE, THREE = "0000000a", "0000000c"                                          # the two sessions
READ, ASKED = call("t1", "Read", file_path=NOTES), call("t2", "Edit", file_path=NOTES)  # what the third one did


def written(*lines: dict) -> bytes:
    """These lines and no other, as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # each ended


def rig_of(**talks: list) -> DiffRig:
    """A checkout with three changed files, and what each session said, by its row's id."""
    rig = DiffRig()                                                          # in memory
    rig.repository(ordinary(b"notes.md"), ordinary(b"hello.py"), ordinary(b"book.ipynb"),
                   numstat=b"1\t0\tnotes.md\x002\t0\thello.py\x004\t0\tbook.ipynb\x00")
    for name, lines in talks.items():                                        # each one's conversation
        rig.reader.write(rig.session(name.removeprefix("s")).session_id, written(*lines))  # as Claude Code keeps it
    return rig


def shown(rig: DiffRig, row) -> tuple:
    """The first group and the others of the Diff tab as drawn, and the row's count."""
    panel, counts = rig.diff_panel(), rig.changes.counts(row)                # as pushed; as kept
    return ([f["path"] for f in panel["first"]], [f["path"] for f in panel["second"]],
            None if counts is None else counts.added)                        # `+n`; None: not known


def seen(rig: DiffRig, id: str) -> tuple:
    """`shown` of a session once it is selected and read."""
    row = rig.session(id)                                                    # as the list has it
    rig.select(row)                                                          # looked at
    asyncio.run(rig.changes.refresh(row))                                    # an event, or the tick
    return shown(rig, row)


@pytest.mark.parametrize("answer", [[], [result("t2", error=True)]], ids=["it still asks", "it was refused"])
def test_a_file_that_a_session_read_and_may_not_write_is_not_its_own(answer):
    # Catches: «+1» on the row of a session that changed nothing, and `notes.md` in the first group of its Diff tab, because
    # it had asked to edit the file; or the same file missing from those of the session that wrote it.
    one = [call("t1", "Write", file_path=NOTES), result("t1"), call("t2", "NotebookEdit", notebook_path=BOOK), result("t2")]
    rig = rig_of(s0000000a=one, s0000000c=[READ, result("t1"), ASKED, *answer])
    assert seen(rig, THREE) == ([], ["notes.md", "hello.py", "book.ipynb"], 0)  # nothing of it is its own
    assert seen(rig, ONE) == (["notes.md", "book.ipynb"], ["hello.py"], 5)   # what its tools wrote, a notebook as well


def test_what_a_command_changed_stands_under_the_other_changes():
    # Catches: the guide saying something else than the app does: a command names no file, so its change is no session's.
    rig = rig_of(s0000000a=[call("t1", "Bash", command="sed -i s/a/b/ notes.md"), result("t1")])
    assert seen(rig, ONE) == ([], ["notes.md", "hello.py", "book.ipynb"], 0)  # all three, uncounted


def test_an_answer_that_comes_after_the_files_own_change_moves_it_at_the_next_poll():
    # Catches: a file that a session has just written left under the other changes until something else changes on the disk,
    # because a hook ran between the write and the answer to the call; or git asked at every poll with nothing new.
    rig = rig_of(s0000000a=[call("t1", "Edit", file_path=HELLO)])            # written, the hook still runs
    row = rig.session(ONE)                                                   # the one looked at

    async def go() -> list:
        """What is drawn after the change's own read, after a poll with nothing new, after the answer, and at rest."""
        rig.select(row)                                                      # looked at
        await rig.changes.follow(row)                                        # as the file's change is read
        for _ in range(40):                                                  # and once more, when its watcher runs
            await asyncio.sleep(0)
        drawn = []                                                           # each time: the tab, and git's calls so far
        for more in ((), (result("t1"),), ()):                               # nothing new; the answer; nothing new
            await rig.changes.polled(row)                                    # what the poll tells its listeners
            drawn.append((shown(rig, row), len(rig.git.calls)))              # as it stands
            rig.reader.append(path, written(*more))                          # written after that
            await rig.transcripts.refresh(row)                               # the next poll reads on
        await rig.changes.polled(row), await rig.changes.polled(None)        # and once more; with nothing selected
        drawn.append((shown(rig, row), len(rig.git.calls)))                  # the same
        rig.changes.let_go(), await rig.changes.follow(None)                 # its watcher ends
        return drawn
    path = next(iter(rig.reader.files))                                      # its transcript
    waiting, before, after, rest = asyncio.run(go())                         # the four moments
    assert waiting == before and waiting[0] == ([], ["notes.md", "hello.py", "book.ipynb"], 0)  # not its own yet
    assert after[0] == (["hello.py"], ["notes.md", "book.ipynb"], 2) and after[1] > before[1]  # read again: it is
    assert rest == after                                                     # nothing is asked with nothing new


def test_a_poll_during_the_first_read_does_not_ask_git_a_second_time():
    # Catches: a session with a long conversation, just selected, whose folder is looked at twice: the poll that comes while
    # the first read still waits finds files written, and none known to the tab yet.
    async def go(polls: int) -> tuple:
        """How often git is asked what changed when the row is selected and so many polls come meanwhile; its count."""
        rig = rig_of(s0000000a=[call("t1", "Edit", file_path=HELLO), result("t1")])  # one file is its own
        row, touched = rig.session(ONE), rig.transcripts.touched_paths       # the one looked at; as it is
        read, goes_on = asyncio.Event(), asyncio.Event()                     # the conversation is read; the rest may follow

        async def slow(*given):
            """The touched paths, given only once the poll has come."""
            found = await touched(*given)                                    # read: it is known from here on
            read.set(), await goes_on.wait()                                 # a long one takes its time
            return found
        rig.transcripts.touched_paths = slow                                 # the use case calls it by attribute
        rig.select(row)                                                      # looked at
        first = asyncio.create_task(rig.changes.follow(row))                 # its first read
        await read.wait()                                                    # under way
        beside = [asyncio.create_task(rig.changes.polled(row)) for _ in range(polls)]  # the polls come
        await asyncio.sleep(0), goes_on.set()                                # and look before the first read is done
        await asyncio.gather(first, *beside)                                 # all end
        found = sum(call[1] == STATUS[0] for call in rig.git.calls), rig.changes.counts(row).added  # once a read
        rig.changes.let_go(), await rig.changes.follow(None)                 # its watcher ends
        return found
    assert asyncio.run(go(1)) == asyncio.run(go(0)) and asyncio.run(go(1))[1] == 2  # no more than alone; it knows the file


def test_the_app_reads_the_tab_again_by_itself_once_the_answer_is_there(tmp_path):
    # Catches: the poll's listener written and never joined to the polls: the case above, in the app as it is put together.
    async def go() -> list:
        """The first group and the row's count after an edit with no answer yet, and after its answer."""
        adapters, drawn = fake_adapters(tmp_path, home=FIXTURE_HOME), []     # the clock stands still
        diff.prepare(adapters, tmp_path)                                     # its folder has nine changed files
        backend = launcher.build(adapters)                                   # as the app is
        await launcher.start(backend)                                        # one read of the list
        backend.hub.apply(lambda view: select(view, "0000000d"))             # the session of that folder
        path = next(p for p in adapters.transcripts.files if p.stem == diff.SESSION)  # its transcript
        for line in (call("t9", "Edit", file_path=f"{diff.GUIDE}/README.md"), result("t9")):  # the call; the answer
            adapters.transcripts.append(path, written(line))                 # as it is written
            await backend.sessions.poll_once(), await backend.sessions.poll_once()  # one reads; the next draws the row
            state = backend.hub.state()                                      # as a page has it
            row = next(r for r in state["rows"] if r["key"] == "0000000d")   # its line in the list
            drawn.append((sorted(f["path"] for f in state["panels"]["diff"]["first"]), row["counts"]))
        await launcher.stop(backend)                                         # its timers and its watcher end
        return drawn
    before, after = asyncio.run(go())                                        # the two moments
    assert "README.md" not in before[0] and after[0] == sorted(["README.md", *before[0]])  # it moved up
    assert (before[1], after[1]) == ({"added": 80, "removed": 48}, {"added": 83, "removed": 48})  # with its three lines


def test_a_cli_that_names_no_file_has_no_count_and_is_asked_nothing_at_a_poll():
    # Catches: a rule of Claude Code's applied to a CLI by its name, or a count of zero, which says «changed nothing», beside
    # one whose files are not known.
    rig = rig_of(s0000000a=[call("t1", "Edit", file_path=NOTES), result("t1")])  # Claude Code's session of that folder
    rig.transcripts = Transcripts(Sources({DEFAULT: claude(rig.reader), "made-up": FakeSource("made-up")}), rig.hub, rig.log)
    rig.changes = Changes(rig.git, rig.fs, rig.watch, rig.transcripts, rig.clock, rig.hub, rig.log)  # over both
    row = full_row("made-up", rig.session(ONE))                              # the other CLI's, in the same folder

    async def go() -> tuple:
        """The tab after its first read, and git's calls that a poll adds."""
        rig.select(row)                                                      # looked at
        await rig.changes.follow(row)                                        # read
        asked = len(rig.git.calls)                                           # so far
        await rig.changes.polled(row)                                        # a poll
        found = shown(rig, row), len(rig.git.calls) - asked                  # as drawn
        rig.changes.let_go(), await rig.changes.follow(None)                 # its watcher ends
        return found
    assert asyncio.run(go()) == (([], ["notes.md", "hello.py", "book.ipynb"], None), 0)  # not known, which is not none
    assert seen(rig, ONE) == (["notes.md"], ["hello.py", "book.ipynb"], 1)   # Claude Code's beside it: its own
