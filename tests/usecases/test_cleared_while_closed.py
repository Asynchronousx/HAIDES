"""`/clear` (or `/branch`) typed in a session while HAIDES is closed, in another terminal: at the next start its row runs a
new conversation, and the one it left stands in the history, as when the app ran meanwhile.
"""
import asyncio                                                               # the use cases are async

from ade.model.record import OPEN, Entry, Record                             # what the last run kept
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_record import A, B, WALL, sid                       # two rows; the fake clock's first instant
from tests.usecases.test_two_records import do, history                      # one command of the page
from tests.usecases.two_rig import drawn                                     # a page's rows

NEW = sid("000000c1")                                                        # the conversation after the `/clear`


def last_run(*keys: str) -> Record:
    """A record that ended with these rows open."""
    return Record(None, {sid(key): Entry(sid(key), key, 4242, "background", None, None, "/home/user/project-1", 1,
                                         WALL - 9, OPEN, None) for key in keys})


async def cleared_while_closed(root) -> Rig:
    """The next start: A's row runs another conversation, B's its own."""
    rig = Rig(root, [entry(A, sessionId=NEW), entry(B)])
    rig.adapters.record.record = last_run(A, B)
    await rig.sessions.load_record()                                         # the start
    await rig.sessions.poll_once()                                           # its first whole read
    return rig


def test_the_conversation_left_is_in_the_history_from_the_first_read_on(tmp_path):
    # Catches: a conversation that is nowhere: neither in the list, where its row runs the new one, nor in the history.
    async def case():
        rig = await cleared_while_closed(tmp_path)
        return sorted(drawn(rig)), await history(rig)
    assert asyncio.run(case()) == ([A, B], [sid(A)])


def test_it_does_not_stand_up_in_the_list_when_its_row_is_forgotten_for_good(tmp_path):
    # Catches: a second session of the same name, asleep, the moment the person has the first one deleted.
    async def case():
        rig = await cleared_while_closed(tmp_path)
        await do(rig, "hide", session=A)
        rig.cli.outcomes["remove"] = (0, "made-up: removed\n", "")           # its CLI deletes it
        rig.cli.entries = [entry(B)]                                         # and lists it no more
        await do(rig, "forget", session_id=NEW)
        await rig.sessions.poll_once()
        return drawn(rig)
    assert asyncio.run(case()) == [B]
