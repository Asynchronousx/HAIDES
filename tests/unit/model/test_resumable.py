"""The rules of a folder's past conversations (`model.resumable`): which transcript files are read, what a start says,
which folder is the chosen one in either spelling, the dim line's words, and a row's words. Every expected value is
written out here; nothing is read from disk.
"""
import json                                                                  # transcript lines

from ade.model.claude.reading import opening                                 # what a transcript's start says
from ade.model.record import HIDDEN, LOST, Entry                             # the app's entries
from ade.model.resumable import (RESUMABLE_SHOWN, Opening, listed, note_words, resume_list,  # under test
                                 same_folder, to_read)

HOMES = ("/home/user", "/var/home/user")                                     # the home, as given and resolved
FOLDER = ("/var/home/user/garden",)                                          # the chosen folder, one spelling
SID = "3f2a9c1e-0000-4000-8000-000000000001"                                 # a made-up conversation id


def lines(*items: dict) -> bytes:
    """Transcript lines, each ended."""
    return b"".join(json.dumps(item).encode() + b"\n" for item in items)     # JSON lines


def prompt(text: str, cwd: "str | None" = "/var/home/user/garden") -> dict:
    """A person's prompt line, run in `cwd` (None: no `cwd`)."""
    line = {"type": "user", "message": {"role": "user", "content": text}}    # the recorded shape
    return {**line, "cwd": cwd} if cwd else line                             # with its folder


def entry(state: str, label: "str | None" = None, name: "str | None" = None) -> Entry:
    """An entry of the app's record for `SID`."""
    return Entry(session_id=SID, id=None, pid=None, kind="background", name=name, label=label,
                 cwd="/var/home/user/garden", first_started_at=0, last_listed=0.0, state=state)


def test_each_conversation_is_read_once_from_its_newest_file_and_never_a_subagents():
    # Catches: a conversation listed twice (two project folders hold it), its older copy read, or an old-layout
    # subagent's file read as a conversation.
    ids = ["b", "a", "agent-x1", "b", "c", "a"]                              # newest file first
    assert to_read(ids) == [0, 1, 4]                                         # b, a, c: each once, the first seen


def test_a_start_says_the_first_cwd_and_the_first_prompt():
    # Catches: the cwd of a later line (the folder after a `/cd`) taken for where it started, a meta or tool line
    # taken for the prompt, or a cut or damaged line that stops the read.
    start = (b"not json\n" + lines({"type": "system", "cwd": "/var/home/user/garden"},
                                   {"type": "user", "isMeta": True, "message": {"content": "meta words"}},
                                   prompt("made-up first   question", cwd="/var/home/user/garden/sub"),
                                   prompt("a second question", cwd="/elsewhere")) + b'{"type": "us')
    assert opening(SID, start, 7.0) == Opening(SID, "/var/home/user/garden", "made-up first question", 7.0)


def test_a_start_with_no_prompt_or_no_cwd_says_none():
    # Catches: a start whose lines hold no prompt (an assistant line only) made into a row.
    assert opening(SID, lines({"type": "assistant", "cwd": "/x", "message": {"content": []}}), None) == Opening(
        SID, "/x", None, None)
    assert opening(SID, lines(prompt("words", cwd=None)), None) == Opening(SID, None, "words", None)
    assert opening(SID, b"", None) == Opening(SID, None, None, None)


def test_the_folder_is_matched_as_written_and_through_both_spellings_of_the_home():
    # Catches: a conversation started in `/home/user/garden` (the link's spelling) not found for the folder the list
    # writes `/var/home/user/garden`; a last slash that makes another folder; a folder whose name only starts the same.
    assert same_folder("/var/home/user/garden", FOLDER, HOMES)               # as written
    assert same_folder("/home/user/garden", FOLDER, HOMES)                   # through the home's link
    assert same_folder("/var/home/user/garden/", FOLDER, HOMES)              # a last slash
    assert same_folder("/srv/link-garden", ("/home/user/garden", "/srv/link-garden"), HOMES)  # the folder resolved
    assert not same_folder("/var/home/user/garden-2", FOLDER, HOMES)         # another folder
    assert not same_folder("/var/home/user/garden/sub", FOLDER, HOMES)       # a folder under it is another


def test_a_start_is_listed_only_with_a_prompt_in_the_folder_and_not_held():
    # Catches: a conversation a row holds now offered for a resume (a copy would start), or one of another folder.
    found = Opening(SID, "/home/user/garden", "words", 1.0)                  # the folder, through the home's link
    assert listed(found, FOLDER, HOMES, held=set())                          # a row
    assert not listed(found, FOLDER, HOMES, held={SID})                      # a row of the list holds it
    assert not listed(Opening(SID, "/home/user/garden", None, 1.0), FOLDER, HOMES, set())  # no prompt
    assert not listed(Opening(SID, None, "words", 1.0), FOLDER, HOMES, set())  # no folder known
    assert not listed(Opening(SID, "/elsewhere", "words", 1.0), FOLDER, HOMES, set())  # another folder


def test_the_dim_line_says_what_was_not_searched_and_what_could_not_be_read():
    # Catches: silence when the bound stopped the search or a file failed; a wrong plural.
    assert note_words(0, 0) == ""
    assert note_words(1, 0) == "1 older file not searched"
    assert note_words(1200, 2) == "1200 older files not searched · 2 could not be read"
    assert note_words(0, 1) == "1 could not be read"


def test_a_row_says_the_apps_words_hidden_and_how_long_ago():
    # Catches: a hidden conversation not marked, an asleep one marked, a label not used, or a made-up time.
    found = Opening(SID, "/home/user/garden", "made-up words", 1000.0)       # last written at 1000 s
    rows = resume_list([found], {SID: entry(HIDDEN, label="made-up label")}, 1000.0 + 7200, 3, 1)
    assert rows == {"rows": [{"session_id": SID, "name": "made-up label", "folder": "garden", "since": "2h ago",
                              "prompt": "made-up words", "mark": "hidden"}],
                    "note": "3 older files not searched · 1 could not be read"}
    lost = resume_list([found], {SID: entry(LOST, name="made-up name")}, 1000.0, 0, 0)["rows"][0]
    assert (lost["name"], lost["since"], lost["mark"]) == ("made-up name", "just now", "")
    plain = resume_list([Opening(SID, "/x/garden", "w", None)], {}, 5.0, 0, 0)["rows"][0]
    assert (plain["name"], plain["since"], plain["folder"]) == ("3f2a9c1e", "", "garden")  # its id's start; no time


def test_at_most_fifty_rows_newest_first():
    # Catches: a list of every conversation ever, or one reordered.
    many = [Opening(f"{n:08x}-0000-4000-8000-000000000000", "/g", "w", None) for n in range(60)]  # newest first
    rows = resume_list(many, {}, 0.0, 0, 0)["rows"]                          # drawn
    assert RESUMABLE_SHOWN == 50 and len(rows) == 50 and rows[0]["name"] == "00000000" and rows[-1]["name"] == "00000031"
