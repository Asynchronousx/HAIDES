"""`model/search.py` and the view's filter: every typed word in
any case, in one of a row's five fields or a hidden entry's three; no text, every row and no hidden entry; the text a
part of the view, never of the layout. The folders: offered for two or more, labelled, counted, ordered, six and the
rest; one folder's rows and history; two spellings of one folder one line; the line closed lets the folder go.
«Working»: the rows whose dot is lit and the one row kept, its line's number, its place in the view. Pure: every
expected value is written out here.
"""
from dataclasses import replace                                              # a row, labelled

import pytest                                                                # cases

from ade.model import search                                                 # under test
from ade.model.claude.entry import row_from_entry                            # what a read gives
from ade.model.record import HIDDEN, Entry                                   # a hidden entry
from ade.model.source import full_key, source_of                             # a row of an account
from ade.model.view import View, from_layout, to_layout                       # the view; what the layout keeps
from ade.model.view_filter import (set_cli_row, set_filter, set_hidden_sources, set_only_working,  # what narrows it
                                   set_only_folder)

T = 1794508000000                                                            # a made-up start, milliseconds
A = row_from_entry({"id": "0000000a", "kind": "background", "cwd": "/home/user/garden", "startedAt": T,
                    "sessionId": "00000000-0000-4000-8000-00000000000a", "name": "made-up Parser", "state": "working",
                    "pid": 1})                                               # working, in garden
B = replace(row_from_entry({"id": "0000000b", "kind": "background", "cwd": "/home/user/kitchen", "startedAt": T + 1,
                            "sessionId": "00000000-0000-4000-8000-00000000000b", "name": "made-up other",
                            "state": "done"}),
            label="Soup", layer={"search": "dinner", "other": "supper"})     # labelled; a layer's word, another key
H = Entry("00000000-0000-4000-8000-0000000000c1", None, None, "interactive", "made-up gone", "Tomatoes",
          "/home/user/garden", 1, 2.0, HIDDEN, 3.0)                          # hidden, labelled


@pytest.mark.parametrize("text, keys", [
    (None, ["0000000a", "0000000b"]), ("", ["0000000a", "0000000b"]), ("   ", ["0000000a", "0000000b"]),
    ("parser", ["0000000a"]), ("PARSER", ["0000000a"]),                       # Claude Code's name, any case
    ("soup", ["0000000b"]), ("kitchen", ["0000000b"]), ("dinner", ["0000000b"]),  # the label, the folder, the layer's
    ("supper", []),                                                          # word; another key of its answer, never
    ("working", ["0000000a"]), ("turn", ["0000000b"]),                       # the state words
    ("garden working", ["0000000a"]), ("garden turn", []), ("made-up", ["0000000a", "0000000b"]),  # every word
    ("parsergarden", [])])                                                   # a word never spans two fields
def test_a_row_matches_when_every_word_stands_in_one_of_its_five_fields(text, keys):
    # Catches: a word matched in one field only (the label, or the name), any word instead of every word, a case
    # that hides a row, or a word that matches across two fields.
    assert [r.key for r in search.matching_rows([A, B], text)] == keys


@pytest.mark.parametrize("text, found", [(None, 0), ("", 0), ("tomatoes", 1), ("garden", 1), ("gone", 1),
                                        ("garden soup", 0)])
def test_a_hidden_entry_matches_by_its_label_name_and_folder_and_never_under_no_word(text, found):
    # Catches: the whole history listed under an empty line, or a hidden entry not found by its label.
    assert len(search.matching_entries([H], text)) == found


def test_the_count_and_the_view_s_text_which_never_reaches_the_layout():
    # Catches: the filter kept across a restart of the app (it is never kept), or a text of any
    # length accepted.
    assert search.count_words(3, 12) == "3 of 12"
    view = set_filter(View(), "garden")                                      # typed
    assert view.filter == "garden" and set_filter(view, None).filter is None and set_filter(view, "").filter == ""
    assert "filter" not in to_layout(view) and from_layout(to_layout(view)).filter is None
    with pytest.raises(ValueError, match="filter: at most 200 characters, not 201"):
        set_filter(View(), "x" * 201)



def _row(key: str, cwd: str):
    """A made-up row of `key` in `cwd`."""
    return row_from_entry({"id": key, "kind": "background", "cwd": cwd, "startedAt": T + int(key, 16),
                           "sessionId": f"00000000-0000-4000-8000-0000{key}", "name": "made-up", "state": "done"})


