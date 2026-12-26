"""What the About panel and `ade about` say, from the product's own fields. Pure.

The creator is the name of `maintainer` in its `Name <address>` form; the repository is shown as written, and linked
only when it is an `https://` address. A value that is empty, or names a host under the reserved domain `.invalid`, is
drawn as a placeholder (so is a maintainer of another form): the rule of the packaging build's reader
(`tools/product.py`, `placeholders`), written here again because `tools/` is not part of the app; a check ties the two.
"""
from __future__ import annotations

import re                                                                    # the maintainer, the domain
from typing import TypedDict                                                 # the answer's shape

CREATOR_PLACEHOLDER = "<creator>"                                            # drawn while no maintainer is chosen
REPOSITORY_PLACEHOLDER = "github.com/<owner>/haides"                         # drawn while no repository is chosen
NOTICE = ("HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by the makers "
          "of the coding CLIs it runs. Claude and Claude Code are trademarks of Anthropic, PBC; the names of the other "
          "CLIs belong to their makers.")                                    # the panel's last line
_PLACEHOLDER_DOMAIN = re.compile(r"[@./]invalid(?=[/:>\s]|$)", re.IGNORECASE)  # a host under `.invalid` (RFC 2606)
_MAINTAINER = re.compile(r"^\s*(?P<name>[^<>]*\S)\s*<(?P<address>[^<>\s]+@[^<>\s]+)>\s*$")  # `Name <address>`


class AboutState(TypedDict):
    """The About panel's rows, as `about` answers them."""
    name: str                                                                # the product's name
    version: str                                                             # the app's one version number
    creator: str                                                             # the maintainer's name, or the placeholder
    repository: str                                                          # as written, or the placeholder
    repository_url: str | None                                               # the repository when it is `https://`
    licence: str                                                             # as the project states it
    notice: str                                                              # `NOTICE`
    placeholders: list[str]                                                  # the fields drawn as placeholders


def _placeholder(value: str) -> bool:
    """An empty value, or one that names a host under `.invalid`: a placeholder, not a value."""
    return not value.strip() or _PLACEHOLDER_DOMAIN.search(value) is not None  # empty, or `.invalid`


def about_state(name: str, maintainer: str, repository: str, version: str, licence: str) -> AboutState:
    """The panel's rows from the product's fields: the creator from `maintainer` (`Name <address>`, not a
    placeholder), the repository as written (not a placeholder) and its link when it starts `https://`; each one that
    is not drawn as written is in `placeholders`, creator first."""
    match = None if _placeholder(maintainer) else _MAINTAINER.match(maintainer)  # a real `Name <address>`
    shown_repository = not _placeholder(repository)                          # chosen
    url = repository.strip() if shown_repository and repository.strip().startswith("https://") else None  # a link
    placeholders = [field for field, real in (("creator", match is not None), ("repository", shown_repository))
                    if not real]                                             # in the panel's order
    return AboutState(name=name, version=version,
                      creator=match.group("name") if match else CREATOR_PLACEHOLDER,  # the name alone
                      repository=repository if shown_repository else REPOSITORY_PLACEHOLDER,  # as written
                      repository_url=url, licence=licence, notice=NOTICE, placeholders=placeholders)
