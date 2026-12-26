"""What the page receives of the selected session's panels: the Diff tab, the Files section, the artifacts, the subagent
strip, the file pane, the new-session panel's folders; and the answers of the commands that read what they show (a
file's diff, its text, its pieces, a picture, a subagent's items). Pure.

Split from `model/state`, whose `State` holds `Panels`. `Problem` and `CountsState`, which its rows and settings use as
well, stand here because the panels are made of them.
"""
from __future__ import annotations

from typing import NotRequired, TypedDict                                    # a part added later; JSON shapes

from ade.model.markdown import Block                                         # a Markdown file's pieces
from ade.model.worktree_state import WorktreesState                          # the worktree switch's list


class Problem(TypedDict):
    """Something that could not be read or parsed, shown as written: never a silent empty state."""
    kind: str                                                                # `list`, `shape`, `transcript`, `git`, `watch`, `layer`, `claude`, `accounts`
    message: str                                                             # the error's text
    raw: str | None                                                          # the raw output or entry, when there is one


class CountsState(TypedDict):
    """Added and removed lines."""
    added: int
    removed: int


class FileState(TypedDict):
    """One changed file in the Diff tab's index."""
    path: str
    status: str                                                              # a `model.changes.Status` value
    counts: CountsState | None
    old_path: str | None
    drawable: bool
    file_kind: str                                                           # `model.filekind`: one of its nine kinds
    two_views: NotRequired[str]                                              # as an open file's: for the menu of its head


class DiffPanel(TypedDict):
    """The Diff tab of the selected session."""
    label: str                                                               # «uncommitted, against HEAD on <branch>»
    raw: NotRequired[str]                                                    # git is not run there: a setting, on hover
    first: list[FileState]                                                   # this session's files
    listed: list[str]                                                        # touched, not reported by git
    second: list[FileState]                                                  # other changes in this folder
    untold: NotRequired[bool]                                                # its CLI does not say whose they are: all of them
    counts: CountsState                                                      # the first group's sums
    notes: list[Problem]                                                     # not a repository, no commit, no transcript, slow poll
    shown: dict[str, int]                                                    # {lines, filter_from}: 200, 12
    version: int                                                             # moves whenever a listed file's content may have


class NodeState(TypedDict):
    """One line of the tree."""
    name: str
    path: str                                                                # relative to the session's folder: `ls`
    kind: str
    mark: str | None
    outside: bool
    checkout_path: str                                                       # relative to the checkout: `open-file`
    file_kind: str                                                           # `model.filekind`: one of its nine kinds
    two_views: NotRequired[str]                                              # as `FilePaneState`'s, for the row's menu


class ListingState(TypedDict):
    """One listed directory."""
    nodes: list[NodeState]
    more: int


class FilesPanel(TypedDict):
    """The Files section of the selected session."""
    root: str                                                                # the session's `cwd`: the tree's top
    top: str                                                                 # its checkout, absolute: `root` or above it
    base: str                                                                # `root`'s place in it, "" at its top
    branch: str | None
    ahead: int | None
    listings: dict[str, ListingState]                                        # directory (relative to `root`, `""` it) → its listing
    notes: list[Problem]
    worktrees: WorktreesState | None                                         # more than one worktree: the list, the head


class ArtifactState(TypedDict):
    """One published page."""
    title: str
    url: str


class StripState(TypedDict):
    """One subagent of the strip."""
    agent: str
    type: str
    description: str
    mark: str
    elsewhere: bool


class FolderState(TypedDict):
    """A folder that New session knows: `path` is sent in `start`, `shown` is drawn (`~/…`)."""
    path: str
    shown: str                                                               # `path` as read (`model.session.shown_path`)


class FilePaneState(TypedDict):
    """What the file pane shows for the open file; its content is fetched by `file-diff` or `file`."""
    path: str
    mode: str                                                                # `diff` or `text`
    note: Problem | None
    file_kind: str                                                           # `model.filekind`: the head's glyph and colour
    two_views: NotRequired[str]                                              # `model.file_views`: the kind of one that
                                                                             # can be shown formatted too; its setting
    outside: NotRequired[bool]                                               # `model.outside`: a press opens it outside the app


class Panels(TypedDict):
    """Each panel's payload for the selected session."""
    diff: DiffPanel | None
    files: FilesPanel | None
    artifacts: list[ArtifactState]
    strip: list[StripState]
    folders: list[FolderState]
    file: FilePaneState | None
    cover: list[str]                                                         # a sleeping session's last lines
    pending: list[str]                                                       # first reads under way (`model.pending`)


class LineState(TypedDict):
    """One line of a file's diff (`model.difftext.Line`)."""
    kind: str
    old: int | None
    new: int | None
    text: str
    pieces: list[list[str]]                                                  # `[class, text]`: one of five classes, or `""`


class FileDiffState(TypedDict):
    """The answer of `file-diff`; `outside`, on a new file that is cut (its lines are the file), whether it may be
    opened outside the app (`model.outside`)."""
    path: str
    lines: list[LineState]
    cut: bool
    more: int | None                                                         # lines left out by the cap; None: not known
    note: str | None
    raw: NotRequired[str]                                                    # what the note is about, on hover
    outside: NotRequired[bool]


class FileTextState(TypedDict):
    """The answer of `file`: each line as (class, text) pairs, the class one of the highlighter's five or `""`;
    `outside`, on one that is cut, whether it may be opened outside the app (`model.outside`)."""
    path: str
    lines: list[list[list[str]]]
    cut: bool
    note: str | None
    outside: NotRequired[bool]


class FormattedState(TypedDict):
    """The answer of `file-formatted`: a file of `model.file_views` as pieces, for the page's drawer `draw` (""  with none):
    `blocks` (`model.markdown.shapes`), each block of code with its `lines` as `file` gives a file's; `data`, what a
    drawer of its own takes (`model.views`); `lines`, how many the file has; `more`, it holds more pieces than
    are drawn (its text has them all). With no pieces, `note` says what the file is when it is no text, and `why` why a
    text is not made into pieces (`cut`: it is longer than what is read): the pane shows its text then."""
    path: str
    draw: str
    blocks: list[Block]
    lines: int
    cut: bool
    more: bool
    note: str | None
    why: NotRequired[str]
    data: NotRequired[dict[str, object]]


class PictureState(TypedDict):
    """The answer of `file-picture`: a picture of one of the four kinds (`model.picture`), `kind` as a browser names it,
    its two sides in pixels, `words`, what stands under it, and `data`, the file in base64. A picture that is not shown
    has `note` alone, why; any other file has none of them."""
    path: str
    kind: str | None
    width: int
    height: int
    words: str
    data: str
    note: str | None


class ItemState(TypedDict):
    """One item of the answer of `subagent-items` (`model.subagent.Item`)."""
    kind: str
    text: str
    name: str | None
