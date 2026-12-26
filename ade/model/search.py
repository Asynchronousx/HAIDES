"""The filter over the list and the history. Pure.

What is typed is split into words; a row matches when every word, in any case, stands in one of its five fields: what it
is called (`model.session_name.shown_name`), its CLI's name, its folder's name, an optional layer's `search` word and its
state words (`model.session.state_words`); a hidden entry matches by its three: what it is called, its CLI's name and its
folder's name. («Its CLI's name» there is the one the CLI gave the session.) While there are several accounts the name of
the CLI a session runs on and the name of its account are two more fields of both (`said`, by the account's id:
`model.source_state.source_words`), so that `codex` finds every session of Codex. So a session that nobody has named is found by the signs of its id that stand in the list, and one that has
a name is not. With no word (no text, or spaces only) every row matches and no hidden entry does: the history is not listed
whole under an empty line.

The folders offered in the line, and one folder chosen there: a folder is the one a row runs in, as the person reads it
(`~/work/api`: `usecases.sessions.Sessions.shown`, given here as a function, so that two spellings of one folder are one
line and nothing is read here); its label is its name, its parent's name and its name when two folders share a name,
its whole path when even those are the same; the offer is drawn for two folders or more, most
sessions first, then by label (case-folded, then as written), six at most and the number of the others.

The accounts left out by the row of the CLIs' signs take their rows along (`listed_rows`: whose a row is, its key says, `model.source.source_of`), and the hidden
entries that are their own; every offer counts the rows that are left.

«Working», offered in the line too: the rows whose dot is lit, that is working, «ready» and those that need the
person, together (the typed words stay literal: `working` never finds a «ready» row). Offered while it would change
the list: a row active and a row at rest.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a folder of the offer
from pathlib import PurePosixPath                                            # a folder's parent, lexically
from typing import Callable, Collection, Mapping, Sequence                   # the shown form; read-only inputs

from ade.model.layer_answer import search_word                              # an optional layer's one word
from ade.model.led import WORDS                                              # what finds the one that leads, and its own
from ade.model.paths import folder_name                                      # a folder's name, the one rule
from ade.model.record import Entry                                           # a hidden entry
from ade.model.session import Row, state_words, tone_of                      # a row; its words; its dot's tone
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.source import source_of                                       # whose a row is


def words(text: str | None) -> tuple[str, ...]:
    """The typed words, folded for a comparison in any case; none for no text."""
    return tuple(w.casefold() for w in (text or "").split())                 # split on any white space


def _holds(fields: Sequence[str | None], wanted: Sequence[str]) -> bool:
    """True when every word of `wanted` stands in one of `fields` (a word never spans two of them)."""
    folded = [f.casefold() for f in fields if f]                             # the fields that say something
    return all(any(w in f for f in folded) for w in wanted)                  # every word, somewhere


def row_fields(row: Row) -> tuple[str | None, ...]:
    """A row's five fields: what it is called, its CLI's name, its folder's name, a layer's `search` word, its state
    words."""
    return (shown_name(row), row.name, folder_name(row.cwd), search_word(row.layer),  # the layer's one word read
            state_words(row).text)                                           # what the row draws, and its CLI's name


def entry_fields(entry: Entry) -> tuple[str | None, ...]:
    """A hidden entry's three fields: what it is called, its CLI's name, its folder's name."""
    return (shown_name(entry), entry.name, folder_name(entry.cwd))           # what the history draws, and that name


Said = Mapping[str, Sequence[str]]                                           # an account's id → its CLI's name, its own
NOBODY: Said = {}                                                            # one account: nothing more to find by


def matching_rows(rows: Sequence[Row], text: str | None, said: Said = NOBODY,
                  led: Collection[str] = ()) -> tuple[Row, ...]:
    """The rows of `rows` that hold every word of `text`, in their order; all of them for no word. `said` is what finds
    the sessions of each account; `led` are the keys of those that `model.led.WORDS` find."""
    wanted = words(text)                                                     # the words typed
    more = {key: (WORDS,) for key in led}                                    # beside what each row says itself
    return tuple(r for r in rows if _holds((*row_fields(r), *said.get(source_of(r.key), ()), *more.get(r.key, ())),
                                           wanted))                          # in order


def matching_entries(entries: Sequence[Entry], text: str | None, said: Said = NOBODY) -> tuple[Entry, ...]:
    """The hidden entries that hold every word of `text`, in their order; none for no word. `said` as for the rows."""
    wanted = words(text)                                                     # the words typed
    return tuple(e for e in entries if _holds((*entry_fields(e), *said.get(source_of(e.session_id), ())), wanted)) \
        if wanted else ()                                                    # none under no word


def count_words(drawn: int, total: int) -> str:
    """The Sessions head's count while the filter's line is open: `n of m`."""
    return f"{drawn} of {total}"                                             # the rows drawn, of those there are


OFFER_SHOWN = 6                                                              # the folders offered at most
REST_SHOWN = 60                                                              # the folders beyond them, drawn unfolded
Shown = Callable[[str], str]                                                 # a `cwd` → the folder as the person reads it


@dataclass(frozen=True)
class Folder:
    """A folder the drawn rows run in, as the offer writes it."""
    shown: str                                                               # as the person reads it: what is chosen
    path: str                                                                # the `cwd` of its first row: what is sent
    label: str                                                               # its name, else its parent's and its name
    sessions: int                                                            # its rows drawn, asleep ones included


