"""`ade.model.why_not`: every refusal of an act names the session, says why, and what to do instead."""
import pytest                                                                # a table of cases
from dataclasses import replace                                              # a row in another state

from ade.model import why_not
from ade.model.row import Row
from ade.model.source import ACTS, HELD, DELETE, LOGS, RESTART, STOP, Capabilities, Source

WAYS = ("open it", "open it again", "hide", "end it there", "start a new session", "try again")  # what a person can do


def row(**more) -> Row:
    """A session called «mend the bill»."""
    given = {"key": "0000000a", "kind": "background", "cwd": "/p", "started_at": 1, "id": "0000000a", "session_id": "s",
             "name": "mend the bill", "pid": None, "state": None, "status": None, "waiting_for": None, "raw": {}}
    return Row(**{**given, **more})


def source(**can) -> Source:
    """Its CLI."""
    return Source("madeup", "madeup", "Made-up CLI", None, Capabilities(HELD, **can))


def says(text: str) -> None:
    """It names the session, and a way on; no word of the program's own."""
    assert text.startswith("mend the bill ") and any(way in text for way in WAYS), text
    assert not any(word in text for word in ("does not apply", "interactive", "read-only", "None")), text


@pytest.mark.parametrize("act", [STOP, RESTART, DELETE, LOGS])
@pytest.mark.parametrize("state", [{"recorded": True}, {"kind": "interactive"}, {"moving": True},
                                   {"kind": "interactive", "recorded": True}])
def test_an_act_that_does_not_apply_now_says_what_does(act, state):
    # Catches: «does not apply», with nothing to do next; a session that is asleep said to be open in another terminal.
    text = why_not.now(replace(row(), **state), act, source())
    says(text)
    assert ("asleep" in text or "not running" in text) is bool(state.get("recorded")), text


def test_a_session_in_another_terminal_is_brought_only_by_a_cli_that_can():
    # Catches: «bring it here» where nothing can bring it.
    there = row(kind="interactive")
    assert "bring it here first" in why_not.now(there, STOP, source(bring=True, resume=("background",)))
    assert "bring" not in why_not.now(there, STOP, source())


@pytest.mark.parametrize("what", sorted(ACTS | {"bring"}))
def test_what_a_cli_never_offers_says_what_does_it(what):
    # Catches: an act that is added with no words of its own; a refusal that does not name the CLI.
    text = why_not.never(row(), what, source())
    says(text)
    assert "runs with Made-up CLI, which " in text and "does not offer" not in text, text
