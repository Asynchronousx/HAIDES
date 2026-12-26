"""`diff-unfold path unfolded` on the rig: the command of the table that keeps which files
of the selected session's Diff tab are unfolded, in the shared view. It unfolds and folds one file, answers and pushes
the selected session's unfolded paths, keeps each session's own across selections, refuses in words with nothing
selected, waits for the quiet period like every view command, and keeps them when the selection follows its
conversation to a new key. Nothing of it reaches `layout.json`.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller with no session
S = "00000000-0000-4000-8000-0000000000b1"                                   # the conversation (rig.interactive's)
KEY, BG = f"sid:{S}", "000000b1"                                             # its row's key before, and after
MOVED = entry(BG, cwd="/home/user/project-2", sessionId=S, state="blocked", status="idle", startedAt=1794508200000)


async def two_rows(tmp_path) -> Rig:
    """The rig with two background rows listed and the first selected by a page."""
    rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b")])              # two sessions
    await rig.sessions.poll_once()                                           # listed
    await rig.table.call("select", {"session": "0000000a"}, PAGE_CALLER)     # the person selected A
    return rig                                                               # for the case


async def unfold(rig, path: str, unfolded: bool = True, caller=PAGE_CALLER) -> dict:
    """One `diff-unfold`, as the page sends it; the table's answer."""
    return await rig.table.call("diff-unfold", {"path": path, "unfolded": unfolded}, caller)


def test_unfolded_and_folded_answered_and_pushed(tmp_path):
    # Catches: a command that keeps nothing, answers another view than it pushed, or a fold that leaves the file
    # unfolded on every page.
    async def case():
        rig = await two_rows(tmp_path)                                       # A selected
        first = await unfold(rig, "src/b.py")                                # two files unfolded
        second = await unfold(rig, "src/a.py")
        pushed = rig.hub.state()["view"]["unfolded"]                         # what every page draws
        folded = await unfold(rig, "src/b.py", False)                        # one folded again
        return first, second, pushed, folded, rig.hub.state()["view"]["unfolded"], rig.store.layout
    first, second, pushed, folded, after, layout = asyncio.run(case())
    assert first["ok"] and first["result"]["unfolded"] == ["src/b.py"]       # the view, as pushed
    assert second["result"]["unfolded"] == ["src/a.py", "src/b.py"] == pushed  # sorted, both
    assert folded["result"]["unfolded"] == ["src/a.py"] == after             # the other one stays
    assert "unfolded" not in layout and "src/a.py" not in str(layout)        # never written for the next start


def test_each_session_keeps_its_own(tmp_path):
    # Catches: one session's unfolded files drawn open in another's Diff tab, or lost on a selection.
    async def case():
        rig = await two_rows(tmp_path)                                       # A selected
        await unfold(rig, "a.py")                                            # A's file
        await rig.table.call("select", {"session": "0000000b"}, PAGE_CALLER)  # B
        on_b = rig.hub.state()["view"]["unfolded"]                           # B has none
        await unfold(rig, "b.py")                                            # B's file
        await rig.table.call("select", {"session": "0000000a"}, PAGE_CALLER)  # A again
        return on_b, rig.hub.state()["view"]["unfolded"]
    assert asyncio.run(case()) == ([], ["a.py"])                             # each its own


def test_refused_in_words_with_nothing_selected(tmp_path):
    # Catches: paths kept under no session, or a refusal the page cannot say.
    async def case():
        rig = Rig(tmp_path, [entry("0000000a")])                             # nothing selected
        await rig.sessions.poll_once()                                       # listed
        return await unfold(rig, "a.py"), rig.hub.view.unfolded
    answer, kept = asyncio.run(case())
    assert answer == {"ok": False, "error": "no session is selected: the Diff tab unfolds the selected session's files"}
    assert kept == ()                                                        # nothing kept


def test_an_outside_caller_waits_for_the_quiet_period(tmp_path):
    # Catches (the quiet period): a script folding the person's Diff tab under their hands while they type.
    async def case():
        rig = await two_rows(tmp_path)                                       # A selected
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # a key pressed just now
        by_caller = await unfold(rig, "a.py", caller=CALLER)                 # from outside
        by_page = await unfold(rig, "a.py")                                  # the person's own
        return by_caller, by_page["ok"], rig.hub.state()["view"]["unfolded"]
    by_caller, page_ok, after = asyncio.run(case())
    assert by_caller == {"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"}
    assert page_ok is True and after == ["a.py"]                             # the person's press kept


def test_a_followed_session_keeps_its_unfolded_files(tmp_path):
    # Catches: a session followed to its new key (`/bg` typed in the other terminal, a bring, a wake)
    # with every file of its Diff tab folded again.
    async def case():
        rig = Rig(tmp_path, [interactive(pid=5151), entry("00000001")])     # the interactive row of S
        rig.settings.load()                                                  # the defaults, pushed
        await rig.sessions.poll_once()                                       # the first read
        await rig.table.call("select", {"session": KEY}, PAGE_CALLER)        # selected
        await unfold(rig, "notes.txt")                                       # one file unfolded
        rig.cli.entries = [MOVED, entry("00000001")]                         # its conversation, now a background row
        await rig.sessions.poll_once()                                       # one read: the selection follows
        await rig.settle()                                                   # its listeners
        return rig.hub.view.selected, rig.hub.state()["view"]["unfolded"], [k for k, _p in rig.hub.view.unfolded]
    assert asyncio.run(case()) == (BG, ["notes.txt"], [BG])                  # moved with it; nothing left behind
