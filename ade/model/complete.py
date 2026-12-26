"""The «another folder» field of the new-session panel as a shell's line (completed as the person's shell does, the
most used path first, in the person's words: «an
auto completion of the most used path, just like we do in our zsh terminal»). Everything the field decides is decided
here, with nothing read: the matches and their order, what the dim line says, what is drawn grey, what →, Tab and
Enter write, whether Tab opens the list. `usecases.folders` reads what this asks for (`to_list`) and hands it back.

- An empty field (spaces only too: the text is trimmed first): the dim line empty, nothing grey, Enter starts nothing,
  Tab lists the used folders (`model.used`) in their one order.
- `~/` with nothing behind it, which the page asks for too where no folder is known: no folder is named yet, so the whole
  home is never taken by mistake; the home's folders are listed. `~` alone is the home itself.
- A bare text (no `/`, no `~` mark in front) is matched against the used folders as the list writes them (`~/…`,
  never the home's own segments) by a part of a name, any case, «how well» first (a last segment that starts with it,
  then one that holds it, then an earlier segment that holds it), then their order; with none matching, it is read
  as a path under the home. A bare text is never a folder's whole path: it is completed first.
- A path (`/…`, `~` or `~/…`; any other text with a `/` inside is read under the home, `~/` written before it): the
  entries of the directory at hand that continue its last segment (`matching`). It is a folder's whole path when that
  directory lists its last segment (or it ends in `/` and the directory was read), or when it is a used folder.
- A name right behind `~/`: the home's own entries first, then the used folders called so, wherever they are
  (`_called_so`), so that a `~/` before it hides none that the bare name finds.
- The dim line says the folder the next Enter leads to, in the form the field would hold (`~/…` for a bare text or
  one typed under `~`, absolute for one typed absolute), never with a last `/` (the root aside): the whole path, else
  the best match, else why the directory cannot be read, else `no folder matches`. Grey is the rest of the best match
  when it continues the text letter for letter. → , End and Enter write the best match; only Tab writes a last `/`.

Hidden folders are offered only once the typed name begins with a dot. Only directories are ever listed.

The text is read as `host` writes a path (`model.path_form`): where a path has a drive, `C:\\code`, `c:/code` and
`/c/code` are one text, `C:/code`, and what is written into the field is that. A network folder there is never listed
while it is typed (looking is already a connection to the machine it names); a start in it is the person's own act, so
Enter takes it as typed.

An accent is one sign with its letter, or a sign of its own after it, as the disk has the name: names are compared in
one form (`_one_form`), and what is written and what a start takes is the name as the disk has it.
"""
from __future__ import annotations

import unicodedata                                                           # the one form of a name
from dataclasses import dataclass, replace                                   # what was typed, read
from typing import Iterable, NotRequired, Sequence, TypedDict                # the names listed; the answer's shape

from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import (LINUX, inner, is_absolute, is_placeless, join, rooted, same,  # a path's
                                 unslashed)                                  # written forms
from ade.model.session import shown_path                                     # a folder as the person reads it
from ade.model.used import UsedFolder                                        # a folder sessions run in

HOME_MARK = "~"                                                              # the home, as a person types it
HOME = f"{HOME_MARK}/"                                                       # the home, its folders to come
EMPTY, BEGUN, BARE, PATH = "empty", "begun", "bare", "path"                  # the four kinds of text
NO_MATCH = "no folder matches"                                               # the dim line with nothing to offer
NO_SUCH, NO_FOLDER = "no such folder", "not a folder"                        # why a directory was not read: there is none
TO_SHOW = "choose one of your folders, or ~ for all of your home"            # the dim line of `~/` alone


class FolderMatchState(TypedDict):
    """The answer of `folders` (here, beside its rule, not in
    `model.state`): the page writes from it and decides nothing."""
    said: str                                                                # the dim line: where the next Enter leads
    suggestion: str | None                                                   # drawn grey after the typed text
    suggested: str | None                                                    # what →, End and Enter write; None: Enter starts
    completed: str | None                                                    # what Tab writes; None: nothing
    opens: bool                                                              # whether Tab opens the list
    names: list[str]                                                         # the list's rows, at most the cap
    more: int                                                                # how many rows the cap left out
    typed_directory: str                                                     # what precedes a row in the field ('': whole paths)
    absolute: str | None                                                     # the text absolute, what `start` takes; None: empty
    shown: str | None                                                        # `absolute` as read, `~/…` under the home; None: empty
    nothing: NotRequired[bool]                                               # Enter takes nothing: no folder is named
                                                                             # yet, none matches, or it is not there


