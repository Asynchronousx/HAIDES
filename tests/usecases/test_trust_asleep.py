"""«Trust this folder and open it» on the card of a session that sleeps: a click woke it, Claude Code refused its
folder, and the press on the offer opens Claude Code's own dialog in the pane, as after a bring. The row that sleeps
holds the conversation itself, so it must not be what refuses the act; a conversation that IS open now is refused still.
No `claude` runs; every id and folder is made up.
"""
import asyncio                                                               # one loop per test

import pytest                                                                # both kinds of a lost row

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.fakes.trust_pty import TrustPty                                    # the fake's trust dialog
from tests.usecases import test_recorded_rows                                # the restart's rig, replaced here
from tests.usecases.rig import Rig                                           # the real wiring
from tests.usecases.test_recorded_rows import I, KEY_I, L, SID_L              # lost rows
from tests.usecases.test_resume import to_end                                # a command run to its end
from tests.usecases.test_wake_recorded import WOKEN_I, WOKEN_L, ready, woken  # a wake to its end
from tests.usecases.wake_rig import DARK                                     # the settings of every line

LOST = [(L, SID_L, WOKEN_L), (KEY_I, I, WOKEN_I)]                            # back under its own key; under another one


class Asking(Rig):
    """The rig whose ptys draw the fake's trust dialog; a «yes» lists `listed`."""
    listed: "dict[str, object] | None" = None                                # set by the case

    def _new_pty(self) -> TrustPty:
        """One unopened pty, kept."""
        pty = TrustPty(self.cli, self.listed)                                # the dialog's stand-in
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal


async def refused(tmp_path, monkeypatch, key: str, back: dict) -> "tuple[Asking, int, dict]":
    """The app started again with `key` asleep, clicked, its folder refused: the rig, the page, the card's act."""
    monkeypatch.setattr(test_recorded_rows, "Rig", Asking)                   # both starts of `restarted`
    rig = await ready(tmp_path)                                              # drawn asleep, a page open
    rig.listed = back                                                        # what a «yes» lists
    rig.cli.untrusted.add(back["cwd"])                                       # Claude Code refuses it without a pty
    page, _sink = rig.join()                                                 # one page that can type
    rig.terminal.report(page, "input", True)                                 # it owns the size
    await woken(rig, key, {"now": True})                                     # the click: its wake is refused
    card = rig.hub.state()["terminal"]["card"]                               # as pushed
    assert card["kind"] == "not_trusted" and rig.hub.view.selected == key    # the offer; still its row
    return rig, page, card["control"]["trust"]                               # what the press sends


@pytest.mark.parametrize("key, conversation, back", LOST, ids=["background", "interactive"])
def test_the_offer_on_a_sleeping_sessions_card_opens_it(tmp_path, monkeypatch, key, conversation, back):
    # Catches: the act refused by the row that sleeps («is in the list now»), or the session listed and left unopened.
    async def case():
        rig, page, act = await refused(tmp_path, monkeypatch, key, back)     # its card
        task = asyncio.ensure_future(rig.table.call("trust", act, PAGE_CALLER))  # the press on the offer
        for _ in range(20):                                                  # until the dialog is drawn
            await rig.settle()                                               # the steps before the launch
        assert [pty.opened.argv for pty in rig.ptys if pty.opened] == [
            ("claude", "--resume", conversation, "--bg", "--settings", DARK)]  # Claude Code asks, in the pane
        rig.terminal.send_input(page, b"\r")                                 # the person's «Yes»
        answer = await to_end(rig, task)                                     # the resume's own end
        return rig, act, answer
    rig, act, answer = asyncio.run(case())                                   # one run
    assert act == {"session_id": conversation, "folder": back["cwd"]}        # its conversation, its folder
    assert answer["ok"] is True and answer["result"]["key"] == back["id"]    # started, said by its row
    assert rig.hub.view.selected == back["id"] and rig.pty.opened.argv == ("claude", "attach", back["id"])  # open now
    assert [r["key"] for r in rig.hub.state()["rows"]].count(back["id"]) == 1  # once: the row that slept is it


def test_the_act_for_a_conversation_that_is_open_now_is_refused_and_opens_nothing(tmp_path, monkeypatch):
    # Catches: the row that sleeps let through together with one that runs: a second copy of an open session.
    async def case():
        rig, _page, act = await refused(tmp_path, monkeypatch, L, WOKEN_L)   # its card
        rig.cli.entries = [*rig.cli.entries, dict(WOKEN_L)]                  # opened elsewhere meanwhile
        await rig.sessions.poll_once()                                       # and read
        before = len(rig.ptys)                                               # what was opened so far
        return await to_end(rig, rig.table.call("trust", act, PAGE_CALLER)), len(rig.ptys) - before
    answer, opened = asyncio.run(case())                                     # one run
    assert answer["ok"] is False and "is in the list now" in answer["error"] and opened == 0  # said; nothing run
