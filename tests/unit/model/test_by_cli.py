"""`model/by_cli`: the list under one heading for each CLI. Which headings there are and in what order, two CLIs that
nobody drew a sign for under one, none while there is nothing to tell apart; each heading's sessions in the person's own
order; which are folded, as a layout file keeps them. Pure: every expected value is written out here.
"""
from dataclasses import replace                                              # a row of another account

from ade.model import groups                                                 # what a hand-made group's id begins with
from ade.model.by_cli import folds, folds_from, heads_state, headings, is_heading, ordered, under  # under test
from ade.model.order import Numbers                                          # numbers by hand, pins
from ade.model.source import LINE, Capabilities, Source                      # an account
from ade.model.view import View, from_layout, to_layout                      # where the folds are kept
from tests.unit.model.test_order import ROWS, T, room, sid                   # rows 6 5 4 3 2 1 by nature

CAN = Capabilities(LINE)                                                     # nothing of it matters here


def account(id: str, cli: str, name: str, sign: "str | None" = "M1 1h1", own: str = "") -> Source:
    """An account of the CLI `cli`, called `own` by its person."""
    return Source(id, cli, name, None, CAN, sign, own)


CLAUDE, WORK, CODEX = account("", "claude", "Claude Code"), account("claude@work", "claude", "Claude Code", own="work"), \
    account("codex", "codex", "Codex")
AIDER, GOOSE = account("aider", "aider", "aider", None), account("goose", "goose", "goose", None)  # nobody drew a sign
ALL = (CLAUDE, WORK, AIDER, CODEX, GOOSE)                                    # in the accounts' order


def of(n: int, source: str):
    """Row `n` on an account."""
    return replace(room(n), key=f"{source}/{room(n).key}") if source else room(n)


def seen(rows, sources=ALL, hidden=()) -> list:
    """The headings: id, name, accounts."""
    return [(one.id, one.name, one.sources) for one in headings(rows, sources, hidden)]


def test_there_is_a_heading_for_each_account_with_a_session_in_the_accounts_order():
    # Catches: the order of the rows, a heading with nothing under it, one for two accounts of a CLI.
    rows = [of(6, "codex"), of(5, "claude@work"), of(4, ""), of(3, "aider")]
    assert seen(rows) == [("cli:", "Claude Code", ("",)), ("cli:claude@work", "Claude Code", ("claude@work",)),
                          ("cli:aider", "aider", ("aider",)), ("cli:codex", "Codex", ("codex",))]
    assert all(is_heading(id) and not groups.is_id(id) for id, _, _ in seen(rows))  # never a hand-made group's


def test_two_clis_that_nobody_drew_a_sign_for_stand_under_the_last_one():
    # Catches: a heading of letters each, «Others» among the others, two accounts of one CLI taken for two CLIs.
    rows = [of(6, "aider"), of(5, "goose"), of(4, "codex")]
    assert seen(rows) == [("cli:codex", "Codex", ("codex",)), ("cli::others", "Others", ("aider", "goose"))]
    second = account("aider@two", "aider", "aider", None, "two")
    assert [id for id, _, _ in seen([of(6, "aider"), of(5, "aider@two")], (AIDER, second))] == ["cli:aider", "cli:aider@two"]


def test_an_account_that_nobody_named_has_a_heading_of_its_own():
    # Catches: two accounts under one heading though a number tells them apart; a place that is not the account's.
    plain = account("claude@2", "claude", "Claude Code")
    rows = [of(6, "claude@2"), of(5, "claude@work"), of(4, "codex"), of(3, "")]
    assert seen(rows, (CLAUDE, WORK, CODEX, plain)) == [
        ("cli:", "Claude Code", ("",)), ("cli:claude@work", "Claude Code", ("claude@work",)),
        ("cli:codex", "Codex", ("codex",)), ("cli:claude@2", "Claude Code", ("claude@2",))]
    assert under(rows, headings(rows, (CLAUDE, WORK, CODEX, plain), ()))["claude@2/" + room(6).key] == "cli:claude@2"
    assert len(seen(rows[:1] + rows[3:], (CLAUDE, plain))) == 2              # of one CLI alone too


def test_one_cli_has_its_heading_too_and_an_empty_list_has_none():
    # Catches: «by CLI» that changes nothing with one CLI; headings that go once the row of signs left one CLI alone;
    # headings over a list with every one left out.
    assert seen([of(6, ""), of(5, "")]) == [("cli:", "Claude Code", ("",))] and seen([]) == []
    assert seen([of(6, "aider"), of(5, "goose")]) == [("cli::others", "Others", ("aider", "goose"))]
    rows = [of(6, ""), of(5, "codex"), of(4, "aider")]
    assert len(seen(rows, hidden=("codex", "aider"))) == len(seen(rows, hidden=("codex",))) == 3  # its row says it
    assert seen(rows, hidden=("", "codex", "aider")) == []


def test_under_each_the_persons_own_order_holds():
    # Catches: pins or numbers by hand lost under a heading, a pin that lifts a session over another CLI's.
    whose = {6: "codex", 5: "", 4: "codex", 3: "", 2: "", 1: "codex"}
    rows = [of(n, whose[n]) for n in range(6, 0, -1)]
    name = lambda n: f"{whose[n]}/{sid(n)}" if whose[n] else sid(n)          # its conversation, across the accounts
    at = Numbers({name(3): float(T + 10 ** 9)}, {name(1): 5.0})              # 3 moved over 5; 1 pinned
    heads = headings(rows, ALL, ())
    assert [row.key for row in ordered(rows, at, heads)] == [of(n, whose[n]).key for n in (3, 5, 2, 1, 6, 4)]
    assert under(rows, heads) == {of(n, w).key: f"cli:{w}" for n, w in whose.items()}


def test_the_folds_are_kept_with_the_layout_and_a_layout_with_none_is_as_it_was():
    # Catches: a fold lost at a restart, a new key in every layout file, a damaged file that breaks the start.
    assert folds(("cli:",), "cli:codex", True) == ("cli:", "cli:codex") and folds(("cli:", "cli:codex"), "cli:", False) == ("cli:codex",)
    heads = headings([of(6, ""), of(5, "codex")], ALL, ())
    assert heads_state(heads, ("cli:codex",)) == [
        {"id": "cli:", "name": "Claude Code", "folded": False, "pinned": False, "sources": [""]},
        {"id": "cli:codex", "name": "Codex", "folded": True, "pinned": False, "sources": ["codex"]}]
    assert "folded_clis" not in to_layout(View())
    view = View(folded_clis=("cli:", "cli::others"))
    assert from_layout(to_layout(view)).folded_clis == view.folded_clis
    assert folds_from(["cli:codex", 3, "group:1", "cli:codex"]) == ("cli:codex",) and folds_from("cli:") == ()