@dataclass(frozen=True)
class Typed:
    """The field's text, read (`read_typed`)."""
    text: str                                                                # trimmed, as the field holds it
    kind: str                                                                # EMPTY, BEGUN, BARE or PATH
    path: str                                                                # read as a path (`~/…` for a text under the home)
    directory: str                                                           # the directory at hand, absolute
    prefix: str                                                              # its last segment: what an entry continues
    written: str                                                             # what precedes an entry in the field
    full: str                                                                # `path` absolute: a start takes it; or ""
    home: str                                                                # the home it is read against
    host: str = LINUX                                                        # the system whose paths these are


def _home_marked(text: str) -> bool:
    """`~` alone or `~/…`: the home mark (`~user` is a name, never another person's home)."""
    return text == HOME_MARK or text.startswith(HOME_MARK + "/")             # the two spellings


def absolute(typed: str, home: str, host: str = LINUX) -> str:
    """What was typed, absolute: `~` and `~/…` read against `home`, an absolute path as it is (never normalised: the
    start resolves it on disk, `link/..` is not the link's parent), any other text under the home
    (nothing is refused for its form)."""
    base = unslashed(home, host)                                             # the home, one spelling
    if typed == HOME_MARK:                                                   # the home itself
        return base                                                          # as given
    if typed.startswith(HOME_MARK + "/"):                                    # under it: `~/a/` → `<home>/a/`
        return join(base, typed[2:], host=host)                              # joined
    return join(base, typed, host=host)                                      # as typed when absolute, or under the home


def typed_parts(typed: str, home: str, host: str = LINUX) -> tuple[str, str]:
    """(the directory to list, the prefix its names must begin with): `~` lists the home; `…/` lists that directory
    with an empty prefix; `…/name` lists the parent, the prefix `name`; a text with no mark is under the home."""
    full = absolute(typed, home, host)                                       # read against the home
    if typed == HOME_MARK:                                                   # the home itself
        return full, ""                                                      # its folders, all of them
    head, _sep, prefix = full.rpartition("/")                                # the parent, the last segment
    return rooted(head, full, host), prefix                                  # `/x` lists the root, `C:/x` the drive


def typed_directory(typed: str) -> str:
    """What precedes a name in the field, in the form typed (the person's shell keeps `~/`): the
    text up to and including its last `/`; `~` alone is `~/`."""
    if typed == HOME_MARK:                                                   # the home itself
        return HOME_MARK + "/"                                               # its names follow `~/`
    return typed[:typed.rfind("/") + 1]                                      # up to the last `/`, as typed


def read_typed(typed: str, home: str, host: str = LINUX) -> Typed:
    """The field's text, trimmed and read: empty; `~/` with nothing behind it; a bare text (no `/`, no home mark, not
    absolute), read under the home when no used folder matches it; or a path (absolute, `~`, `~/…`, or a text with a
    `/` inside, read under the home: `a/b` is `~/a/b`, `..` and `~user` are bare names under the home). `host`: the
    system whose paths these are."""
    text = inner(typed.strip(), host)                                        # spaces only: empty; one form of path
    if not text:                                                             # nothing typed
        return Typed(text, EMPTY, "", "", "", "", "", home, host)            # nothing to read
    if text == HOME:                                                         # as the field begins
        return Typed(text, BEGUN, text, *typed_parts(text, home, host), text, "", home, host)  # listed, never started
    marked = _home_marked(text) or is_absolute(text, host)                   # a path as typed
    path = text if marked else f"{HOME_MARK}/{text}"                         # else under the home
    kind = PATH if marked or "/" in text else BARE                           # `a/b` is a path under the home
    directory, prefix = typed_parts(path, home, host)                        # what to list, what to continue
    return Typed(text, kind, path, directory, prefix, typed_directory(path), absolute(path, home, host), home, host)


