"""A folder Claude Code does not trust (`model/trust`, `Lifecycle.trust_and_resume`, the command `trust`), over the
fakes: a resume with no pty in such a folder is refused with Claude Code's words, as before, and the answer carries
the act apart (`trust`); the act runs THE resume line in the pane's pty as a person's start, where the fake's trust
dialog shows; the app feeds it nothing; ↵ lists the session, made the app's own, selected and attached; any other key
is «no»: Claude Code's words stay in the pane and nothing is selected. A folder that is gone is said and opens
nothing. A bring refused so shows the act on its card. No `claude` runs; every id and folder is made up.
"""
import asyncio                                                               # one loop per test

from ade.model.claude.trust import untrusted                                 # the one detection
from ade.model.own import claimed                                            # the real claim rule
from ade.model.trust import OFFER                                            # the act's words
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.fakes.claude_cli import UNTRUSTED                                 # Claude Code's refusal, as printed
from tests.fakes.trust_pty import TrustPty                                    # the fake's trust dialog
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring; made-up entries
from tests.usecases.test_resume import to_end                                # a command run to its end
from tests.usecases.wake_rig import DARK, HERE, KEY as BRING_KEY, MID, OLD, PID, S, bring, until_done  # a bring

FOLDER, GONE = "/home/user/project-1", "/home/user/gone"                     # on the fake disk; not on it
A, NEW = "0000000a", "000000e1"                                              # a listed row; the resumed one's key
SID = "00000000-0000-4000-8000-0000000000e1"                                 # the conversation resumed
RESUMED = entry(NEW, cwd=FOLDER, sessionId=SID, state="blocked")             # what a «yes» lists
LINE = ("claude", "--resume", SID, "--bg", "--settings", DARK)               # THE resume line


class TrustRig(Rig):
    """The rig whose ptys draw the fake's trust dialog for a resume in a folder the fake does not trust."""

    def _new_pty(self) -> TrustPty:
        """One unopened pty, kept; a «yes» lists `RESUMED`."""
        pty = TrustPty(self.cli, RESUMED)                                    # the dialog's stand-in
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal


async def ready(tmp_path) -> "tuple[TrustRig, int]":
    """A listed, nothing selected, one page owning the size, `FOLDER` not trusted; the page's number."""
    rig = TrustRig(tmp_path, [entry(A)], claim=claimed)                      # the real rule: own by the launch only
    rig.settings.load()                                                      # the dark palette: `DARK`
    page, _sink = rig.join()                                                 # one page, acknowledging
    rig.terminal.report(page, "input", True)                                 # it owns the size
    await rig.sessions.poll_once()                                           # the first read
    rig.cli.untrusted.add(FOLDER)                                            # Claude Code refuses it without a pty
    return rig, page                                                         # for the case


def call(rig, name: str, folder: str = FOLDER):
    """`resume` or `trust` as the page sends it (a press on the row; a press on the offer)."""
    return rig.table.call(name, {"session_id": SID, "folder": folder}, PAGE_CALLER)  # the coroutine


def test_the_refusal_is_told_once_by_its_code_and_words():
    # Catches: a refusal told by its words alone (a session that printed them), or any exit code 1 taken for it.
    said = UNTRUSTED.format(FOLDER)                                          # Claude Code's words
    assert [untrusted(1, said), untrusted(2, said), untrusted(1, "made-up failure"), untrusted(None, said)] == [
        True, False, False, False]


def test_a_resume_refused_for_its_folder_keeps_its_words_and_offers_the_act_apart(tmp_path):
    # Catches: the offer appended to the words (the panel would draw it as text), no offer, or a pty opened.
    async def case():
        rig, _page = await ready(tmp_path)                                   # FOLDER untrusted
        return rig, await to_end(rig, call(rig, "resume"))                   # the panel's pick
    rig, answer = asyncio.run(case())                                        # one run
    assert answer == {"ok": False, "error": f"not resumed: no session of it is listed in {FOLDER}: "
                                            + UNTRUSTED.format(FOLDER).strip(),
                      "trust": {"session_id": SID, "folder": FOLDER}}        # the words as before; the act apart
    assert rig.ptys == [] and rig.hub.view.selected is None                  # nothing opened, nothing selected


