"""What real CLIs send, read by the terminal readers: short cuts of recordings of Codex, `agy`, OpenCode, Pi and
Deep Agents Code (`tests/fixtures/terminal-cuts.json`), and what those cuts may hold. Would catch: a reader that follows the
specification and not the programs that speak it; a person's address, folder or session left in a fixture.
"""
import base64                                                                # the free texts, looked into as well
import json                                                                  # the fixture
import re                                                                    # what must not stand in it
from pathlib import Path                                                     # where it is

import pytest                                                                # the tables

from ade.model.terminal.program_status import Records, apply, most_urgent    # what each program says
from ade.model.terminal.stream import read                                   # the bytes, cut into sequences

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "terminal-cuts.json"  # the only one of a terminal
_FILE = json.loads(FIXTURE.read_text(encoding="utf-8"))                      # whole
CUTS = {name: cut["sent"] for name, cut in _FILE["cuts"].items()}            # what each program sent
TOKEN = _FILE["token"]                                                       # made up: the reports of 7577 are signed
#                                                                              again with it
PRIVATE = {"an e-mail address": re.compile(r"[\w.+-]+@[\w-]+\.\w+"),
           "a person's folder": re.compile(r"/(?:home|Users)/(?!user/)\w|[A-Z]:\\+Users\\"),
           "a session's id": re.compile(r"\bses_(?!madeup\d+\b)\w{8}"
                                        r"|\b(?!00000000-0000-4000-8000-)[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-")}
SEQUENCE = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|[P_][^\x1b]*\x1b\\|\[[0-?]*[ -/]*[@-~]|.)")  # any of them
BASE64 = re.compile(r"[A-Za-z0-9+/]{6,}={0,2}")                              # a word long enough to hide one of them


def private_details(text: str) -> "list[str]":
    """The kinds of private detail in a text, also inside its base64 words."""
    inside = [base64.b64decode(word[:len(word) // 4 * 4] if "=" not in word else word + "=" * (-len(word) % 4))
              for word in BASE64.findall(text)]                              # each word that could be one
    read_as = [text, *(raw.decode("utf-8", "replace") for raw in inside)]    # as it stands, and decoded
    return [kind for kind, form in PRIVATE.items() if any(form.search(one) for one in read_as)]


@pytest.mark.parametrize("planted, kind", [
    ("some.one@example.com", "an e-mail address"),                           # as it stands
    ("/home/someone/x", "a person's folder"),                                # of the three systems
    ("/var/home/someone/x", "a person's folder"),
    ("/Users/someone", "a person's folder"),
    ("C:\\Users\\someone", "a person's folder"),
    ("ses_0123456789abcdefghijkl", "a session's id"),                        # both forms of an id, neither a real one
    ("12345678-1234-7234-8234-123456789012", "a session's id"),
])
def test_the_check_sees_each_private_detail_also_in_base64(planted, kind):
    # Catches: a check that finds nothing because it looks for nothing, or that a base64 word hides from.
    for text in (f"a {planted} b", "msg=" + base64.b64encode(f"a {planted} b".encode()).decode()):
        assert private_details(text) == [kind]                               # found, and named
    assert private_details("/home/user/x ses_madeup0001 00000000-0000-4000-8000-000000000001 /root/x") == []  # made up


@pytest.mark.parametrize("name", CUTS)
def test_a_cut_holds_only_what_a_test_needs(name):
    # Catches: an address, a folder or a session of a person; a cut that carries the screen around its sequences.
    assert private_details(CUTS[name]) == []                                 # nobody's
    assert SEQUENCE.sub("", CUTS[name]).strip() == ""                        # sequences, and no word of a screen
    assert len(CUTS[name]) < 1500                                            # and short


WAITS = "blocked, permission"                                                # an approval waits
SHOWN = {                                                                    # what a row shows after each sequence
    "agy-approval": [None, "idle", "working", "working", WAITS, "working", "done"],
    "agy-opened-waiting": [None, "working", WAITS, "idle"],
    "codex-approval": ["idle", "working", WAITS, "working", "done", "working", "done"],
    "codex-quit": ["idle", "working", "done", "idle", None],                 # it clears its record as it leaves
    "codex-opened-waiting": ["working", WAITS, "working", "idle"],
    "opencode-approval": [None, "idle", *["working"] * 4, WAITS, WAITS, WAITS, "working", "working", "idle"],
    "opencode-opened-waiting": [None, "idle", *["working"] * 2, *[WAITS] * 5, "working", "working", "idle"],
    "dcode-approval": ["idle", "working", WAITS, "working", "done", "done"],
    "pi-question": ["idle", "working", "blocked, question", "working", "done"],
}


@pytest.mark.parametrize("name", SHOWN)
def test_what_a_row_shows_while_a_real_program_speaks(name):
    # Catches: an approval of a real CLI that the row does not show, or that stays after it was answered. OpenCode
    # says each state twice, for the root and for its session: the row lets go only when both have.
    held, shown = Records(), []                                              # a new terminal
    for one in read(b"", CUTS[name].encode())[0]:                            # sequence by sequence
        held = apply(held, [one])                                            # as they came
        top = most_urgent(held)                                              # what the row shows now
        shown.append(top and ", ".join(filter(None, (top.state, top.kind))))
    assert shown == SHOWN[name]                                              # what its reports say, one by one
    assert apply(Records(), read(b"", CUTS[name].encode())[0]) == held       # and the same in one piece


def test_the_words_a_real_program_adds():
    # Catches: a title or a message lost or mangled, with the padding, the length and the characters programs use.
    held = apply(Records(), read(b"", CUTS["agy-approval"].encode())[0]).kept  # the end of a turn
    assert (held[0].app, held[0].title) == ("antigravity", "Run Shell Command For Example.com")
    assert held[0].msg.startswith("Ran `curl -s https://example.com -o /root/srv-jj.txt`. It exited with code `0`")
    waiting = apply(Records(), read(b"", CUTS["opencode-approval"].encode())[0][:8]).kept  # while it waits
    assert [(one.id[:10], one.msg) for one in waiting] == [("", "Permission needs input"),
                                                           ("ses_madeup", "Permission needs input")]
