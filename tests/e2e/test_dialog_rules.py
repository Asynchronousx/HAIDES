"""The dialog rules a to e, checked with made-up screens and a fake page: no browser, no `claude`, no
session. These run in every verifier.
"""
import asyncio                                                               # the automatic person's coroutines
from pathlib import Path                                                     # made-up folders

import pytest                                                                # parametrised cases

from tests.e2e.dialogs import decide, dialog_open, highlighted, is_trust_dialog  # the pure rules
from tests.e2e.person import AutoPerson                                      # the one who applies them

PERMISSION = ("Edit file\n Do you want to make this edit to scratch.txt?\n ❯ 1. Yes\n   2. Yes, allow all edits this "
              "session\n   3. No, and tell Claude what to do differently (esc)\n Esc to cancel")  # made up
PUSH = "Bash command\n git push --dry-run\n Do you want to proceed?\n ❯ 1. Yes\n   2. No\n Esc to cancel"  # made up
PICKER = "Resume a conversation\n ❯ 1. spike conversation\n   2. another one\n Esc to cancel"  # made up
TRUST = (" Accessing workspace:\n /home/user/.cache/ade-e2e/P\n Quick safety check: Is this a project you created or "
         "one you trust?\n ❯ No, exit\n   Yes, I trust this folder\n Enter to confirm · Esc to cancel")  # 2.1.322's shape
TRUST_SMALL = (" Trust this folder?\n\n /home/user/.cache/ade-e2e/P\n\n Files here can run code without asking.\n\n "
               "❯ No, exit\n   Yes, I trust this folder\n\n enter to confirm · esc to cancel")  # since 2.1.353
ECHOED = ("❯ Add one line to scratch-2.txt\n● Write(scratch-2.txt)\n" + "x\n" * 9 +
          " Do you want to create scratch-2.txt?\n ❯ 1. Yes\n   3. No\n Esc to cancel · Tab to amend")  # run F's shape
HOME, FOLDER = Path("/home/user"), Path("/home/user/.cache/ade-e2e/P")       # made up


class FakePage:
    """A page that shows a fixed screen and records the keys sent to it (no browser)."""

    def __init__(self, screen: str):
        """The screen it shows."""
        self.text, self.keys = screen, []                                    # what it shows; what it received

    async def eval(self, expression: str):
        """Only the screen is read."""
        return self.text if "screen" in expression else True                 # the widget is «up»

    async def key(self, key: str, modifiers: int = 0, text=None) -> None:
        """Recorded instead of sent."""
        self.keys.append(key)                                                # kept

    async def type_text(self, text: str, pause: float = 0.03) -> None:
        """Recorded instead of typed."""
        self.keys.append(text)                                               # kept

    async def mouse(self, x: float, y: float, modifiers: int = 0, button: str = "left") -> None:
        """Recorded instead of clicked."""
        self.keys.append("click")                                            # kept

    async def wheel(self, x: float, y: float, delta_y: float) -> None:
        """Recorded instead of turned."""
        self.keys.append("wheel")                                            # kept

    async def screenshot(self) -> bytes:
        """A stand-in for a PNG."""
        return b"png"                                                        # enough to be written

    async def send(self, method: str, params=None, timeout: float = 30.0) -> dict:
        """`bringToFront` and the like: nothing to do."""
        return {}                                                            # an empty result


def fake_person(tmp_path: Path, screen: str) -> AutoPerson:
    """An automatic person whose page is a `FakePage`; no Chrome is started."""
    person = AutoPerson("http://127.0.0.1:1/x/", tmp_path / "evidence", tmp_path / "profile")  # never started
    person.dir.mkdir(parents=True, exist_ok=True)                            # its dumps folder
    person.page = FakePage(screen)                                           # the fake page
    person.chrome.front = person.page                                        # already in front
    person.REDRAW_PAUSE = 0.0                                                # nothing redraws here
    return person                                                            # ready to answer