def test_the_act_runs_the_resume_line_in_the_pane_and_a_yes_lists_selects_and_attaches(tmp_path):
    # Catches: the dialog answered by the app (a byte fed before the person's), another line than the resume's, a
    # line run without a pty (no dialog), or the resumed session left unselected or outside the app.
    async def case():
        rig, page = await ready(tmp_path)                                    # FOLDER untrusted
        task = asyncio.ensure_future(call(rig, "trust"))                     # the press on the offer
        for _ in range(20):                                                  # until the dialog is drawn
            await rig.settle()                                               # the steps before the launch
        dialog = rig.ptys[0]                                                 # the launch's pty
        before = (dialog.opened.argv, dialog.opened.cwd, list(dialog.fed), rig.terminal.kind.value, task.done())
        rig.terminal.send_input(page, b"\r")                                 # the person's ↵ on «Yes»
        answer = await to_end(rig, task)                                     # the resume's own end
        row = next((r for r in rig.sessions.shown_rows() if r.key == NEW), None)  # as drawn: own rows only
        return rig, dialog, before, answer, row is not None and rig.sessions.record.owns(row)
    rig, dialog, before, answer, own = asyncio.run(case())                   # one run
    assert before == (LINE, FOLDER, [], "launch", False)                     # the line, in the pane, nothing fed
    assert dialog.opened.env == rig.adapters.env.pty_environment()           # nothing added: it may start the service
    assert dialog.fed == [b"\r"] and dialog.code == 0                        # the person's answer alone
    assert answer["ok"] is True and answer["result"]["key"] == NEW and answer["result"]["selected"] is True
    assert own is True and rig.hub.view.selected == NEW and rig.pty.opened.argv == ("claude", "attach", NEW)


def test_a_no_leaves_claude_codes_words_in_the_pane_and_selects_nothing(tmp_path):
    # Catches: a «no» followed by a select or an attach, or the pane's words replaced by a card.
    async def case():
        rig, page = await ready(tmp_path)                                    # FOLDER untrusted
        task = asyncio.ensure_future(call(rig, "trust"))                     # the press on the offer
        for _ in range(20):                                                  # until the dialog is drawn
            await rig.settle()                                               # the steps before the launch
        rig.terminal.send_input(page, b"\x1b")                               # the person's «no»
        answer = await to_end(rig, task)                                     # the resume's own end
        return rig, answer, rig.hub.state()["terminal"]                      # the pane as pushed
    rig, answer, pane = asyncio.run(case())                                  # one run
    assert answer == {"ok": False, "error": f"not resumed: no session of it is listed in {FOLDER}"}  # no offer again
    assert rig.hub.view.selected is None and [p.opened.argv for p in rig.ptys] == [LINE]  # nothing selected or opened
    assert (pane["kind"], pane["alive"], pane["card"]) == ("launch", False, None)  # Claude Code's words stay


def test_the_act_on_a_folder_that_is_gone_is_said_and_opens_nothing(tmp_path):
    # Catches: a pty opened in a folder that is gone, or a refusal with no words.
    async def case():
        rig, _page = await ready(tmp_path)                                   # FOLDER untrusted
        return rig, await to_end(rig, call(rig, "trust", GONE))              # the press, its folder gone
    rig, answer = asyncio.run(case())                                        # one run
    assert answer["ok"] is False and answer["error"].startswith(f"the folder {GONE!r} cannot be used: ")
    assert "trust" not in answer and rig.ptys == []                          # said; nothing opened


def test_a_bring_refused_for_its_folder_shows_the_act_on_its_card(tmp_path):
    # Catches: «it said that the folder is not trusted» with nothing to press: the card's control missing, or one
    # that sends another conversation or another folder.
    async def case():
        rig = TrustRig(tmp_path, [interactive(pid=PID, cwd=HERE), MID, OLD])  # the conversation S, elsewhere
        rig.adapters.process_end.cli = rig.cli                               # a hang-up ends its entry in the list
        rig.settings.load()                                                  # the defaults, pushed
        rig.join()                                                           # a page
        await rig.sessions.poll_once()                                       # the first read
        await rig.table.call("select", {"session": BRING_KEY}, PAGE_CALLER)  # an arrow onto it
        await rig.settle()                                                   # its card
        rig.cli.untrusted.add(HERE)                                          # its folder is not trusted
        await until_done(rig, bring(rig))                                    # the card's second press
        return rig.hub.state()["terminal"]["card"]                           # as pushed
    card = asyncio.run(case())                                               # one run
    assert (card["kind"], card["opens"], card["lines"][0]) == ("not_trusted", False, "It ended there and could not "
                                                                "be continued here.")  # the case's first line
    assert card["lines"][1] == UNTRUSTED.format(HERE).strip()                # Claude Code's own words
    assert card["control"] == {"words": OFFER, "armed": OFFER, "trust": {"session_id": S, "folder": HERE}}