def folders(rows: Sequence[Row], shown: Shown) -> tuple[Folder, ...]:
    """Every folder `rows` run in, one a folder as the person reads it, labelled, counted, in the offer's order."""
    first: dict[str, str] = {}                                               # shown form → its first row's `cwd`
    counts: dict[str, int] = {}                                              # shown form → its rows
    for row in rows:                                                         # in the list's order
        where = shown(row.cwd)                                               # two spellings: one folder
        first.setdefault(where, row.cwd)                                     # the first row's path is sent back
        counts[where] = counts.get(where, 0) + 1                             # every row, asleep ones included
    labels = folder_labels(list(first))                                      # names, made distinct
    found = [Folder(w, first[w], labels[w], counts[w]) for w in first]       # one a folder
    return tuple(sorted(found, key=lambda f: (-f.sessions, f.label.casefold(), f.label)))  # most first, then by label


def folder_offer(rows: Sequence[Row], shown: Shown) -> tuple[tuple[Folder, ...], int]:
    """The offer: the first folders, six at most, and how many more the line of the rest draws (`folder_rest`: sixty
    at most); nothing for fewer than two folders."""
    every = folders(rows, shown)                                             # all of them, in order
    if len(every) < 2:                                                       # one folder: nothing to choose
        return (), 0                                                         # nothing drawn
    return every[:OFFER_SHOWN], min(REST_SHOWN, max(0, len(every) - OFFER_SHOWN))  # the first, and `n more folders`


def folder_rest(rows: Sequence[Row], shown: Shown) -> tuple[Folder, ...]:
    """The folders beyond the first six, in the offer's order, sixty at most (the page draws them when the person unfolds the
    line `n more folders`); nothing for fewer than two folders."""
    every = folders(rows, shown)                                             # all of them, in order
    if len(every) < 2:                                                       # one folder: nothing to choose
        return ()                                                            # nothing drawn
    return every[OFFER_SHOWN:OFFER_SHOWN + REST_SHOWN]                       # after the first, bounded


def folder_labels(places: Sequence[str]) -> dict[str, str]:
    """Each folder's label: its name; a name shared by two: its parent's name and its name; still shared: the folder
    as the person reads it, whole (`B` and `b` are two names: two folders on this system)."""
    named = _distinct(places, {p: folder_name(p) for p in places})          # by name
    return _distinct(places, named, whole=True)                              # still shared: whole


def _distinct(places: Sequence[str], labels: dict[str, str], whole: bool = False) -> dict[str, str]:
    """`labels`, a label shared by two places given the next form: with the parent, or `whole`."""
    seen: dict[str, int] = {}                                                # label → how many hold it
    for place in places:                                                     # each folder once
        seen[labels[place]] = seen.get(labels[place], 0) + 1                 # counted as written
    shared = {p for p in places if seen[labels[p]] > 1}                      # the ones to tell apart
    return {p: (p if whole else _with_parent(p)) if p in shared else labels[p] for p in places}  # the next form


def _with_parent(place: str) -> str:
    """`work/api` for `~/work/api`; a folder with no parent but the root or `~` is written whole."""
    parts = PurePosixPath(place).parts                                       # lexical: `('~', 'work', 'api')`
    return "/".join(parts[-2:]) if len(parts) > 2 else place                 # its parent's name and its own


def folder_label(rows: Sequence[Row], folder: str, shown: Shown) -> str:
    """The chosen folder's label, as the offer wrote it among the rows' folders; its name when no row runs there."""
    return next((f.label for f in folders(rows, shown) if f.shown == folder), folder_name(folder))  # as offered


def in_folder(rows: Sequence[Row], folder: str, shown: Shown) -> tuple[Row, ...]:
    """The rows that run in `folder` (as the person reads it), in their order."""
    return tuple(r for r in rows if shown(r.cwd) == folder)                  # one spelling or another


def entries_in_folder(entries: Sequence[Entry], folder: str, shown: Shown) -> tuple[Entry, ...]:
    """The hidden entries of `folder`, in their order."""
    return tuple(e for e in entries if shown(e.cwd) == folder)               # the history of that folder only


def held_by(rows: Sequence[Row]) -> frozenset[str]:
    """The accounts, by their ids, that have a session among the rows."""
    return frozenset(source_of(r.key) for r in rows)                         # each once


def listed_rows(rows: Sequence[Row], hidden: Collection[str]) -> tuple[Row, ...]:
    """The rows of every account but the `hidden` ones, in their order."""
    return tuple(r for r in rows if source_of(r.key) not in hidden)          # none hidden: all of them


def listed_entries(entries: Sequence[Entry], hidden: Collection[str]) -> tuple[Entry, ...]:
    """The history's entries of every account but the `hidden` ones, in their order."""
    return tuple(e for e in entries if source_of(e.session_id) not in hidden)  # an entry's id is a key too


def working_rows(rows: Sequence[Row], kept: str | None = None) -> tuple[Row, ...]:
    """The rows «Working» draws, in their order: every row whose dot is lit (it works, is «ready» or needs you:
    `model.session.tone_of`), not one that waits for what it started, and the row `kept`, at rest or not."""
    return tuple(r for r in rows if tone_of(r) not in ("dim", "waits") or r.key == kept)  # the dot's one rule, never a second one


def working_offer(rows: Sequence[Row]) -> int:
    """How many rows the line «Working» says it would draw; 0, not offered, when none is active or every one is."""
    found = len(working_rows(rows))                                          # those whose dot is lit
    return found if found < len(rows) else 0                                 # nothing to leave out: no line
