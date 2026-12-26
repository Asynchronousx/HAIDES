"""`elsewhere` and `adopt`, in the real wiring over the fakes with the real claim policy:
the listed sessions outside the app as the new-session panel draws them; one adopted joins the list for good, is
selected as an arrow selects (nothing attached, woken, stopped or started by `adopt`), raises no notification for the
state it has then, notifies what changes later, and comes back asleep after a restart; the refusals in words. Every
expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model import own as rules                                           # the real policy
from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the attach rule's rest
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from tests.fakes.record_store import FakeRecordStore                         # one `record.json` for two starts
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes

A, B, C = "0000000a", "000000b7", "0000000c"                                 # the app's own; two strangers
PLAIN = "sid:00000000-0000-4000-8000-0000000000b1"                           # a plain terminal's session
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller
ASKS = {"state": "blocked", "status": "waiting", "waitingFor": "input needed"}  # a question: orange


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


async def ready(tmp_path, store=None, entries=None) -> Rig:
    """A own; B (running, asks a question), C (done) and a plain terminal's session outside the app; a page."""
    rig = Rig(tmp_path, entries or [entry(A), entry(B, pid=4343, cwd="/home/user/project-2", **ASKS),
                                    entry(C, pid=None), interactive()], claim=rules.claimed, record=store)
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page shows the pane
    await rig.sessions.load_record()
    await rig.sessions.poll_once()                                           # the first read
    if rig.backend.sessions.record.entry(sid(A)) is None:                    # a first start: A is the app's
        await rig.backend.sessions.record.mark([rig.row(A)])
        await rig.sessions.poll_once()
    return rig


