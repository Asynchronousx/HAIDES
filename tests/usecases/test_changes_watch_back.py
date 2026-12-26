"""A watch that is lost (the system lets one account watch only so much at a time) is made up for and taken up again:
Files and the Diff tab are both read again on the clock, the tab says so in plain words, and about every minute while
somebody can look the watch is tried again, one try at a time, until it is back; then the note and the poll go.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # each reason

from ade.model.settings import COUNTS_TICK_S, WATCH_AGAIN_S                  # the slow poll; the tries
from ade.model.tree import MODIFIED, FsEvent                                 # one change
from ade.model.watch_note import lost                                        # what is said
from tests.usecases.changes_rig import NUMSTAT, ROOT, DiffRig, file_state    # the fakes; git's lines
from tests.usecases.test_changes_start import held_rig, recorded, settle     # a checkout; the tree's feed

BOTH = "Files and the Diff tab are read again every 10 s"                    # what goes on meanwhile
AGAIN = "and the watch is tried again every 60 s"                            # and what comes
FULL = "the watcher cannot start on ['/home/user/p']: Error creating recommended watcher: Too many open files (os error 24)"


async def refused(rig: DiffRig, looked_at: bool = True):
    """A session followed while the system lets nobody watch any more."""
    rig.watch.held.set()                                                     # answers at once
    rig.watch.fail = FULL
    row = rig.session()
    rig.select(row)
    rig.changes.visible(looked_at)                                           # a window is there, or none
    await rig.changes.follow(row)
    await settle()
    return row


async def on(rig: DiffRig, seconds: float) -> None:
    """The app goes on for so long, one slow tick after the other."""
    for _tick in range(round(seconds / COUNTS_TICK_S)):
        await rig.clock.advance(COUNTS_TICK_S); await settle()


def test_while_the_watch_is_missing_the_tree_is_read_again_too():
    # Catches: a file made or deleted meanwhile that Files does not show, while the Diff tab goes on.
    async def body():
        rig = held_rig(); fed = recorded(rig)
        row = await refused(rig)
        fed.clear(); await on(rig, 2 * COUNTS_TICK_S)
        return row.key, fed, rig.diff_panel()["notes"]
    key, fed, notes = asyncio.run(body())
    assert fed == [(key, ())] * 2                                            # everything listed, at each tick
    assert notes[0]["message"] == f"too many programs watch files at once on this computer: {BOTH}, {AGAIN}"
    assert "fs.inotify.max_user_instances" in notes[0]["raw"] and FULL in notes[0]["raw"]  # the way out, on hover


def test_the_watch_is_taken_up_again_by_itself_and_the_note_goes():
    # Catches: a slow poll that stays until another session is chosen; a poll left beside the watch that is back.
    async def body():
        rig = held_rig(); fed = recorded(rig)
        await refused(rig)
        await on(rig, 3 * WATCH_AGAIN_S); tries = rig.watch.starts           # still no place: quietly
        said = [kind for kind, _ in rig.log.events if kind.startswith("watch.")]
        rig.watch.fail = None; await on(rig, WATCH_AGAIN_S)                  # another program ended
        back = rig.diff_panel()["notes"], rig.watch.live, rig.watch.starts
        rig.git.answer(*NUMSTAT, stdout=b"9\t1\tsrc/a.py\x00")
        fed.clear(); version = rig.diff_panel()["version"]
        await on(rig, 3 * WATCH_AGAIN_S)                                     # no poll, no try any more
        return tries, said, back, fed, rig.diff_panel()["version"] - version, rig.watch.starts
    tries, said, back, fed, moved, starts = asyncio.run(body())
    assert tries == 4 and said == ["watch.unavailable"]                      # the first, one a minute; logged once
    assert back == ([], 1, 5) and fed == [] and moved == 0 and starts == 5


def test_a_watch_taken_up_again_is_heard_and_one_lost_again_is_tried_again():
    # Catches: a watch that is back and hears nothing; a second loss that stays.
    async def body():
        rig = held_rig(); fed = recorded(rig)
        row = await refused(rig)
        for _time in range(2):                                               # back, and lost, twice
            rig.watch.fail = None; await on(rig, WATCH_AGAIN_S); fed.clear()
            rig.watch.push(FsEvent(MODIFIED, f"{ROOT}/src/a.py")); await settle()
            assert fed == [(row.key, (FsEvent(MODIFIED, f"{ROOT}/src/a.py"),))] and not rig.diff_panel()["notes"]
            rig.watch.fail = FULL; rig.watch.push_failure("the watcher stopped: made up"); await settle()
            assert AGAIN in rig.diff_panel()["notes"][0]["message"]          # said again
        await rig.changes.follow(None)
        return rig.watch.live
    assert asyncio.run(body()) == 0


def test_no_try_while_nobody_looks_none_beside_another_and_none_after_the_row_went():
    # Catches: helpers started behind a hidden window; tries that pile up while one hangs; one for a row let go.
    async def body():
        rig = held_rig()
        await refused(rig, looked_at=False)
        await on(rig, 5 * WATCH_AGAIN_S); hidden = rig.watch.starts          # nobody looks
        rig.changes.visible(True); rig.watch.held = asyncio.Event()          # the next one hangs
        await on(rig, 5 * WATCH_AGAIN_S); hung = rig.watch.starts, rig.watch.live
        await rig.changes.follow(None); gone = rig.watch.live                # the row goes: its try with it
        rig.git.calls.clear(); await on(rig, 5 * WATCH_AGAIN_S)
        return hidden, hung, gone, rig.watch.starts, rig.git.calls
    assert asyncio.run(body()) == (1, (2, 1), 0, 2, [])


def test_a_folder_too_large_is_not_counted_again_and_again():
    # Catches: a home folder walked every minute for a refusal that is known.
    async def body():
        rig = held_rig(); rig.watch.over_bound = {ROOT}
        rig.watch.held.set(); row = rig.session(); rig.select(row); rig.changes.visible(True)
        await rig.changes.follow(row); await settle()
        await on(rig, 5 * WATCH_AGAIN_S)
        return rig.watch.starts, rig.diff_panel()["notes"][0]["message"], rig.diff_panel()["second"]
    starts, said, second = asyncio.run(body())
    assert starts == 1 and said == f"this folder is too large to be watched: {BOTH}"
    assert second == [file_state("src/a.py", "modified", 3, 1)]


@pytest.mark.parametrize("why, host, limit", [
    (FULL, "linux", True), (FULL, "macos", False), ("made-up helper died", "linux", False),
    ('OS file watch limit reached. about ["/x"] (Error { kind: MaxFilesWatch, paths: ["/x"] })', "linux", True)])
def test_the_systems_limit_is_told_from_any_other_reason(why, host, limit):
    # Catches: a limit said as a fault of the checkout, or any fault said as the limit.
    said = lost(why, host)
    assert said.message.startswith("too many programs" if limit else "the checkout cannot be watched") and said.again
    assert said.raw.endswith(why) and BOTH in said.message and AGAIN in said.message