def _by_name(name: str) -> tuple[str, str]:
    """The order of a list: by name whatever the case, the exact name breaking a tie."""
    return name.casefold(), name                                             # `Alpha` before `alpha`


def _one_form(name: str) -> str:
    """A name with each accent in one sign with its letter: as a keyboard writes it; a disk may keep them apart."""
    return unicodedata.normalize("NFC", name)


def matching(names: Iterable[str], prefix: str, cap: int) -> tuple[list[str], int]:
    """The names that begin with `prefix` whatever its case, those that begin with it in the exact case first, each
    group by name (`_by_name`); only when none begins with it, the names that contain it whatever its case.
    A hidden name only when `prefix` begins with a dot. At most `cap`, and how many are left out. Compared in one form
    (`_one_form`), given as they are."""
    hidden, prefix = prefix.startswith("."), _one_form(prefix)               # asked for by its dot
    offered = {n: _one_form(n) for n in names if hidden or not n.startswith(".")}  # hidden ones left out unasked
    folded = prefix.casefold()                                               # the typed part, case aside
    exact = sorted((n for n, one in offered.items() if one.startswith(prefix)), key=_by_name)  # as typed, first
    other = sorted((n for n, one in offered.items() if n not in exact and one.casefold().startswith(folded)),
                   key=_by_name)
    parts = (n for n, one in offered.items() if folded in one.casefold())    # that only hold it
    found = exact + other or sorted(parts, key=_by_name)
    return found[:cap], max(0, len(found) - cap)                             # shown; left out


def _how_well(folded: str, shown: str) -> int | None:
    """How well a bare text (case folded) matches a used folder as the list writes it: 0 its last segment starts with
    it, 1 its last segment holds it, 2 an earlier segment holds it, None not at all. The home mark is no segment."""
    segments = [s.casefold() for s in shown.split("/") if s and s != HOME_MARK]  # never the home's own segments
    if not segments:                                                         # the home itself, or the root
        return None                                                          # nothing to match
    if segments[-1].startswith(folded):                                      # the best
        return 0
    if folded in segments[-1]:                                               # inside the last name
        return 1
    return 2 if any(folded in s for s in segments[:-1]) else None            # an earlier name, or none


def _ranked(text: str, used: Sequence[UsedFolder]) -> list[UsedFolder]:
    """The used folders a bare text matches: how well first, then their one order (`used` is given in it)."""
    folded = text.casefold()                                                 # any case
    scored = [(_how_well(folded, f.shown), i, f) for i, f in enumerate(used)]  # each folder's rank and place
    return [f for well, _i, f in sorted((s for s in scored if s[0] is not None), key=lambda s: s[:2])]


def to_list(typed: Typed, used: Sequence[UsedFolder]) -> str | None:
    """The directory the use case lists for this text, or None: nothing for an empty field, nothing for a bare text
    a used folder matches; the home for another bare text; a path's directory at hand, but never one that must not be
    looked up (`hostile_path.barred`: a network folder, a text that names no place)."""
    if typed.kind == EMPTY or (typed.kind == BARE and _ranked(typed.text, used)):  # nothing to read
        return None
    where, host = typed.directory, typed.host                                # the directory at hand
    if is_placeless(where, host) or barred(where, host):                     # `/usr`; another machine, a device
        return None                                                          # never asked at a key
    return where                                                             # the one read


def _under(directory: str, name: str) -> str:
    """`name` under `directory`, one `/` between (the root included)."""
    return f"{directory.rstrip('/')}/{name}"                                 # `/` + `srv` → `/srv`


def _shared(matches: Sequence[str]) -> int:
    """How many characters the matches share at their beginning, letter by letter whatever the case."""
    first, size = matches[0], min(len(m) for m in matches)                   # the first match; the shortest length
    for i in range(size):                                                    # each place
        if any(m[i].casefold() != first[i].casefold() for m in matches[1:]):  # a match differs here
            return i                                                         # shared up to here
    return size                                                              # the shortest one, whole


def _forms(typed: Typed, folder: UsedFolder) -> tuple[str, ...]:
    """A used folder in the form of the text: `~/…` for a text under `~`; else absolute, as listed and under the home
    as given (on this machine `/home` is a link: a folder listed `/var/home/…` is typed either way)."""
    if typed.path.startswith(HOME_MARK):                                     # typed under the home mark
        return (folder.shown,)                                               # as the list writes it
    under = absolute(folder.shown, typed.home, typed.host) if _home_marked(folder.shown) else folder.path  # as given
    return tuple(dict.fromkeys((folder.path, under)))                        # each once