def keys(rig) -> list:
    """The rows' keys as pushed."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the page draws


def test_elsewhere_answers_the_listed_sessions_outside_the_app_as_the_panel_draws_them(tmp_path):
    # Catches: an own session offered again, a stranger missing, made-up words («idle»), a folder not as the list
    # writes it, or a nameless plain terminal's session called by its folder, or with no name at all.
    async def body():
        rig = await ready(tmp_path)
        return await rig.table.call("elsewhere", {}, PAGE_CALLER), keys(rig)
    answer, shown = asyncio.run(body())
    assert shown == [A]
    assert answer == {"ok": True, "result": [                                # the list's order, newest first
        {"key": PLAIN, "name": "00000000", "folder": "/home/user/project-2", "words": "open in another terminal"},
        {"key": B, "name": "made-up text 000000b7", "folder": "/home/user/project-2",
         "words": "started outside the app · asks a question"},
        {"key": C, "name": "made-up text 0000000c", "folder": "/home/user/project-1",
         "words": "started outside the app"}]}                   # as read: the rig's home is elsewhere


def test_adopt_joins_the_list_selected_as_an_arrow_selects_and_raises_no_notification_for_its_state(tmp_path):
    # Catches: an adopted session attached, woken or opened by `adopt` itself; one that is not selected; or its
    # question at that moment notified as if it had just asked (it counts in «need you» at once).
    async def body():
        rig = await ready(tmp_path)
        answer = await rig.table.call("adopt", {"session": B}, PAGE_CALLER)
        right_after = (keys(rig), len(rig.ptys), rig.hub.state()["need_you"])
        await rig.clock.advance(5)
        await rig.sessions.poll_once()                                       # the next read: its state unchanged
        quiet = rig.hub.state()["events"]
        await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)                # the attach rule's rest
        await rig.settle()
        return rig, answer, right_after, quiet
    rig, answer, (shown, ptys, need), quiet = asyncio.run(body())
    assert answer["ok"] is True and answer["result"]["selected"] == B
    assert shown == [B, A] and ptys == 0 and need == 1 and quiet == []       # drawn, nothing attached by `adopt`
    assert sid(B) in rig.adapters.record.record.entries                      # recorded: the app's own
    assert [n for n, _ in rig.cli.calls if n != "list_raw"] == []            # nothing sent to it but the attach rule's


def test_what_changes_after_the_adoption_notifies_as_for_any_row(tmp_path):
    # Catches: an adopted session left out of the notifications for good.
    async def body():
        rig = await ready(tmp_path)
        await rig.table.call("adopt", {"session": C}, PAGE_CALLER)          # done: calm
        rig.cli.entries = [entry(A), entry(C, pid=None, **ASKS)]             # then it asks
        await rig.clock.advance(5)
        await rig.sessions.poll_once()
        return rig.hub.state()["events"]
    events = asyncio.run(body())
    assert [(e["kind"], e["key"]) for e in events] == [("needs", C)]


def test_a_plain_terminals_session_adopted_shows_its_card_and_can_be_brought(tmp_path):
    # Catches: a session of another terminal adopted but not drawn, or drawn without «bring it here».
    async def body():
        rig = await ready(tmp_path)
        answer = await rig.table.call("adopt", {"session": PLAIN}, PAGE_CALLER)
        await rig.settle()
        return rig, answer
    rig, answer = asyncio.run(body())
    card = rig.hub.state()["terminal"]["card"]
    assert answer["ok"] is True and PLAIN in keys(rig) and card["kind"] == "elsewhere"
    assert card["control"]["words"] == "bring it here"


def test_a_session_with_no_conversation_yet_is_adopted_by_its_key(tmp_path):
    # Catches: a plain terminal's session that names no conversation yet refused, or adopted and lost at once.
    async def body():
        rig = await ready(tmp_path, entries=[entry(A), interactive(sessionId=None, pid=7202)])
        answer = await rig.table.call("adopt", {"session": "pid:7202"}, PAGE_CALLER)
        await rig.sessions.poll_once()
        return rig, answer
    rig, answer = asyncio.run(body())
    assert answer["ok"] is True and keys(rig) == ["pid:7202", A]
    assert rig.adapters.record.record.pending == {"pid:7202"}


def test_an_adopted_session_comes_back_asleep_after_a_restart(tmp_path):
    # Catches: an adopted session forgotten at the next start (the record kept only what the app started).
    async def body():
        store = FakeRecordStore()                                            # one `record.json`
        first = await ready(tmp_path / "1", store)
        await first.table.call("adopt", {"session": C}, PAGE_CALLER)
        second = await ready(tmp_path / "2", store, entries=[entry(A)])      # C ended while the app was off
        return keys(second), second.hub.state()["rows"]
    shown, rows = asyncio.run(body())
    assert shown == [C, A] and rows[0]["words"] == "asleep: a click wakes it"


def test_adopt_refuses_in_words_what_is_not_listed_and_what_is_own_already(tmp_path):
    # Catches: a made-up or own session «adopted» in silence, or an outside caller refused (every function is
    # reachable from another session) while the quiet period does not hold it.
    async def body():
        rig = await ready(tmp_path)
        answers = [await rig.table.call("adopt", {"session": name}, PAGE_CALLER) for name in ("ffffffff", A)]
        outside = await rig.table.call("adopt", {"session": C}, CALLER)
        return answers, outside, keys(rig)
    answers, outside, shown = asyncio.run(body())
    assert answers == [
        {"ok": False, "error": "adopt: no listed session outside the app is named ffffffff: nothing was done"},
        {"ok": False, "error": "adopt: made-up text 0000000a is in the list already: nothing was done"}]
    assert outside["ok"] is True and shown == [C, A]


def test_an_outside_callers_adopt_waits_for_the_quiet_period(tmp_path):
    # Catches: a session pulled into the list and selected under the person's hands while they type.
    async def body():
        rig = await ready(tmp_path)
        page = rig.terminal.join(Sink())                                     # one more page
        rig.terminal.report(page, "input", False)                            # a key pressed just now
        return await rig.table.call("adopt", {"session": C}, CALLER), keys(rig)
    answer, shown = asyncio.run(body())
    assert answer == {"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"} and shown == [A]
