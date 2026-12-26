"""Raw git output + the paths a session touched → file entries in the Diff tab's two groups, with their counts. Pure.

Git is run by `adapters.git_reader`; here its bytes are parsed. Paths are relative to the checkout's root.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the records
from enum import Enum                                                        # a file's status
from typing import Collection, Iterable, Mapping                             # read-only inputs

from ade.model.path_form import LINUX, folded                                # a path's written forms
from ade.model.paths import is_inside, relative_to_root                      # touched paths made relative

SHORT = 7                                                                    # a commit, as shown: its first characters


class Status(str, Enum):
    """What git says of a file. The last three are named with their status and not drawn."""
    MODIFIED = "modified"                                                    # tracked, changed
    ADDED = "added"                                                          # new in the index
    DELETED = "deleted"                                                      # every line removed
    RENAMED = "renamed"                                                      # `old_path` says from where
    UNTRACKED = "untracked"                                                  # every line added
    CONFLICT = "conflict"                                                    # unmerged
    SUBMODULE = "submodule"                                                  # a gitlink
    BINARY = "binary"                                                        # numstat prints `-`


@dataclass(frozen=True)
class Counts:
    """Added and removed lines: a file's, a group's sum, a row's `+n,-n`."""
    added: int                                                               # `+n`
    removed: int                                                             # `-n`


@dataclass(frozen=True)
class FileEntry:
    """One changed file of a checkout."""
    path: str                                                                # relative to the checkout's root
    status: Status                                                           # what git says
    counts: Counts | None = None                                             # None when git gives no numbers
    old_path: str | None = None                                              # a rename's source
    drawable: bool = True                                                    # False: binary, conflict, submodule


@dataclass(frozen=True)
class StatusReport:
    """`git status --porcelain=v2 --branch -z`, parsed."""
    branch: str | None                                                       # None on a detached HEAD
    ahead: int | None                                                        # None where the branch has no upstream
    no_commit: bool                                                          # a repository with no commit yet
    entries: tuple[FileEntry, ...]                                           # untracked files included
    commit: str | None = None                                                # where a detached HEAD stands: short


@dataclass(frozen=True)
class Groups:
    """The Diff tab's two groups."""
    first: tuple[FileEntry, ...]                                             # touched by the session and changed
    listed: tuple[str, ...]                                                  # touched, but git cannot report them
    second: tuple[FileEntry, ...]                                            # other changes in this folder


def _fields(raw: bytes) -> list[str]:
    """The NUL-separated fields of `-z` output, decoded as the file system does (a byte that is not UTF-8 is kept
    as an escape, so the path can be given back to git unchanged)."""
    fields = raw.split(b"\0")                                                # each record, or a path after a rename
    if fields and fields[-1] == b"":                                         # the last NUL ends the last record
        fields.pop()                                                         # nothing after it
    return [f.decode("utf-8", "surrogateescape") for f in fields]            # paths as text


def _parts(record: str, count: int) -> list[str]:
    """A record split into `count` space-separated parts, the last one the path (which may hold spaces)."""
    parts = record.split(" ", count - 1)                                     # the path keeps its spaces
    if len(parts) != count or not parts[-1]:                                 # too few fields, or no path
        raise ValueError(f"git status: malformed record {record!r}")         # said, with the record
    return parts                                                             # the fields, then the path


def _ordinary(xy: str, sub: str, path: str) -> FileEntry:
    """A `1` record: its status against HEAD from the index (X) and work tree (Y) letters."""
    if sub.startswith("S"):                                                  # a gitlink: named, not drawn
        return FileEntry(path, Status.SUBMODULE, drawable=False)             # a submodule's entry
    if xy[0] == "A":                                                         # not in HEAD
        return FileEntry(path, Status.ADDED)                                 # every line added
    if "D" in xy:                                                            # gone from the index or the work tree
        return FileEntry(path, Status.DELETED)                               # every line removed
    return FileEntry(path, Status.MODIFIED)                                  # changed (M, T)


