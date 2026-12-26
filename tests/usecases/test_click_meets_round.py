"""A click that falls into a round of the list is never undone by it, through the real wiring of `launcher.build` with
the fake list, the fake pty and the fake clock. A round reads what the selected session's record has added before it
tells the pane; with a long conversation that takes a while, and a click may come meanwhile. Whatever the round finds
then, the pane shows the session clicked, its view opened once and kept, with no further round needed. Every expected
value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B, ASLEEP = "0000000a", "0000000b", "0000000c"                            # two live rows, and one that sleeps


async def clicked(rig, key: str) -> None:
    """A click on the row `key`: attached at once (`select … now`)."""
    await rig.table.call("select", {"session": key, "now": True}, PAGE_CALLER)  # as a click sends it


def views(rig) -> list[tuple[str, bool]]:
    """Every view opened so far, in order: (the session it shows, whether it is still open)."""
    return [(pty.opened.argv[-1], not pty.closed) for pty in rig.ptys if pty.opened is not None]


async def on_a(tmp_path) -> Rig:
    """Three rows listed, a page open, A shown and its panels rooted: the next round only reads what was added."""
    rig = Rig(tmp_path, [entry(A), entry(B), entry(ASLEEP, pid=None)])       # two running, one not
    await rig.sessions.poll_once()                                           # listed
    rig.join()                                                               # a page: a view may open
    await clicked(rig, A)                                                    # A's view
    await rig.settle()                                                       # its panels are rooted
    await rig.sessions.poll_once()                                           # a round with nothing in its way
    assert views(rig) == [(A, True)]                                         # one view, open
    return rig                                                               # for the case


async def round_held_on(rig) -> "tuple[asyncio.Task, asyncio.Event]":
    """A round of the list that still reads the selected session's long record: (the round, what lets it go on)."""
    gate, read = asyncio.Event(), rig.transcripts.refresh                    # the reading that takes long

    async def refresh(row):
        """The record's reading, held until the gate opens."""
        await gate.wait()                                                    # a long conversation
        await read(row)                                                      # then as ever
    rig.transcripts.refresh = refresh                                        # what this round reads with
    running = asyncio.create_task(rig.sessions.poll_once())                  # the round of every two seconds
    await rig.settle()                                                       # it is at the reading now
    assert not running.done()                                                # held there
    return running, gate                                                     # for the case


def test_a_click_while_a_round_reads_the_old_session_keeps_its_view(tmp_path):
    # Catches: the round that ends after the click telling the pane of the session selected before it: the view just
    # opened was closed again, and only the next round, two seconds later, opened it a second time.
    async def body():
        rig = await on_a(tmp_path)
        running, gate = await round_held_on(rig)                             # A's record is being read
        await clicked(rig, B)                                                # B, meanwhile: its view opens
        opened = views(rig)                                                  # at once
        gate.set()                                                           # the round goes on
        await running                                                        # and ends
        await rig.clock.advance(0.5)                                         # an arrow's rest would be over
        return opened, views(rig), rig.hub.state()["terminal"]["session"]
    opened, after, shown = asyncio.run(body())
    assert opened == [(A, False), (B, True)]                                 # A's closed, B's open
    assert after == opened and shown == B                                    # and so it stays


def test_a_round_that_ends_while_the_click_reads_the_list_does_not_drop_it(tmp_path):
    # Catches: the click's own opening dropped, because the round gave the pane the old session while the click was
    # still reading the list: «Attaching…» for two seconds, with nothing under way.
    async def body():
        rig = await on_a(tmp_path)
        running, gate = await round_held_on(rig)                             # A's record is being read
        listed, read = asyncio.Event(), rig.cli.list_raw                     # the click's own look at the list

        async def list_raw(cwd):
            """The list, held until the round has ended."""
            await listed.wait()                                              # a program takes its time
            return await read(cwd)                                           # as listed
        rig.cli.list_raw = list_raw                                          # what the click reads
        click = asyncio.create_task(clicked(rig, B))                         # B: A's view closes, the list is read
        await rig.settle()                                                   # up to that read
        gate.set()                                                           # the round goes on
        await running                                                        # and ends before the click's read
        listed.set()                                                         # now the list answers
        await click                                                          # and the click with it
        return views(rig), rig.hub.state()["terminal"]["session"]
    after, shown = asyncio.run(body())
    assert after == [(A, False), (B, True)] and shown == B                   # opened by the click itself


def test_an_arrow_in_a_round_still_attaches_after_its_rest(tmp_path):
    # Catches: the rest of an arrow's selection called off by the round that ends meanwhile.
    async def body():
        rig = await on_a(tmp_path)
        running, gate = await round_held_on(rig)                             # A's record is being read
        await rig.table.call("select", {"session": B}, PAGE_CALLER)          # an arrow: B after its rest
        gate.set()                                                           # the round goes on
        await running                                                        # and ends within the rest
        await rig.clock.advance(0.4)                                         # the rest is over
        await rig.settle()                                                   # the list read, the view opened
        return views(rig)
    assert asyncio.run(body()) == [(A, False), (B, True)]                    # with no further round


def test_a_round_while_the_old_view_closes_does_not_take_back_a_sleeping_sessions_wake(tmp_path):
    # Catches: a round that finds the old view still closing giving the pane the clicked session a second time, by the
    # rule for a row that is only passed over: a sleeping one then stayed asleep, the click lost.
    async def body():
        rig = await on_a(tmp_path)
        rig.pty.close_gate = asyncio.Event()                                 # A's view takes a while to close
        click = asyncio.create_task(clicked(rig, ASLEEP))                    # the sleeping one, to be woken
        await rig.settle()                                                   # A's view is closing
        running = asyncio.create_task(rig.sessions.poll_once())              # a round, just now
        await rig.settle()                                                   # as far as it gets
        rig.pty.close_gate.set()                                             # closed
        await asyncio.gather(click, running)                                 # both end
        await rig.settle()                                                   # and what they started
        return views(rig), rig.hub.state()["terminal"]["session"]
    after, shown = asyncio.run(body())
    assert after == [(A, False), (ASLEEP, True)] and shown == ASLEEP         # woken by the click


def test_every_listener_is_told_the_session_selected_when_it_is_told(tmp_path):
    # Catches: a listener told of the session that was selected before an earlier listener's own work.
    async def body():
        rig, told = await on_a(tmp_path), []

        async def slow(row):
            """The first of two: a click comes while it works."""
            told.append(row.key)                                             # A
            await clicked(rig, B)                                            # the selection moves

        async def second(row):
            """The next one."""
            told.append(row.key)                                             # B by now
        rig.sessions.on_selected(slow)                                       # in this order
        rig.sessions.on_selected(second)                                     # after it
        await rig.sessions.poll_once()                                       # one round
        return told
    assert asyncio.run(body()) == [A, B]                                     # never A twice