def _home(cwd: str) -> str:
    """The shown form of a made-up machine where `/var/home/user` and `/home/user` are one home."""
    for home in ("/var/home/user", "/home/user"):                            # either spelling
        if cwd == home or cwd.startswith(home + "/"):                        # under the home
            return "~" + cwd[len(home):]                                     # as the person reads it
    return cwd                                                               # as written


def _offer(cwds, shown=_home):
    """The offer of one row a `cwd`, as `(label, sessions)` pairs, and the number beyond six."""
    folders, more = search.folder_offer([_row(f"{i:08x}", c) for i, c in enumerate(cwds, 1)], shown)
    return [(f.label, f.sessions) for f in folders], more


def test_the_offer_needs_two_folders_counts_and_orders_them():
    # Catches: an offer for one folder, a count of folders not rows, an order by path or by case.
    assert _offer(["/home/user/garden", "/home/user/garden"]) == ([], 0)    # one folder: nothing
    assert _offer(["/home/user/b", "/home/user/garden", "/home/user/B", "/home/user/garden", "/home/user/a"]) == (
        [("garden", 2), ("a", 1), ("B", 1), ("b", 1)], 0)                    # most first; folded, then as written


def test_six_folders_at_most_and_the_number_of_the_others():
    # Catches: a seventh line, the rest uncounted.
    folders, more = _offer([f"/home/user/f{i}" for i in range(9)])
    assert [label for label, _ in folders] == ["f0", "f1", "f2", "f3", "f4", "f5"] and more == 3


def test_one_name_twice_takes_its_parent_and_the_same_parent_twice_the_whole_path():
    # Catches: two `api` lines nobody can tell apart; a label that is a path for every folder.
    assert _offer(["/home/user/work/api", "/home/user/play/api", "/home/user/garden"]) == (
        [("garden", 1), ("play/api", 1), ("work/api", 1)], 0)
    assert _offer(["/home/user/a/work/api", "/home/user/b/work/api", "/home/user/play/api"]) == (
        [("play/api", 1), ("~/a/work/api", 1), ("~/b/work/api", 1)], 0)      # the same name and parent: whole


def test_two_spellings_of_one_folder_are_one_line_with_the_first_rows_path():
    # Catches: `/home/…` and `/var/home/…` drawn as two folders.
    rows = [_row("0000000a", "/var/home/user/garden"), _row("0000000b", "/home/user/garden"),
            _row("0000000c", "/home/user/kitchen")]
    folders, more = search.folder_offer(rows, _home)
    assert [(f.shown, f.path, f.label, f.sessions) for f in folders] == [
        ("~/garden", "/var/home/user/garden", "garden", 2), ("~/kitchen", "/home/user/kitchen", "kitchen", 1)]
    assert [r.key for r in search.in_folder(rows, "~/garden", _home)] == ["0000000a", "0000000b"] and more == 0


@pytest.mark.parametrize("name", ["made up", "made·up", "made…up", "made\"up", "café crème"])
def test_a_name_with_a_space_a_dot_an_ellipsis_or_a_quote_is_its_own_label(name):
    # Catches: a label split, cut or escaped by the rule (the page draws it as text).
    labels = sorted([("garden", 1), (name, 1)], key=lambda pair: (pair[0].casefold(), pair[0]))  # by label
    assert _offer([f"/home/user/{name}", "/home/user/garden"]) == (labels, 0)


def test_one_folder_s_history_and_its_label_when_no_row_runs_there():
    # Catches: another folder's hidden entries in the line; no label for a folder left with no row.
    other = replace(H, session_id="00000000-0000-4000-8000-0000000000c2", cwd="/home/user/kitchen")
    assert search.entries_in_folder([H, other], "~/garden", _home) == (H,)
    assert search.matching_entries(search.entries_in_folder([H, other], "~/garden", _home), "tomatoes") == (H,)
    assert search.folder_label([A, B], "~/garden", _home) == "garden"        # among the rows, as offered
    assert search.folder_label([B], "~/gone/far", _home) == "far"           # no row: its name


def test_a_folder_opens_the_line_and_closing_the_line_lets_it_go():
    # Catches: a folder chosen with the line closed (nothing drawn), the words dropped when it is let go.
    view = set_only_folder(View(), "~/garden")                               # from a closed line
    assert (view.filter, view.only_folder) == ("", "~/garden")
    typed = set_only_folder(set_filter(view, "made"), None)                  # let go, the words kept
    assert (typed.filter, typed.only_folder) == ("made", None)
    assert set_filter(set_filter(view, "made"), None).only_folder is None   # closed: all of it goes
    assert "only_folder" not in to_layout(view) and from_layout(to_layout(view)).only_folder is None


