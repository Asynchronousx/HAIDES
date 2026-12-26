"""A conversation whose record takes seconds to read (a gigabyte was seen) holds up nobody: the list, the pane and the
next session picked go on, what the record says comes when it is read, and until then it counts as not known. Through the
real wiring over the fakes: the reader stands still at one conversation until the test lets it go, and the clock only
moves when the test moves it.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # lines as written

from ade.model.view import select                                            # a row picked by hand
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

LONG, SHORT = "0000000a", "0000000b"                                         # two sessions
SID = {key: f"00000000-0000-4000-8000-0000{key}" for key in (LONG, SHORT)}   # their conversations
DONE, ASKS = {"state": "done", "status": "idle"}, {"state": "blocked", "status": "idle"}
SIGNS = ["diff", "artifacts"]                                                # what is drawn as being read


def record(name: str) -> bytes:
    """A prompt, an answer and one page published."""
    lines = ({"type": "user", "message": {"role": "user", "content": "made-up prompt"}},
             {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up"}]}},
             {"type": "frame-link", "frameUrl": f"https://example.invalid/{name}", "title": f"page of {name}"})
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # JSON lines


class Slow:
    """Two sessions; the record of `LONG` is not read before `gate` opens. `begun` holds the reads of it."""

    def __init__(self, root, said=DONE):
        """Built, nothing read, nothing selected."""
        self.rig, self.gate, self.begun = Rig(root), asyncio.Event(), []
        self.rig.cli.entries = [entry(key, **said) for key in (LONG, SHORT)]
        for key in (LONG, SHORT):
            self.rig.transcripts_reader.write(SID[key], record(key))
        real = self.rig.transcripts_reader.read_from                         # the fake's own

        async def read_from(path, offset):
            """The fake's read, once the gate is open."""
            if path.stem == SID[LONG]:
                self.begun.append(offset)                                    # asked for
                await self.gate.wait()                                       # it takes long
            return await real(path, offset)
        self.rig.transcripts_reader.read_from = read_from

    def pick(self, key: str) -> None:
        """As `select` does: every panel let go of, the view moved, the panels rooted anew in the background."""
        self.rig.sessions.let_go()
        self.rig.hub.apply(lambda view: select(view, key))
        self.rig.sessions.follow_soon()

    async def polled(self) -> bool:
        """One read of the list; whether it was back once the bounds had passed, the record still unread."""
        poll = asyncio.create_task(self.rig.sessions.poll_once())
        for _ in range(4):                                                   # each bound that the read meets
            await self.turns()
            await self.rig.clock.advance(0.2)
        return poll.done()

    async def turns(self) -> None:
        """What the loop holds runs on, a worker thread's piece included; the app's clock stands."""
        for _ in range(10):
            await asyncio.sleep(0.002)

    async def shows(self, *pages: str) -> None:
        """Wait until nothing is said to be read any more; the pages drawn are then these."""
        for _ in range(500):                                                 # five seconds at most
            if not self.panels()["pending"] and self.pages() == list(pages):
                return
            await asyncio.sleep(0.01)
        raise AssertionError((self.panels()["pending"], self.pages()))

    def panels(self) -> dict:
        """The panels as pushed."""
        return self.rig.hub.state()["panels"]

    def pages(self) -> list[str]:
        """The titles in Artifacts."""
        return [page["title"] for page in self.panels()["artifacts"]]


def test_the_list_never_waits_for_the_record_of_the_selected_session(tmp_path):
    # Catches: the start of the app, or a command, standing behind a gigabyte; or its panels left empty for good.
    async def body():
        slow = Slow(tmp_path)
        slow.rig.hub.apply(lambda view: select(view, LONG))                  # selected as the app left it
        back = await slow.polled()
        assert back and [row["key"] for row in slow.rig.hub.state()["rows"]]  # the list is there
        assert (slow.panels()["pending"], slow.pages()) == (SIGNS, [])       # said to be read, not to be empty
        assert await slow.polled() and slow.begun == [0]                     # the next poll begins no second read
        slow.gate.set()
        await slow.shows(f"page of {LONG}")
    asyncio.run(body())


def test_another_session_picked_meanwhile_is_read_at_once(tmp_path):
    # Catches: a pick whose panels wait until the record of the session before it is read whole; or that read lost.
    async def body():
        slow = Slow(tmp_path)
        await slow.polled()
        slow.pick(LONG), await slow.turns()
        slow.pick(SHORT)
        await slow.shows(f"page of {SHORT}")
        slow.gate.set(), await slow.turns()
        assert slow.pages() == [f"page of {SHORT}"]                          # nothing of the other's comes in late
        slow.pick(LONG)
        await slow.shows(f"page of {LONG}")
        assert 0 not in slow.begun[1:]                                        # read on, not again
    asyncio.run(body())


def test_a_question_whose_record_is_not_read_yet_needs_you(tmp_path):
    # Catches: a session that asks drawn as calm because nobody knows yet whether it had a prompt; or a list that waits.
    async def body():
        slow = Slow(tmp_path, ASKS)
        slow.rig.transcripts_reader.write(SID[LONG], b"")                    # it has had no prompt: calm, once known
        words = lambda: {row["key"]: row["words"] for row in slow.rig.hub.state()["rows"]}
        assert await slow.polled()
        assert words() == {LONG: "needs you", SHORT: "needs you"}
        slow.gate.set(), await slow.turns()
        await slow.rig.sessions.poll_once()
        assert words() == {LONG: "waiting for your first prompt", SHORT: "needs you"}
        assert not [kind for kind, _ in slow.rig.log.events if kind == "transcript.unreadable"]  # no fault of it
    asyncio.run(body())


def test_the_start_of_the_clock_ends_no_read_that_is_under_way(tmp_path):
    # Catches: the first read of the panels cut off by `Sessions.start`, its signs gone and its panels empty.
    async def body():
        slow = Slow(tmp_path)
        slow.rig.hub.apply(lambda view: select(view, LONG))
        await slow.polled()
        slow.rig.sessions.start()
        await slow.turns()
        assert slow.panels()["pending"] == SIGNS                             # still being read
        slow.gate.set()
        await slow.shows(f"page of {LONG}")
        slow.rig.sessions.stop()
    asyncio.run(body())


def test_at_a_start_the_panels_records_come_after_the_page(tmp_path):
    # Catches: a long record parsed while the page loads, which takes its turns from it.
    async def body():
        slow, page = Slow(tmp_path), asyncio.get_running_loop().create_future()
        slow.rig.transcripts.after_page(page)
        slow.rig.hub.apply(lambda view: select(view, LONG))
        await slow.polled()
        assert (slow.begun, slow.panels()["pending"]) == ([], SIGNS)         # not begun, and said
        page.set_result(None), slow.gate.set()
        await slow.shows(f"page of {LONG}")
    asyncio.run(body())
