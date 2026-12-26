"""The git worktrees of a session's repository (the worktree switch), and with them the other checkouts the session
worked in (`switch_rows`, `switch_state`). Pure.

`git worktree list --porcelain -z` prints one record per worktree, each attribute ended by a NUL and the record by
one more: `worktree <folder>`, then `HEAD <commit>`, `branch refs/heads/<name>` or `detached`, and perhaps `bare`,
`locked [<why>]`, `prunable [<why>]`. Split on NULs, a folder holding a space or a newline stays one field. Git prints
every folder with its links resolved, so the session's own worktree is the entry whose folder equals its checkout's
root as `git rev-parse --show-toplevel` printed it (`usecases._checkout.Checkout.root`), never a test on the text
of the row's folder (on the person's machine `/home` is a link to `/var/home`). `host` is the system whose paths
these are: two folders are one as `model.path_form.same` says.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # one listed worktree
from typing import Sequence                                                  # the list; the homes

from ade.model.changes import SHORT                                          # a commit's characters that are shown
from ade.model.path_form import LINUX, inner, is_absolute, same, tidy        # a path's written forms
from ade.model.session import shown_path                                     # a folder as the person reads it
from ade.model.worktree_state import WorktreesState, WorktreeState           # what the page receives

OWN_WORD = "this session's"                                                  # the list's mark on the session's own
OTHER_WORD = "other worktree"                                                # the head's word when another one is shown
OTHER_FOLDER_WORD = "other folder"                                           # the head's word when a worked-in one is shown
WORKED_WORD = "worked in by this session"                                    # the list's mark on a checkout worked in
_NOT_LISTED = "is not a worktree of this session's repository: nothing changed"  # a refused path's words
_BRANCH = "refs/heads/"                                                      # a branch's full name starts so


@dataclass(frozen=True)
class Worktree:
    """One worktree as git lists it."""
    folder: str                                                              # its top, links resolved
    branch: str | None                                                       # its branch's short name; None: detached
    commit: str | None                                                       # where its HEAD stands; None: no commit yet


def parse_worktrees(raw: bytes, host: str = LINUX) -> tuple[Worktree, ...]:
    """Every worktree of the output, in git's order; a bare entry and one whose folder is gone (`prunable`) are
    left out. `ValueError` in words when the output ends inside a record (cut by the byte bound) or a record has no
    folder; nothing printed lists nothing."""
    fields = raw.decode("utf-8", "surrogateescape").split("\0")              # one attribute each; "" ends a record
    if raw and fields[-2:] != ["", ""]:                                      # a whole output ends with two NULs
        raise ValueError("git worktree list: the output ends inside a record")  # cut short: said
    out, record = [], {}                                                     # the worktrees; the record being read
    for field in fields[:-1]:                                                # the last split is after the end
        if field:                                                            # one attribute of the record
            name, _, value = field.partition(" ")                            # `HEAD 1a2b…`, `detached`
            record[name] = value                                             # kept by its name
            continue                                                         # the next attribute
        if "worktree" not in record:                                         # a record git never prints
            raise ValueError("git worktree list: a record without its folder")  # said
        if "bare" not in record and "prunable" not in record:                # a worktree that can be shown
            branch = record.get("branch")                                    # `refs/heads/x`, or none
            out.append(Worktree(inner(record["worktree"], host), branch.removeprefix(_BRANCH) if branch else None,
                                record.get("HEAD") or None))                 # its three facts
        record = {}                                                          # the next record
    return tuple(out)                                                        # in git's order


def label(tree: Worktree) -> str:
    """What the list shows beside a folder: its branch, or the short commit its detached HEAD stands at."""
    return tree.branch or (tree.commit or "")[:SHORT]                        # `main`, or `1a2b3c4`


def own_first(trees: Sequence[Worktree], own_root: str, host: str = LINUX) -> tuple[Worktree, ...] | None:
    """The list with the session's own worktree first (the entry whose folder is `own_root`, git's resolved top of
    its checkout), the others in git's order; None when no entry is the session's own."""
    own = [t for t in trees if same(t.folder, own_root, host)]               # exactly one, or none
    return (own[0], *(t for t in trees if not same(t.folder, own_root, host))) if own else None  # then the rest


def accepted(trees: Sequence[Worktree], path: str | None, own_root: str, host: str = LINUX) -> str | None:
    """The folder a `worktree` command's path picks: the listed folder for another worktree; None for the session's
    own (left out, or spelled as listed); `ValueError` in words for a path the list does not name (a folder of the
    checkout, another repository, a relative path)."""
    if path is None:                                                         # left out: the session's own
        return None                                                          # back to it
    folder = tidy(path, host) if is_absolute(path, host) else path           # a trailing slash names the same folder
    if same(folder, own_root, host):                                         # the session's own, spelled as listed
        return None                                                          # read as none
    listed = next((t.folder for t in trees if same(t.folder, folder, host)), None)  # named by the list
    if listed is not None:                                                   # one of its folders
        return listed                                                        # picked, as git spells it
    raise ValueError(f"{path} {_NOT_LISTED}")                                # refused, nothing changes


def _row(tree: Worktree, own_root: str, shown: str, homes: Sequence[str], host: str) -> WorktreeState:
    """One worktree as the list draws it: its folder as the person reads it, its branch, whether it is the session's
    own and whether it is the one Files shows (`shown`)."""
    return WorktreeState(folder=tree.folder, shown=shown_path(tree.folder, homes, host), branch=label(tree),
                         own=same(tree.folder, own_root, host), picked=same(tree.folder, shown, host))  # one row


def worktree_rows(trees: Sequence[Worktree], own_root: str, picked: str | None, homes: Sequence[str],
                  host: str = LINUX) -> list[WorktreeState]:
    """Each worktree as a row of the list (the answer of `worktrees` too): the session's own first, each folder as
    the person reads it (`homes`: the home as given and resolved), the one shown marked (`picked`, None: the own;
    a pick the list does not name marks the own). None is the session's own: no row."""
    ordered = own_first(trees, own_root, host) or ()                         # the own first; none found: no row
    listed = picked is not None and any(same(t.folder, picked, host) for t in ordered[1:])  # another one, listed
    return [_row(t, own_root, picked if listed else own_root, homes, host) for t in ordered]  # one row each


