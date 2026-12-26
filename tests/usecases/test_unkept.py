"""The disk takes nothing of what the person changes in the list (it is full, or the folder is closed): the change is
there, and the window says that it is not saved, for as long as it is so."""
import asyncio                                                               # the start is async

from ade import launcher                                                     # the end
from tests.usecases.accounts_rig import done, rig_of, started                # one command of the page; the whole start
from tests.usecases.test_record import A, B                                   # two rows

FULL, NAME = "No space left on device", "Made-up name"                       # the system's words; a session's new name


def told(rig) -> list[str]:
    """What the window says of the app's files."""
    return [one["message"] for one in rig.hub.state()["settings"]["problems"]]


def named(rig) -> list[str | None]:
    """The names given by hand, as the disk has them."""
    return [one.label for one in rig.adapters.record.record.entries.values() if one.label]


def test_a_change_the_disk_does_not_take_is_said_until_it_does(tmp_path):
    """Once, with the system's own words, for a name and for a group alike; the log has each file's once."""
    # Catches: a rename, a pin or a hide that is shown, and gone at the next start, with no word of it anywhere: the log
    # stands on the same disk.
    async def case():
        rig = await started(rig_of(tmp_path, A, B))
        before = told(rig)
        rig.adapters.record.unwritable = rig.adapters.groups.unwritable = FULL  # the disk fills
        await done(rig, "rename", session=A, label=NAME)
        await done(rig, "group", session=A, name="Together", **{"with": B})
        for _ in range(3):
            await rig.sessions.poll_once()                                   # tried again at each read
        full, label, kept = told(rig), NAME in str(rig.hub.state()["rows"]), named(rig)
        rig.adapters.record.unwritable = rig.adapters.groups.unwritable = None  # there is room
        await rig.sessions.poll_once()
        after, now = told(rig), named(rig)
        lines = [kind for kind, _ in rig.log.events if kind.endswith(".unwritten") and "seen" not in kind]
        await launcher.stop(rig.backend)
        return before, full, label, kept, after, now, sorted(lines)
    before, full, label, kept, after, now, lines = asyncio.run(case())
    assert before == [] and len(full) == 1 and FULL in full[0] and "cannot be saved" in full[0]
    assert (label, kept) == (True, [])                                      # shown, and not on the disk
    assert after == [] and now == [NAME] and lines == ["groups.unwritten", "record.unwritten"]


def test_it_is_said_no_longer_when_the_change_is_taken_back(tmp_path):
    """The disk holds all there is to hold then."""
    # Catches: a warning that stays for the life of the window after an undo.
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.adapters.record.unwritable = FULL
        await done(rig, "rename", session=A, label=NAME)
        await rig.sessions.poll_once()
        first = told(rig)
        await done(rig, "rename", session=A)                                 # its own name back
        await rig.sessions.poll_once()
        last = told(rig)
        await launcher.stop(rig.backend)
        return len(first), last
    assert asyncio.run(case()) == (1, [])
