"""Colouring a file never blocks the loop: `Highlighter.tokens` on the loop takes, measured,
for a file's text (`usecases/tree.py`) and a file's diff (`usecases/_file_lines.py`): 208 ms for 150 KB, 1,590 ms for
1 MB, the size a shown file may have. Both run in a worker thread; on the scene `crowd`'s file of about 1 MB the
loop's 10 ms heartbeat is never 100 ms late. An answer for a file the pane left is dropped by the page.

What is exact (the work ran outside the loop's thread, the answer is right) is checked in the default
run; the heartbeat's lateness against its gate is a test of its own marked `timing` (a collector pause of ~45 ms lies
inside it, too thin a margin under another suite's load), run alone:
`.venv/bin/python -m pytest -q -m timing tests/usecases/test_colours_off_loop.py -s`.

The measure keeps the collector's work over what the run already holds out of it (`_beating`): with every test of
the tree collected, one full collection took over 100 ms and landed in the diff's measure (124 to 127 ms late, 26
to 29 ms with the collector off), so the timed files failed together and passed alone. The bound is unchanged.
"""
import asyncio                                                               # the use cases are async
import gc                                                                    # the collector, kept out of a measure
import threading                                                             # which thread coloured

import pytest                                                                # the `timing` marker

from ade import launcher                                                     # the real wiring
from ade.adapters.highlighter import Highlighter                             # the real colours
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.changes import Changes                                     # a file's diff
from tests.contract.test_watch_helper import Heartbeat                       # the loop's 10 ms beat
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.scenes import crowd                                         # the file of about 1 MB
from tests.usecases.changes_rig import STATUS, DiffRig, status, untracked    # C's rig, git's lines

LATE_MAX_S = 0.100                                                           # the gate of the colours
ATLAS_ROW = {"pid": 5101, "cwd": crowd.ATLAS, "kind": "interactive", "startedAt": 1794600000001,
             "sessionId": crowd.ATLAS_SID, "status": "idle"}                 # the row whose folder holds it


class Spied(Highlighter):
    """The real highlighter, keeping the thread each call ran in."""

    def __init__(self):
        """Nothing coloured yet."""
        self.threads: list[int] = []                                         # one per call

    def tokens(self, path, text):
        """The real colours, the thread noted."""
        self.threads.append(threading.get_ident())                           # where it ran
        return super().tokens(path, text)                                    # as the real one gives them


async def _beating(work, beat: bool):
    """`work()` awaited, with the loop's 10 ms heartbeat around it when `beat`: (the loop's thread, the answer, the
    worst lateness in seconds, or None without a heartbeat). With a heartbeat, what is garbage is collected first and
    what the run holds is set aside from the collector (`gc.freeze`) until the measure ends: the loop's lateness is
    then the work's, never a collection over the test run's own modules."""
    if beat:                                                                 # a measure of the loop
        gc.collect()                                                         # what is garbage now, gone before it
        gc.freeze()                                                          # what the run holds: not walked meanwhile
    try:                                                                     # set aside only for the measure
        heart = await Heartbeat.beating() if beat else None                  # on the loop from now on
        answer = await work()                                                # the work under test
        return threading.get_ident(), answer, (await heart.stop() if heart else None)
    finally:                                                                 # whatever the work did
        if beat:                                                             # set aside above
            gc.unfreeze()                                                    # the collector sees everything again


def text_coloured(tmp_path, beat: bool):
    """The scene's file of about 1 MB read for the pane: (the colours' threads, the loop's thread, the answer, the
    worst lateness)."""
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the fake app's defaults
    crowd.prepare(adapters, tmp_path)                                        # the scene: the file, the real colours
    adapters.highlighter = spied = Spied()                                   # the real colours, watched
    backend = launcher.build(adapters)                                       # the real wiring
    work = lambda: backend.tree.file_text(row_from_entry(ATLAS_ROW), "generated_tables.py")  # the pane's read
    return (spied.threads, *asyncio.run(_beating(work, beat)))


def diff_coloured(beat: bool):
    """The same file's lines as an untracked file of a checkout: (threads, the loop's thread, answer, lateness)."""
    rig, spied = DiffRig(), Spied()                                          # C's rig; the real colours, watched
    changes = Changes(rig.git, rig.fs, rig.watch, rig.transcripts, rig.clock, rig.hub, rig.log, spied)
    rig.repository()                                                         # a checkout
    rig.fs.add_file("generated_tables.py", crowd.big_file_text())            # about 1 MB, untracked
    rig.git.answer(*STATUS, "--", ":(literal)generated_tables.py", stdout=status(untracked(b"generated_tables.py")))
    work = lambda: changes.file_diff(rig.session(), "generated_tables.py")   # its lines, every one added
    return (spied.threads, *asyncio.run(_beating(work, beat)))


FIRST = [["keyword", "def"], ["", " "], ["name", "table_0"], ["", "(row):"]]  # the file's first line, coloured


def test_a_files_text_of_one_megabyte_is_coloured_off_the_loop(tmp_path):
    # Catches: the file pane colouring 1 MB on the loop (1,590 ms with nothing served: no terminal byte, no push).
    threads, loop_thread, answer, _late = text_coloured(tmp_path, beat=False)
    assert threads and loop_thread not in threads                            # coloured in a worker thread
    assert answer["lines"][0] == FIRST                                       # coloured
    assert not answer["cut"] and len(answer["lines"]) > 20_000               # the whole file


def test_a_files_diff_is_coloured_off_the_loop():
    # Catches: the Diff tab and the file pane colouring a large file's lines on the loop.
    threads, loop_thread, answer, _late = diff_coloured(beat=False)
    assert threads and loop_thread not in threads                            # coloured in a worker thread
    first = answer["lines"][0]                                               # the first added line
    assert (first["kind"], first["pieces"]) == ("+", FIRST)


@pytest.mark.timing
def test_the_loop_is_never_100_ms_late_while_a_files_text_is_coloured(tmp_path):
    # Catches (timed): the loop held while 1 MB is coloured (2,290 ms late with the colouring on the loop).
    _threads, _loop, _answer, worst = text_coloured(tmp_path, beat=True)
    print(f"heartbeat worst lateness while colouring the file's text: {worst * 1000:.1f} ms")
    assert worst < LATE_MAX_S, f"the loop was {worst * 1000:.0f} ms late"    # never stalled


@pytest.mark.timing
def test_the_loop_is_never_100_ms_late_while_a_files_diff_is_coloured():
    # Catches (timed): the loop held 100 ms or more while a large diff is coloured. Coloured on the loop, this diff
    # holds it about 75 ms where it was last measured, under the gate (its first measure, 144 ms, held a collection
    # too): that it is coloured off the loop is what the exact check above catches.
    _threads, _loop, _answer, worst = diff_coloured(beat=True)
    print(f"heartbeat worst lateness while colouring the file's diff: {worst * 1000:.1f} ms")
    assert worst < LATE_MAX_S, f"the loop was {worst * 1000:.0f} ms late"    # never stalled