def worktrees_state(trees: Sequence[Worktree], own_root: str, picked: str | None, homes: Sequence[str],
                    own_head: str, host: str = LINUX) -> WorktreesState | None:
    """The list and the head's words as the page receives them: None with one worktree, or when none is the
    session's own (the head as before). `picked` is the folder shown (None: the own), `homes` the home as given
    and resolved, `own_head` the session's folder as the person reads it (the head while the own is shown)."""
    rows = worktree_rows(trees, own_root, picked, homes, host)               # the own first, the shown one marked
    if len(rows) < 2:                                                        # nothing to switch between
        return None                                                          # the head as before
    another = picked is not None and not rows[0]["picked"]                   # the own is not the one shown
    other = next((t for t in trees if another and same(t.folder, picked, host)), None)  # another one shown
    shown = other.folder if other else None                                  # its folder; None: the own
    return WorktreesState(rows=rows, head=shown_path(shown, homes, host) if shown else own_head,
                          other_word=OTHER_WORD if other else None,          # said in words, never a colour
                          commit=label(other) if other and other.branch is None else None,  # where the branch stands
                          own_word=OWN_WORD)                                 # the own row's mark


def switch_rows(trees: Sequence[Worktree], own_root: str, picked: str | None, homes: Sequence[str],
                worked: Sequence[str], host: str = LINUX) -> list[WorktreeState]:
    """The switch's rows (the answer of `worktrees` too): with no folder `worked` in, exactly `worktree_rows`; else
    the session's own (git's, or made with no branch outside a repository), its worktrees, then each checkout worked
    in (`worked`: tops as git prints them, in order) with no branch and `worked`, the one shown marked alone."""
    if not worked:                                                           # no other checkout: the worktree switch
        return worktree_rows(trees, own_root, picked, homes, host)           # exactly as before
    ordered = own_first(trees, own_root, host) or (Worktree(own_root, "", None),)  # outside a repository: made
    others = [*worked, *(t.folder for t in ordered[1:])]                     # what a pick may name
    shown = picked if picked is not None and any(same(f, picked, host) for f in others) else own_root  # Files shows
    rows = [_row(t, own_root, shown, homes, host) for t in ordered]          # the worktrees
    return rows + [WorktreeState(folder=f, shown=shown_path(f, homes, host), branch="", own=False,
                                 picked=same(f, shown, host), worked=True) for f in worked]  # then those worked in


def switch_state(trees: Sequence[Worktree], own_root: str, picked: str | None, homes: Sequence[str], own_head: str,
                 worked: Sequence[str], host: str = LINUX) -> WorktreesState | None:
    """What the page receives for the Files switch: with no folder `worked` in, exactly `worktrees_state`; else the
    rows of `switch_rows`, the head the folder shown as the person reads it (`own_head` for the own), «other folder»
    for a checkout worked in or «other worktree» for a worktree, and both rows' marks."""
    if not worked:                                                           # no other checkout: the worktree switch
        return worktrees_state(trees, own_root, picked, homes, own_head, host)  # exactly as before
    rows = switch_rows(trees, own_root, picked, homes, worked, host)         # the own first, the shown one marked
    shown = next((r for r in rows[1:] if r["picked"]), None)                 # another one shown, or the own
    tree = next((t for t in trees if shown and not shown.get("worked") and t.folder == shown["folder"]), None)
    word = None if shown is None else (OTHER_FOLDER_WORD if shown.get("worked") else OTHER_WORD)  # said in words
    return WorktreesState(rows=rows, head=shown["shown"] if shown else own_head, other_word=word,
                          commit=label(tree) if tree and tree.branch is None else None,  # a detached worktree shown
                          own_word=OWN_WORD, worked_word=WORKED_WORD)        # both marks
