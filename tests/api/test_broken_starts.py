"""Whatever is broken at a start: the window is there at once, says in plain words what is wrong and what to do next, and
what the person had is kept. The real app in a process of its own, on a computer with stand-in CLIs.

One table: what is broken × what the window shows within 2 s of its first answer × what is kept.
"""
import json                                                                  # what is kept
from typing import NamedTuple                                                # a line of the table

import pytest                                                                # one case a line

from tests.api.broken_start_rig import SID, Computer                         # the person's computer

AT_ONCE_S, SHOWN_S = 12.0, 2.0                                               # an interpreter's start, one second for a list
                                                                             # and a busy computer; then the words
INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # as Claude Code's own page gives it
OLD = 'case "$1" in --version) echo "1.0.3 (Claude Code)";; *) echo "error: unknown command" >&2; exit 1;; esac'


class Broken(NamedTuple):
    """A Claude Code that is broken, and what the pane shows of it."""
    claude: str                                                              # its script; "": there is none
    title: str                                                               # the card's
    says: str                                                                # words of its lines
    command: str | None                                                      # what to run next


CLIS = {
    "hangs": Broken("exec sleep 97", "No answer from Claude Code yet", "What you had is kept.", None),
    "fails": Broken('echo "made-up reason" >&2; exit 3', "Claude Code does not work here",
                    "`claude --version` failed with exit code 3: made-up reason.", INSTALL),
    "dies": Broken("kill -SEGV $$", "Claude Code does not work here",
                   "`claude --version` was ended by the system (signal 11) and printed nothing.", INSTALL),
    "has no interpreter": Broken("#!/usr/bin/env madeupnode\n", "Claude Code cannot find madeupnode",
                                 "Put madeupnode where this app finds it", INSTALL),
    "is missing": Broken("", "Claude Code was not found", "It is not installed", INSTALL),
    "is too old": Broken(OLD, "Claude Code is too old", "Claude Code 1.0.3 was found", "claude update"),
}


@pytest.mark.parametrize("what", CLIS)
def test_a_broken_cli_is_told_as_what_it_is_and_costs_the_person_nothing(what, tmp_path):
    # Catches: a window held back by a CLI that hangs (30.8 s); «not installed» for one that is there and fails; an
    # empty «No session selected» for either; the list of the person written empty meanwhile.
    broken = CLIS[what]
    computer = Computer(tmp_path, broken.claude)
    computer.had("my name for it")
    try:
        began, said = computer.timed("--no-window")
        assert said.returncode == 0 and began < AT_ONCE_S, (began, said)     # there, and the command says so
        card = computer.says(lambda state: state["terminal"]["card"]["title"] == broken.title
                             and state["terminal"]["card"], SHOWN_S)
        assert broken.says in " ".join(card.get("lines", [str(card)])) and card["command" if broken.command else "kind"] \
            == (broken.command or "waits"), card
        problem = computer.ask("state")["rows_problem"]                      # with a session selected it is said here
        assert "Claude Code" in problem["message"], problem
    finally:
        computer.typed("--stop")
    kept = json.loads((computer.data / "record.json").read_text(encoding="utf-8"))["entries"][SID]
    assert (kept["label"], kept["state"]) == ("my name for it", "open")      # as it was


def names(computer: Computer) -> list:
    """The sessions in the list, once there is one, as the person named them; the settings' problems beside."""
    return computer.says(lambda state: [row["name"] for row in state["rows"]], SHOWN_S)


def problems(computer: Computer) -> list[str]:
    """What the window says once of the files that this start could not use."""
    return [one["message"] for one in computer.ask("state")["settings"]["problems"]]


def test_a_damaged_list_comes_back_as_it_was_last_written(tmp_path):
    # Catches: every session's name, pin and place lost to one file that was cut short.
    computer = Computer(tmp_path)
    whole = computer.had("my name for it")
    (computer.data / "record.json.whole").write_text(whole, encoding="utf-8")  # as the last write left it
    (computer.data / "record.json").write_text(whole[:len(whole) // 2], encoding="utf-8")  # a full disk, a crash
    try:
        computer.typed("--no-window")
        assert names(computer) == ["my name for it"]
        (said,) = problems(computer)
        assert "damaged and is back as it was last written" in said and "record.json.unreadable-" in said
    finally:
        computer.typed("--stop")
    (aside,) = computer.data.glob("record.json.unreadable-*")
    assert aside.read_text(encoding="utf-8") == whole[:len(whole) // 2]      # what was found, for who can mend it


def test_a_damaged_list_with_no_whole_copy_begins_empty_and_names_the_file(tmp_path):
    # Catches: an empty list without a word.
    computer = Computer(tmp_path)
    (computer.data / "record.json").write_text("{", encoding="utf-8")
    try:
        computer.typed("--no-window")
        (said,) = problems(computer)
        (aside,) = computer.data.glob("record.json.unreadable-*")
        assert "begins empty" in said and aside.name in said and computer.ask("state")["rows"] == []
    finally:
        computer.typed("--stop")


def test_the_keys_and_the_settings_of_another_version_cost_their_own_lines_alone(tmp_path):
    # Catches: every key and every setting of the person back at its default for one name that is gone.
    computer = Computer(tmp_path)
    computer.had("my name for it")
    keys, settings = {"ctrl+q": "unfold", "x": "page:gone", "j": "page:down"}, {"size": 17, "made_up": 1}
    (computer.config / "keys.json").write_text(json.dumps(keys), encoding="utf-8")
    (computer.config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    try:
        computer.typed("--no-window")
        state = computer.ask("state")
        assert state["keys"] == {"ctrl+q": "unfold", "j": "page:down"} and state["settings"]["values"]["size"] == 17
        assert [("'page:gone'" in said, "made_up" in said) for said in problems(computer)] == [(False, True), (True, False)]
        assert names(computer) == ["my name for it"]
    finally:
        computer.typed("--stop")
    assert json.loads((computer.config / "keys.json").read_text(encoding="utf-8")) == keys  # their file is theirs
    assert json.loads((computer.config / "settings.json").read_text(encoding="utf-8")) == settings