def _going_on(typed: Typed, used: Sequence[UsedFolder]) -> str | None:
    """The first used folder, in their order, that goes on from the text letter for letter, in the text's form."""
    for folder in used:                                                      # in their one order
        for form in _forms(typed, folder):                                   # in the text's form
            if len(form) > len(typed.path) and form.startswith(typed.path):  # it goes on from it
                return form                                                  # the best match
    return None                                                              # none


def _whole(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None) -> Typed | None:
    """The text when it names a folder, with the name as the disk has it: a used folder (whether or not on disk: a start
    in one that is gone is answered as any start is), or an entry of the directory at hand (or that directory itself,
    for `…/` and `~`). None when it names none."""
    path = unslashed(typed.path, typed.host)                                 # one spelling
    if any(path in _forms(typed, folder) for folder in used):                # a used one, as typed
        return typed
    if names is not None and (typed.prefix == "" or typed.prefix in names):  # on disk, as the listing says
        return typed
    there = next((n for n in names or () if _one_form(n) == _one_form(typed.prefix)), None)  # its accents written apart
    if there is not None:
        full = typed.full[:len(typed.full) - len(typed.prefix)] + there      # what a start takes: its last name changed
        return replace(typed, path=_under(typed.written, there), full=full, prefix=there)
    forms = (form for folder in used for form in _forms(typed, folder))      # or a used one, its accents apart
    known = next((form for form in forms if _one_form(form) == _one_form(path)), None)
    return None if known is None else replace(typed, path=known, full=absolute(known, typed.home, typed.host))


def _state(typed: Typed, said: str, best: str | None, tab: tuple[str | None, bool], rows: Sequence[str],
           cap: int, directory: str) -> FolderMatchState:
    """The answer: grey only where the best match continues the text letter for letter; the rows capped."""
    grey = best[len(typed.text):] if best and len(best) > len(typed.text) and best.startswith(typed.text) else None
    gone = [f"{typed.written}: {why}" for why in (NO_SUCH, NO_FOLDER)]       # as `_said` says it
    none = {"nothing": True} if said in (NO_MATCH, *gone) else {}            # a name nobody has
    return FolderMatchState(said=said, suggestion=grey, suggested=best, completed=tab[0], opens=tab[1], **none,
                            names=list(rows[:cap]), more=max(0, len(rows) - cap), typed_directory=directory,
                            absolute=typed.full or None,                     # the rows' form; what a start takes
                            shown=shown_path(typed.full, (typed.home,), typed.host) if typed.full else None)  # as read


def _said(typed: Typed, best: str | None, why: str | None) -> str:
    """The dim line with no whole path: the best match, else why the directory cannot be read, else none matches."""
    return best or (f"{typed.written}: {why}" if why else NO_MATCH)          # the note as typed, never the raw error


def _tab_whole(rows: Sequence[str]) -> tuple[str | None, bool]:
    """Tab with whole paths to offer: one is written with its `/`; several, the text stays and the list opens."""
    return (f"{rows[0]}/", False) if len(rows) == 1 else (None, len(rows) > 1)  # into it, the list, or nothing


def _bare(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
          cap: int) -> FolderMatchState:
    """A bare text: the used folders it matches, else the home's entries that continue it, all as whole paths. One
    candidate: Tab writes it with its `/`; several: the text stays and Tab opens the list."""
    rows = [f.shown for f in _ranked(typed.text, used)]                      # the used folders first
    if not rows and names is not None:                                       # none: a path under the home
        rows = [_under(typed.written, n) for n in matching(names, typed.prefix, len(names))[0]]  # `~/…`
    best = rows[0] if rows else None                                         # where Enter leads
    return _state(typed, _said(typed, best, why), best, _tab_whole(rows), rows, cap, "")  # rows are whole paths


