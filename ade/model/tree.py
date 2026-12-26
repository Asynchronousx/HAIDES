"""Directory entries and change events → tree nodes. Pure.

`DirEntry` is what `adapters.fs_reader.list_dir` returns and `FsEvent` what `adapters.fs_watch.watch` yields: the
two shapes are stated here so that the adapters and their fakes agree on them.
"""
from __future__ import annotations

import posixpath                                                             # a path's parent: no disk
from dataclasses import dataclass, replace                                   # the records; a node marked
from typing import Collection, Iterable, Sequence                            # read-only inputs

from ade.model.changes import FileEntry, Status                              # the marks come from the status call
from ade.model.path_form import LINUX                                        # the system left out: today's
from ade.model.paths import is_inside, relative_to_root                      # confinement by path arithmetic

DIR, FILE, LINK = "dir", "file", "link"                                      # an entry's kind
ADDED, MODIFIED, DELETED = "added", "modified", "deleted"                    # an event's kind; a rename is one added
                                                                             # and one deleted


@dataclass(frozen=True)
class DirEntry:
    """One name of a directory, as read from disk."""
    name: str                                                                # the entry's name
    kind: str                                                                # DIR, FILE or LINK
    outside: bool = False                                                    # a link whose target lies outside the checkout


@dataclass(frozen=True)
class FsEvent:
    """One change under a watched root."""
    kind: str                                                                # ADDED, MODIFIED or DELETED
    path: str                                                                # absolute


@dataclass(frozen=True)
class Node:
    """One line of the tree."""
    name: str                                                                # shown
    path: str                                                                # relative to the tree's root
    kind: str                                                                # DIR, FILE or LINK
    mark: str | None = None                                                  # `modified`, `added` or `deleted`
    outside: bool = False                                                    # listed, not followed


@dataclass(frozen=True)
class Listing:
    """One directory, listed: its nodes up to the cap, and how many more there are."""
    nodes: tuple[Node, ...]                                                  # directories first, then files, by name
    more: int = 0                                                            # entries the cap left out


def _is_hidden(path: str, name: str, hidden: Collection[str]) -> bool:
    """True for a hidden folder: a bare name (`node_modules`) hides that name at any depth; a name with a slash
    (`.claude/worktrees`) hides the path that ends with it."""
    for entry in hidden:                                                     # each hidden folder
        if "/" in entry and (path == entry or path.endswith("/" + entry)):   # a path such as `.claude/worktrees`
            return True                                                      # hidden
        if "/" not in entry and name == entry:                               # a name such as `.git`
            return True                                                      # hidden
    return False                                                             # listed


def nodes_from_listing(directory: str, entries: Sequence[DirEntry], hidden: Collection[str], cap: int) -> Listing:
    """The nodes of one directory (`directory` relative to the root, `""` for the root): hidden folders left out,
    sorted, cut at `cap` with the rest counted. Sorted: directories first, then files and links, each by name
    without regard to case (the exact name breaks a tie)."""
    base = directory.strip("/")                                              # `src/` and `src` alike
    prefix = f"{base}/" if base else ""                                      # the root has no prefix
    nodes = [Node(e.name, prefix + e.name, e.kind, outside=e.outside) for e in entries  # each entry as a node
             if not _is_hidden(prefix + e.name, e.name, hidden)]             # hidden folders left out
    nodes.sort(key=lambda n: (n.kind != DIR, n.name.casefold(), n.name))     # directories first, then by name
    keep = max(cap, 0)                                                       # a negative cap keeps nothing
    return Listing(tuple(nodes[:keep]), len(nodes) - len(nodes[:keep]))     # cut, the rest counted


def apply_event(listed: Collection[str], root: str, event: FsEvent, host: str = LINUX) -> str | None:
    """The listed directory (relative to `root`) that one event changes and that must be read again, or None when
    it touches no directory the tree has listed. A create, a rename and a delete all land here.

    An added or deleted path changes its parent's listing (a rename is one of each). A modified path changes no
    listing: names and kinds stay, and the marks come from the status call. The root itself added or deleted is
    `""`. An event outside the root is None; an unknown kind raises `ValueError`. `host`: whose paths these are."""
    if event.kind not in (ADDED, MODIFIED, DELETED):                         # the vocabulary the watcher yields
        raise ValueError(f"unknown event kind {event.kind!r} for {event.path!r}")  # a broken adapter, said so
    if event.kind == MODIFIED or not is_inside(root, event.path, host):      # no listing changes; or not ours
        return None                                                          # nothing to read again
    rel = relative_to_root(root, event.path, host)                           # inside, so never refused
    parent = posixpath.dirname(rel) if rel else ""                           # the directory that holds it
    return parent if parent in listed else None                              # only a directory already listed


def _mark_of(status: Status) -> str:
    """A changed file's mark in the tree: added (new or untracked, or a rename's new name), deleted, or
    modified (everything else: changed, conflict, submodule, binary)."""
    if status in (Status.ADDED, Status.UNTRACKED, Status.RENAMED):            # a name that HEAD does not have
        return ADDED                                                         # added
    return DELETED if status is Status.DELETED else MODIFIED                 # deleted, or modified


def mark_changes(listing: Listing, entries: Iterable[FileEntry]) -> Listing:
    """The same listing with each changed file marked from the status call (modified, added, deleted), and a
    directory marked when something under it changed.

    A directory is `modified` when any changed path (a rename's old one included) lies under it. An untracked
    folder that git reports whole (`dir/`) marks itself and everything under it `added`."""
    entries = tuple(entries)                                                 # read more than once
    files = {e.path: _mark_of(e.status) for e in entries if not e.path.endswith("/")}  # path → its mark
    whole = tuple(e.path for e in entries if e.path.endswith("/"))           # untracked folders, reported whole
    changed = [e.path for e in entries] + [e.old_path for e in entries if e.old_path]  # every path that moved
    marked = []                                                              # the listing's nodes, marked
    for node in listing.nodes:                                               # each node
        if any((node.path + "/").startswith(folder) for folder in whole):    # in, or being, a new folder
            mark = ADDED                                                     # all of it is new
        elif node.kind == DIR:                                               # a folder
            under = any(p.startswith(node.path + "/") for p in changed)      # something changed below it
            mark = files.get(node.path) or (MODIFIED if under else None)     # a submodule's own mark, or below
        else:                                                                # a file or a link
            mark = files.get(node.path)                                      # its own mark, or none
        marked.append(replace(node, mark=mark))                              # the same node, marked
    return Listing(tuple(marked), listing.more)                              # the cut count unchanged
