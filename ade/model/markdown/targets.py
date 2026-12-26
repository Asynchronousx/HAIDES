"""Where a link or a picture of a Markdown file may lead, and the two names a file gives without saying them: a
heading's anchor, a code block's language as a file name. Pure: nothing is looked up; whether a file is there, and
inside the checkout once its links are followed, is asked when it is opened (`usecases.changes.confine`).

Three ways are open: an `http` or `https` address (by the app's one rule for a clicked address, `model.paths`), a file
inside the checkout (relative to the Markdown file's folder, or to the checkout with a leading `/`, as GitHub reads
both) and a heading of the same file. Anything else is None, and the caller leaves the source as written: another scheme
(`javascript:`, `data:`, `file:`, `mailto:`), an address that borrows the page's scheme (`//host`), a path that climbs
out, a character that is not shown.
"""
from __future__ import annotations

import posixpath                                                             # a path joined and folded as text
import re                                                                    # the forms
from urllib.parse import unquote                                             # `%20` in a path

from ade.model.markdown.shapes import ADDRESS_MOST, FILE, HEADING, WEB, Link  # what is answered; the bound
from ade.model.path_form import LINUX                                        # an address reads alike everywhere
from ade.model.paths import clean_clicked                                    # what `open-link` would open

_WEB = re.compile(r"https?://", re.IGNORECASE)                               # the two schemes that open
_LANGUAGE = re.compile(r"[A-Za-z0-9_+#-]{1,20}")                             # a fence's first word, when it names one
_SPOKEN = {"python": "py", "python3": "py", "javascript": "js", "node": "js", "typescript": "ts", "bash": "sh",
           "shell": "sh", "zsh": "sh", "console": "sh", "rust": "rs", "ruby": "rb", "csharp": "cs", "c#": "cs", "c++": "cpp",
           "kotlin": "kt", "markdown": "md", "golang": "go", "powershell": "ps1", "jsonc": "json", "patch": "diff",
           "text": "txt", "plaintext": "txt", "plain": "txt", "docker": "Dockerfile", "dockerfile": "Dockerfile",
           "make": "Makefile", "makefile": "Makefile"}                       # a language's name → its files' ending


def link_to(raw: str, title: str, folder: str) -> Link | None:
    """The link `raw` (as written between the brackets) of a file in `folder` (relative to the checkout), or None when
    it may not be followed. The hint is the target in full, with the author's `title` after it when there is one."""
    if not raw or len(raw) > ADDRESS_MOST:                                   # nothing, or no address of a person's
        return None                                                          # stays as written
    if _WEB.match(raw):                                                      # an address
        clicked = clean_clicked(raw, LINUX)                                  # as it would be opened: the hint is true
        kind, target = WEB, clicked.value if clicked and clicked.kind == "url" else None
    elif raw.startswith("#"):                                                # a place in this file
        kind, target = HEADING, unquote(raw[1:]).lower()                     # a heading's anchor
    else:                                                                    # a file, or nothing that may be opened
        kind, target = FILE, path_to(raw, folder)                            # relative to the checkout
    if not target or not target.isprintable():                               # none of the three, or one that hides
        return None                                                          # stays as written
    shown = f"#{target}" if kind == HEADING else target                      # as the person would write it
    return Link(kind=kind, target=target, hint=f"{shown} · {title}" if title.strip() else shown)


def path_to(raw: str, folder: str) -> str | None:
    """The path `raw` names, relative to the checkout: `?…` and `#…` dropped, `%20` read, `..` folded as text. None for
    another scheme, `//host`, a climb out of the checkout, a folder (`docs/`, `..`)."""
    path = unquote(re.split(r"[?#]", raw, maxsplit=1)[0])                    # the file's own part
    if not path or "\\" in path:                                             # nothing, or no path of ours
        return None                                                          # not a file
    if ":" in path.split("/", 1)[0] or path.startswith("//") or path.rsplit("/", 1)[-1] in ("", ".", ".."):
        return None                                                          # a scheme, a host, a folder: no file
    joined = path.lstrip("/") if path.startswith("/") else posixpath.join(folder, path)  # from the top, or from here
    full = posixpath.normpath(joined)                                        # `.` and `..` folded
    return None if full in (".", "..") or full.startswith("../") else full   # inside, or refused


def anchor_of(text: str, used: dict[str, int]) -> str:
    """A heading's anchor, as GitHub makes it: small letters, spaces to `-`, everything but letters, digits, `-` and `_`
    dropped, and `-1`, `-2` for the same one again. `used` counts them for the whole file."""
    name = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")   # what stays of the words
    seen = used.get(name, 0)                                                 # headings with the same words before
    used[name] = seen + 1                                                    # one more
    return f"{name}-{seen}" if seen else name                                # the first has no number


def name_of(info: str) -> str:
    """A file name for a code block's language (`python` → `code.py`), for the highlighter, which reads names; `code`
    alone, a name of no language, when the fence says nothing it could mean."""
    words = info[:200].split()                                               # a fence may say more after it
    word = words[0].strip("{}.").lower() if words else ""                    # `{.python}` is one way to write it
    if not _LANGUAGE.fullmatch(word):                                        # nothing, or no language's name
        return "code"                                                        # shown plain
    ending = _SPOKEN.get(word, word)                                         # most are their files' own ending
    return ending if ending[0].isupper() else f"code.{ending}"               # `Dockerfile` is a whole name