def _tab_path(typed: Typed, every: Sequence[str]) -> tuple[str | None, bool]:
    """Tab on a path: one entry written with its `/`; several, their common beginning written when it adds to the
    text, and the list opens; none, nothing."""
    if len(every) == 1:                                                      # one folder: into it
        return f"{_under(typed.written, every[0])}/", False                  # its path and a `/`
    if not every:                                                            # nothing continues it
        return None, False                                                   # nothing written, nothing opens
    spelled = every[0][:_shared(every)]                                      # in the names' own spelling
    text = _under(typed.written, spelled)                                    # the shared beginning, in the form typed
    return (text if len(spelled) >= len(typed.prefix) and text != typed.path else None), True  # it adds, or not


def _called_so(typed: Typed, used: Sequence[UsedFolder], every: Sequence[str]) -> list[str]:
    """For a name right behind `~/`: the used folders called so, wherever they are, as the list writes them. As a bare
    name finds them while the home has none that matches; beside the home's own (`every`) only those whose own name
    begins with it, so that a letter and Tab still go into the home's one folder. No folder twice."""
    if typed.written != HOME or not typed.prefix:                            # another directory at hand, or no name
        return []                                                            # its own entries alone
    own, text = [HOME + name for name in every], typed.prefix.casefold()     # in the list's form; any case
    return [f.shown for f in _ranked(typed.prefix, used) if not own or (
        _how_well(text, f.shown) == 0 and not any(same(f.shown, one, typed.host) for one in own))]


def _path(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
          cap: int) -> FolderMatchState:
    """A path: a folder's whole path starts with Enter; else the first used folder that goes on from it letter for
    letter, else the first entry that continues its last segment, else the first used folder of that name (a name
    behind `~/`). With such used folders the rows are whole paths: they lie in different places."""
    every = matching(names, typed.prefix, len(names))[0] if names is not None else []  # every entry that continues
    others = _called_so(typed, used, every)                                  # and where else it is a folder's name
    whole = [_under(typed.written, n) for n in every] + others if others else []  # all in one form
    offered = (_tab_whole(whole), whole, cap, "") if others else (_tab_path(typed, every), every, cap, typed.written)
    if (named := _whole(typed, used, names)) is not None:                    # a folder: Enter starts in it
        return _state(named, unslashed(named.path, typed.host), None, *offered)  # `~/code/` → `~/code`, a root whole
    best = _going_on(typed, used) or (_under(typed.written, every[0]) if every else None)  # where Enter leads
    best = best or (others[0] if others else None)                           # none in the home: elsewhere
    if best is None and names is None and why is None:                       # never looked at: the start answers for it
        return _state(typed, unslashed(typed.path, typed.host), None, *offered)
    return _state(typed, _said(typed, best, why), best, *offered)


def _begun(typed: Typed, names: Sequence[str] | None, why: str | None, cap: int) -> FolderMatchState:
    """`~/` alone: the home's folders, listed; nothing to write, and nothing that Enter takes."""
    every = matching(names, typed.prefix, len(names))[0] if names is not None else []  # the home's, no hidden one
    said = TO_SHOW if every else _said(typed, None, why)                     # or why there is nothing to show
    return {**_state(typed, said, None, (None, bool(every)), every, cap, typed.written), "nothing": True}


def _empty(used: Sequence[UsedFolder], cap: int) -> FolderMatchState:
    """An empty field: nothing said, nothing written, no start; Tab lists the used folders in their order."""
    rows = [f.shown for f in used]                                           # in their one order
    return FolderMatchState(said="", suggestion=None, suggested=None, completed=None, opens=bool(rows),
                            names=rows[:cap], more=max(0, len(rows) - cap), typed_directory="", absolute=None,
                            shown=None)                                      # nothing typed: nothing to write


def answer(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
           cap: int) -> FolderMatchState:
    """The field's answer for `typed` (`read_typed`), given the used folders in their order (`model.used`), the
    names of the directory `to_list` named (None when nothing was read or it could not be), why it could not be read
    (the app's words), and the list's cap."""
    if typed.kind == EMPTY:                                                  # nothing typed
        return _empty(used, cap)
    if typed.kind == BEGUN:                                                  # no folder named yet
        return _begun(typed, names, why, cap)
    if typed.kind == BARE:                                                   # a name
        return _bare(typed, used, names, why, cap)
    return _path(typed, used, names, why, cap)                               # a path