def _branch_line(header: str, report: dict) -> None:
    """One `# branch.*` header into `report`: the commit, the branch, the ahead count. Other headers are ignored."""
    key, _, value = header[2:].partition(" ")                                # `branch.oid`, its value
    if key == "branch.oid":                                                  # the commit, or none yet
        report["no_commit"] = value == "(initial)"                           # a repository with no commit
        report["commit"] = value[:SHORT]                                     # told only without a branch
    elif key == "branch.head":                                               # the branch, or a detached HEAD
        report["branch"] = None if value == "(detached)" else value          # None when detached
    elif key == "branch.ab":                                                 # `+<ahead> -<behind>`, with an upstream
        ahead = value.split(" ")[0]                                          # `+2`
        if not (ahead.startswith("+") and ahead[1:].isdigit()):              # not the documented shape
            raise ValueError(f"git status: malformed header {header!r}")     # said, with the header
        report["ahead"] = int(ahead[1:])                                     # the count


def parse_status(raw: bytes) -> StatusReport:
    """Parse NUL-separated `git status --porcelain=v2 --branch` output: the branch header lines, ordinary, renamed,
    unmerged and untracked records (the branch and its ahead count, for the Files label).

    Against HEAD: a file added to the index is `added`, one deleted in the index or the work tree `deleted`; a
    copy is `added`; a gitlink is a `submodule` and an unmerged file a `conflict`, both not drawable. Ignored
    records (`!`) and headers other than `branch.*` are skipped; any other record raises `ValueError`. An
    untracked folder reported whole keeps its trailing `/`."""
    report = {"branch": None, "ahead": None, "no_commit": False, "commit": None}  # until the headers say otherwise
    entries, fields, i = [], _fields(raw), 0                                 # the records, read in order
    while i < len(fields):                                                   # one record at a time
        record, i = fields[i], i + 1                                         # the next one
        kind = record[:2]                                                    # `# `, `1 `, `2 `, `u `, `? `, `! `
        if kind == "# ":                                                     # a header
            _branch_line(record, report)                                     # the branch's facts
        elif kind == "1 ":                                                   # an ordinary change
            p = _parts(record, 9)                                            # 1 XY sub mH mI mW hH hI path
            entries.append(_ordinary(p[1], p[2], p[8]))                      # its status
        elif kind == "2 ":                                                   # a rename or a copy
            p = _parts(record, 10)                                           # … Xscore path, then the source
            if i >= len(fields):                                             # the source path is missing
                raise ValueError(f"git status: rename without its source {record!r}")
            old, i = fields[i], i + 1                                        # the source, its own field
            if "R" in p[1]:                                                  # renamed: the source is gone
                entries.append(FileEntry(p[9], Status.RENAMED, old_path=old))  # `old_path` says from where
            else:                                                            # copied: the source stays
                entries.append(FileEntry(p[9], Status.ADDED))                # a new file
        elif kind == "u ":                                                   # unmerged
            entries.append(FileEntry(_parts(record, 11)[10], Status.CONFLICT, drawable=False))  # named, not drawn
        elif kind == "? ":                                                   # untracked
            entries.append(FileEntry(_parts(record, 2)[1], Status.UNTRACKED))  # every line added
        elif kind != "! ":                                                   # not ignored either
            raise ValueError(f"git status: unknown record {record!r}")       # never skipped in silence
    return StatusReport(report["branch"], report["ahead"], report["no_commit"], tuple(entries),
                        None if report["branch"] else report["commit"])


