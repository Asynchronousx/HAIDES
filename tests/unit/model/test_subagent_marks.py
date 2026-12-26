"""`model/subagent`: a strip entry's mark with its file's time, and the strip's order (a subagent can end with no
`finished` flag and must not read running days later). Every
expected value is written out here.
"""
import pytest                                                                # tables of cases

from ade.model import subagent                                               # under test
from ade.model.claude.subagent import from_meta                              # a meta file, in the model's words
from ade.model.settings import SUBAGENT_RUNNING_MAX_S                        # the bound
from ade.model.subagent import Mark, StripEntry                              # the records

NOW = 1_800_000_000.0                                                        # a made-up wall-clock instant
NO_FLAG = {"agentType": "Explore", "description": "made-up"}                 # never finished


def test_the_bound_is_the_plans():
    # Catches: fifteen minutes changed in passing.
    assert SUBAGENT_RUNNING_MAX_S == 900


@pytest.mark.parametrize("meta, alive, written, now, mark", [
    (NO_FLAG, True, NOW - 10, NOW, Mark.RUNNING),                            # written ten seconds ago
    (NO_FLAG, True, NOW - 900, NOW, Mark.RUNNING),                           # at the bound: still running
    (NO_FLAG, True, NOW - 901, NOW, Mark.ENDED),                             # over it: ended, flag or not
    (NO_FLAG, True, NOW - 3 * 86400, NOW, Mark.ENDED),                       # days ago (the real list's)
    (NO_FLAG, False, NOW - 10, NOW, Mark.ENDED),                             # its session's process gone
    ({"finished": True}, True, NOW - 10, NOW, Mark.DONE),                    # the flag: ✓ whatever its time
    ({"finished": True}, False, NOW - 3 * 86400, NOW, Mark.DONE),
    (NO_FLAG, True, NOW + 5, NOW, Mark.RUNNING),                             # a clock behind the disk's: written now
    (NO_FLAG, True, None, NOW, Mark.RUNNING),                                # no time known: the rule before
    (NO_FLAG, True, NOW - 3 * 86400, None, Mark.RUNNING),                    # no clock given: the rule before
    (NO_FLAG, False, None, None, Mark.ENDED),
])
def test_running_asks_a_file_written_within_the_bound(meta, alive, written, now, mark):
    # Catches: an old file read as running because no flag was ever written, a tick lost to the time,
    # or a caller with no clock whose marks change.
    assert subagent.strip_entry(from_meta("ag", meta, written), alive, now).mark is mark  # written out above


def test_running_first_by_id_then_the_others_newest_first():
    # Catches: running entries ordered by their time (a running file is written all the time: the line would
    # reshuffle at every poll, under the pointer), or ended ones in id order (the newest out of sight).
    entry = lambda agent, mark: StripEntry(agent, "Explore", f"made-up {agent}", mark)  # one entry
    pairs = [(entry("a3", Mark.ENDED), NOW - 7200), (entry("a9", Mark.RUNNING), NOW - 1),
             (entry("a1", Mark.DONE), NOW - 60), (entry("a5", Mark.RUNNING), NOW - 300),
             (entry("a2", Mark.ENDED), NOW - 7200), (entry("a4", Mark.ENDED), None)]  # in the reader's order
    assert [e.agent for e in subagent.strip_order(pairs)] == ["a5", "a9", "a4", "a1", "a2", "a3"]
    assert subagent.strip_order([]) == ()                                    # no subagent