@pytest.mark.parametrize("shape", [TRUST, TRUST_SMALL], ids=["2.1.322", "2.1.353"])
def test_rule_a_only_the_trust_dialog_of_the_run_s_own_folder(shape):
    """A trust dialog is recognised only when it names the run's folder; its unnumbered selected option is read,
    whether its footer begins with a capital or not."""
    assert is_trust_dialog(shape, FOLDER, HOME) is True                      # names the folder
    assert is_trust_dialog(shape, HOME / "other", HOME) is False             # names another one
    assert is_trust_dialog(PERMISSION, FOLDER, HOME) is False                # not a trust dialog at all
    assert highlighted(shape) == "No, exit" and dialog_open(shape)           # the default is No, and it is a dialog


def test_the_selected_option_is_never_the_echoed_prompt():
    """The input prompt's `❯` and an echoed prompt line are not options; a numbered option wins anywhere."""
    assert highlighted("╭──╮\n│ ❯ made-up │\n╰──╯") is None                  # the input box, no dialog footer
    assert highlighted(ECHOED) == "Yes"                                      # run F's real shape
    assert dialog_open("1. first item\n2. second item") is False             # a list in an answer is no dialog


@pytest.mark.parametrize("screen, waiting_for, expect, own, verdict", [
    (ECHOED, "permission prompt", "scratch-2.txt", True, ("c", "yes")),      # rule c on run F's shape
    (PERMISSION, "permission prompt", "scratch.txt", True, ("c", "yes")),    # rule c: the script's own file
    (PERMISSION, "permission prompt", "other.txt", True, ("d", "no")),       # no text match: No
    (PERMISSION, "permission prompt", None, True, ("d", "no")),              # rule d: an unexpected prompt
    (PUSH, "permission prompt", "git push", True, ("d", "no")),              # rule d: a push, even if named
    (PERMISSION, "permission prompt", "scratch.txt", False, ("e", None)),    # never in someone else's session
    (PICKER, "input needed", "spike", True, ("e", None)),                    # rule e: a picker is left open
])
def test_decide(screen, waiting_for, expect, own, verdict):
    """The rule and the answer for each kind of screen."""
    assert decide(screen, waiting_for, expect, own) == verdict               # written out above


@pytest.mark.parametrize("screen, waiting_for, expect, keys, rule", [
    (PERMISSION, "permission prompt", "scratch.txt", ["Enter"], "c"),        # Yes is selected: Enter
    (PERMISSION, "permission prompt", None, ["Escape"], "d"),                # declined
    (PUSH, "permission prompt", None, ["Escape"], "d"),                      # declined
    (PICKER, "input needed", "spike", [], "e"),                              # nothing is sent
])
def test_answer_sends_exactly_the_rule_s_key_and_dumps_before_and_after(tmp_path, screen, waiting_for, expect, keys, rule):
    """`answer()` sends one key for rules c and d and none for e, which it queues for a person; always two dumps."""
    person = fake_person(tmp_path, screen)                                   # a fake page showing the dialog
    used = asyncio.run(person.answer("P1", {"waitingFor": waiting_for}, expect, True, "check"))  # under test
    assert (used, person.page.keys) == (rule, keys)                          # the rule, and exactly its key
    assert len(person.queue) == (1 if rule == "e" else 0)                    # rule e: «needs a person»
    assert len(list(person.dir.glob("*.txt"))) == 2 and len(list(person.dir.glob("*.png"))) == 2  # before and after


def test_nothing_is_sent_while_the_pane_may_show_agent_view(tmp_path):
    """After a ← or an unknown screen, every way to send input refuses until a fresh attach."""
    person = fake_person(tmp_path, PERMISSION)                               # any screen
    person.blocked = True                                                    # as after ←
    for send in (lambda: person.key("Enter"), lambda: person.type("x"), lambda: person.click_cell(1, 1),
                 lambda: person.wheel(-120), lambda: person.paste("x")):     # every way in
        with pytest.raises(RuntimeError, match="agent view"):                # refused
            asyncio.run(send())
    assert person.page.keys == []                                            # nothing reached the page