def test_the_folders_beyond_the_six_in_order_and_at_most_sixty():
    # Catches: the rest drawn from the six, out of the offer's order, unbounded, or offered for one folder; a line that
    # says more folders than it draws once opened.
    cwds = [f"/home/user/made-up-{n:02d}" for n in range(70)]                # seventy folders, one row each
    rows = [_row(f"{i:08x}", c) for i, c in enumerate(cwds, 1)]              # in the list's order
    rest = search.folder_rest(rows, _home)                                   # beyond the six
    assert len(rest) == search.REST_SHOWN == 60 and rest[0].label == "made-up-06" and rest[-1].label == "made-up-65"
    assert search.folder_offer(rows, _home)[1] == 60                         # `n more folders`: as many as it draws
    assert search.folder_rest(rows[:8], _home)[1].label == "made-up-07" and search.folder_rest(rows[:6], _home) == ()
    assert search.folder_rest(rows[:1] * 3, _home) == ()                     # one folder: nothing at all


def _states(*states: dict) -> list:
    """A made-up row a state, keyed `00000001`, `00000002`, …; `ready=True` in one stamps it."""
    made = []                                                                # in the order given
    for i, state in enumerate(states, 1):                                    # one row each
        entry = {"id": f"{i:08x}", "kind": "background", "cwd": "/home/user/garden", "startedAt": T, "pid": i,
                 "sessionId": f"00000000-0000-4000-8000-{i:012x}", "name": "made-up", **state}  # as listed
        stamped = entry.pop("ready", False)                                  # the app's own mark, never the list's
        made.append(replace(row_from_entry(entry), ready=stamped))           # as published
    return made


WORKS, TURN = {"state": "working", "status": "busy"}, {"state": "done", "status": "idle"}  # at work; its turn
ASKS = {"state": "blocked", "status": "waiting", "waitingFor": "input needed"}  # needs you


def test_working_draws_what_works_is_ready_or_needs_the_person_and_the_row_kept():
    # Catches: one of the three left out (no word finds them together), a row at rest drawn, an order not the list's,
    # a kept row left out or drawn twice.
    rows = _states(TURN, ASKS, {**TURN, "ready": True}, {"state": "stopped"}, WORKS, {"state": "failed"},
                   {**ASKS, "waitingFor": "permission prompt"}, {"kind": "interactive", "id": None})
    assert [r.key for r in search.working_rows(rows)] == ["00000002", "00000003", "00000005", "00000007"]
    assert [r.key for r in search.working_rows(rows, "00000004")] == [
        "00000002", "00000003", "00000004", "00000005", "00000007"]          # at rest, in its place
    assert [r.key for r in search.working_rows(rows, "00000005")] == ["00000002", "00000003", "00000005", "00000007"]
    assert search.working_offer(rows) == 4                                   # what its line says


@pytest.mark.parametrize("states, offered", [((), 0), ((TURN, TURN), 0), ((WORKS, ASKS), 0), ((WORKS, TURN), 1)])
def test_working_is_offered_where_it_would_change_the_list(states, offered):
    # Catches: a line that would draw an empty list, or the list as it stands.
    assert search.working_offer(_states(*states)) == offered


def test_working_opens_the_line_takes_the_folder_s_place_and_goes_with_the_line():
    # Catches: «Working» and a folder at once, the words dropped by either, one that outlives its line or a start.
    view = set_only_working(View(), True, "0000000a")                        # from a closed line
    assert (view.filter, view.only_working, view.kept) == ("", True, "0000000a")
    folder = set_only_folder(set_filter(view, "made"), "~/garden")           # a folder instead
    assert (folder.filter, folder.only_folder, folder.only_working, folder.kept) == ("made", "~/garden", False, None)
    again = set_only_working(folder, True)                                   # and back
    assert (again.filter, again.only_folder, again.only_working, again.kept) == ("made", None, True, None)
    gone = set_only_working(set_filter(view, "made"), False)                 # let go, the words kept
    assert (gone.filter, gone.only_working, gone.kept) == ("made", False, None)
    closed = set_filter(view, None)                                          # the line closed: all of it goes
    assert (closed.filter, closed.only_working, closed.kept) == (None, False, None)
    assert not {"only_working", "kept"} & set(to_layout(view)) and not from_layout(to_layout(view)).only_working