def parse_numstat(raw: bytes) -> Mapping[str, Counts | None]:
    """Parse `git diff --numstat -z HEAD`: path → its counts, None for a binary file (`-\t-`). A rename is
    written `added\\tremoved\\t` then its old and new paths as two fields: it is keyed by the new path. A record
    of another shape raises `ValueError`."""
    out: dict[str, Counts | None] = {}                                       # path → counts
    fields, i = _fields(raw), 0                                              # the records, read in order
    while i < len(fields):                                                   # one record at a time
        record, i = fields[i], i + 1                                         # the next one
        parts = record.split("\t", 2)                                        # added, removed, path
        if len(parts) != 3:                                                  # not `n\tn\tpath`
            raise ValueError(f"git numstat: malformed record {record!r}")    # said, with the record
        added, removed, path = parts                                         # the path may be empty: a rename
        if path == "":                                                       # a rename: old, then new
            if i + 1 >= len(fields):                                         # the two paths are missing
                raise ValueError(f"git numstat: rename without its paths {record!r}")
            path, i = fields[i + 1], i + 2                                   # keyed by the new path
        if (added, removed) == ("-", "-"):                                   # a binary file
            out[path] = None                                                 # no numbers
        elif added.isdigit() and removed.isdigit():                          # two counts
            out[path] = Counts(int(added), int(removed))                     # its counts
        else:                                                                # anything else
            raise ValueError(f"git numstat: malformed counts {record!r}")    # said, with the record
    return out                                                               # every file of the diff


def _touched_relative(touched: Collection[str], root: str, host: str) -> tuple[dict[str, str], list[str]]:
    """The touched paths inside `root`, relative (relative → as written), and those outside it, as written."""
    inside, outside = {}, []                                                 # the two kinds
    for path in sorted(touched):                                             # a set has no order: sorted
        if not is_inside(root, path, host):                                  # outside the checkout, or relative
            outside.append(path)                                             # listed by name, as written
            continue                                                         # no diff for it
        rel = relative_to_root(root, path, host)                             # inside: never refused
        if rel:                                                              # the root itself is no file
            inside[rel] = path                                               # relative → as written
    return inside, outside                                                   # both


def split_groups(entries: Iterable[FileEntry], touched: Collection[str], root: str, host: str = LINUX) -> Groups:
    """Sort the changed files into «this session's files» (touched and changed) and «other changes»; a touched
    path git does not report goes to `listed`. `touched` holds absolute paths, as the transcript has them; `root`
    is the checkout's root they are made relative to (`model.paths.relative_to_root`).

    An entry is the session's when a touched path is its path, a rename's source, or lies in an untracked folder
    git reports whole (`dir/`). Both groups keep git's order. `listed` holds the touched paths no entry matched:
    first those inside the checkout (relative, sorted), then those outside it (as written, sorted). Names compare as
    they do on `host`: a transcript and git may spell one file in two cases there."""
    inside, outside = _touched_relative(touched, root, host)                 # relative touched paths
    names: dict[str, list[str]] = {}                                         # a name as it compares → as touched
    for path in inside:                                                      # each touched file of the checkout
        names.setdefault(folded(path, host), []).append(path)                # one, but where case is no difference
    first, second, matched = [], [], set()                                   # the groups, what was found
    for entry in entries:                                                    # in git's order
        said = [p for p in (entry.path, entry.old_path) if p is not None]    # the path, or a rename's source
        hits = {path for p in said for path in names.get(folded(p, host), ())}  # touched under either
        if entry.path.endswith("/"):                                         # an untracked folder, whole
            top = folded(entry.path, host)                                   # its name, with its slash
            hits |= {p for p in inside if folded(p, host).startswith(top)}   # a touched file inside it
        (first if hits else second).append(entry)                            # the session's, or the others'
        matched |= hits                                                      # reported by git
    listed = sorted(p for p in inside if p not in matched) + outside         # touched, but not reported
    return Groups(tuple(first), tuple(listed), tuple(second))                # the Diff tab's two groups


def sum_counts(entries: Iterable[FileEntry]) -> Counts:
    """The sums of a group: the row's `+n,-n` is this over the first group only. A file with no
    numbers (binary, untracked before its lines are counted) adds nothing."""
    counted = [e.counts for e in entries if e.counts is not None]            # files with numbers
    return Counts(sum(c.added for c in counted), sum(c.removed for c in counted))  # `+n,-n`
