"""The history while the computer's clock is wrong: ahead by a month for an hour, and years behind while something is
hidden. Nothing leaves it for the jump; what is overdue all the same leaves after the app ran for one more day."""
import asyncio                                                               # the use cases are async

from ade.model.record import HIDDEN, Entry, Record                           # what is kept
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_record import A, B, C, WALL, sid                    # rows; the fake clock's first instant

DAY = 24 * 3600.0                                                            # in seconds


def hid(key: str, days: float) -> Entry:
    """An entry hidden `days` before the fake clock's first instant."""
    at = WALL - days * DAY
    return Entry(sid(key), key, None, "background", None, None, "/home/user/p", 1, at - 9, HIDDEN, at)


async def started(root, *hidden: Entry, wrote: float = WALL) -> Rig:
    """A start over the record of a last run that listed A and was written at `wrote`; its first read done."""
    rig = Rig(root, [entry(A)])
    was = Entry(sid(A), A, None, "background", None, None, "/home/user/p", 1, wrote, "open", None)
    rig.adapters.record.record = Record(str(rig.adapters.env.config_dir()), {e.session_id: e for e in (was, *hidden)})
    await rig.sessions.load_record()
    await rig.sessions.poll_once()
    return rig


async def ran(rig: Rig, seconds: float, clock: float = 0.0) -> list[str]:
    """What the history holds after the wall clock was set by `clock` and the app ran on, a check every hour."""
    rig.clock._wall += clock                                                 # set by hand, or by the network
    while seconds > 0:                                                       # each check is a read's
        await rig.clock.advance(min(3600.0, seconds)); seconds -= 3600.0
        await rig.sessions.poll_once()
    return sorted(e.id for e in rig.adapters.record.record.entries.values() if e.state == HIDDEN)


def test_a_clock_a_month_ahead_for_an_hour_empties_nothing(tmp_path):
    # Catches: one check at the wrong time that lets the whole history go, which the right time does not bring back.
    async def body():
        rig = await started(tmp_path, hid(B, 1), hid(C, 20))
        ahead = await ran(rig, 3600, 31 * DAY)                               # one check at the wrong time
        back = await ran(rig, 3600, -31 * DAY)                               # right again
        return ahead, back, await ran(rig, 3 * DAY), await ran(rig, 8 * DAY)  # days on: C is thirty days old
    assert asyncio.run(body()) == ([B, C], [B, C], [B, C], [B])


def test_what_was_hidden_while_the_clock_stood_years_behind_is_not_gone_when_it_is_set_right(tmp_path):
    # Catches: a session hidden a minute ago that counts as years old.
    async def body():
        rig = await started(tmp_path, hid(B, 1))
        rig.clock._wall -= 6 * 365 * DAY                                     # years behind
        rig.cli.entries = []                                                 # A ends: hidden, by that clock
        await rig.sessions.poll_once()
        right = await ran(rig, 3600, 6 * 365 * DAY)                          # set right
        at = rig.adapters.record.record.entries[sid(A)].hidden_at            # as every later start reads it
        return right, at, await ran(rig, 28 * DAY), await ran(rig, 3 * DAY)  # B's thirty days, then A's own
    assert asyncio.run(body()) == ([A, B], WALL, [A, B], [])


def test_a_start_after_it_was_set_right_finds_it_too(tmp_path):
    # Catches: a wait kept in memory alone, so that the next morning's start lets it go.
    async def body():
        rig = await started(tmp_path / "1")
        rig.clock._wall -= 6 * 365 * DAY                                     # years behind
        rig.cli.entries = [entry(B)]                                         # A ends: hidden, by that clock
        await rig.sessions.poll_once()
        await ran(rig, 3600, 6 * 365 * DAY)                                  # set right
        again = Rig(tmp_path / "2", [entry(B)])                              # the app started again
        again.adapters.record.record = rig.adapters.record.record
        again.clock._wall = rig.clock.now() + 0.5 * DAY
        await again.sessions.load_record(); await again.sessions.poll_once()
        return await ran(again, 2 * DAY)
    assert asyncio.run(body()) == [A]


def test_a_start_whose_clock_is_far_from_the_record_waits_and_one_the_next_morning_does_not(tmp_path):
    # Catches: a wrong clock at the start alone; a history that no start ever shortens.
    async def body():
        far = await started(tmp_path / "far", hid(B, 40), hid(C, 5), wrote=WALL - 3 * DAY)
        near = await started(tmp_path / "near", hid(B, 40), hid(C, 5), wrote=WALL - 0.6 * DAY)
        return await ran(far, 3600), await ran(far, DAY), await ran(near, 3600)
    assert asyncio.run(body()) == ([B, C], [C], [C])