def test_the_accounts_left_out_take_their_rows_and_their_hidden_entries_along():
    # Catches: the first account, whose id is empty, taken for «none»; an account whose id begins another's.
    keys = ("0000000a", "codex/0000000b", "codex@work/0000000c", "0000000d", "codex/0000000e")
    rows = [replace(_row("0000000a", "/home/user/garden"), key=key) for key in keys]
    hidden = [Entry(key, None, None, "background", "made up", None, "/home/user/garden", 1, 1.0, HIDDEN) for key in keys]
    assert search.held_by(rows) == {"", "codex", "codex@work"} and search.held_by([]) == frozenset()
    for out, left in (((), list(keys)), (("",), [keys[1], keys[2], keys[4]]), (("codex",), [keys[0], keys[2], keys[3]]),
                      (("codex", "codex@work"), [keys[0], keys[3]]), (("claude",), list(keys))):
        assert [r.key for r in search.listed_rows(rows, out)] == left, out
        assert [e.session_id for e in search.listed_entries(hidden, out)] == left, out


def test_an_account_left_out_opens_the_row_of_signs_and_closing_it_keeps_the_choice():
    # Catches: accounts left out with no row that says so, two orders of one choice, the first account's empty id taken
    # for none, a choice that opens the filter's line or takes the place of what it shows, one that outlives a start.
    view = set_hidden_sources(View(), ["codex", "", "codex"])                # from a closed row
    assert (view.hidden_sources, view.cli_row, view.filter) == (("", "codex"), True, None)
    beside = set_only_working(set_filter(view, "made"), True, "0000000a")    # the line's own beside it
    assert (beside.hidden_sources, beside.cli_row, beside.only_working, beside.filter) == (("", "codex"), True, True, "made")
    assert set_filter(beside, None).hidden_sources == ("", "codex")          # the line closed: still left out
    every = set_hidden_sources(beside, ())                                   # listed again: the row as it was
    assert (every.hidden_sources, every.cli_row, every.only_working) == ((), True, True)
    assert not set_hidden_sources(View(), ()).cli_row                        # nothing left out opens nothing
    assert set_cli_row(view, True) == view and set_cli_row(View(), True).cli_row
    closed = set_cli_row(beside, False)
    assert (closed.hidden_sources, closed.cli_row, closed.filter, closed.only_working) == (("", "codex"), False, "made", True)
    fewer = set_hidden_sources(closed, ("codex",))                           # one listed again: the row stays closed
    assert (fewer.hidden_sources, fewer.cli_row, set_hidden_sources(fewer, ("", "codex")).cli_row) == (("codex",), False, True)
    assert not {"hidden_sources", "cli_row"} & set(to_layout(view))          # a start lists every one
    started = from_layout({**to_layout(view), "hidden_sources": ["codex"], "cli_row": True})
    assert (started.hidden_sources, started.cli_row) == ((), False)


def _whose(*accounts: str) -> list:
    """A made-up row of each account, in one folder each."""
    return [replace(_row(f"{i:08x}", f"/home/user/f{i}"), key=full_key(id, f"{i:08x}")) for i, id in enumerate(accounts, 1)]


SAID = {"": ("Claude Code", ""), "claude@work": ("Claude Code", "Work"), "codex": ("Codex", "")}  # as `source_words` says


@pytest.mark.parametrize("text, found", [("codex", ["codex"]), ("CLAUDE", ["", "claude@work"]), ("work", ["claude@work"]),
                                         ("claude work", ["claude@work"]), ("codex work", []), ("made-up", list(SAID))])
def test_a_typed_word_finds_the_sessions_of_a_cli_and_of_an_account(text, found):
    # Catches: `codex` that finds a session only when its name says so; a word that finds every account's.
    rows = _whose(*SAID)
    assert [source_of(r.key) for r in search.matching_rows(rows, text, SAID)] == found
    gone = [replace(H, session_id=full_key(id, H.session_id), name="made-up", label=None) for id in SAID]
    assert [source_of(e.session_id) for e in search.matching_entries(gone, text, SAID)] == found
    if text != "made-up":                                                    # one account: such a word finds none
        assert search.matching_rows(rows, text) == () == search.matching_entries(gone, text)
