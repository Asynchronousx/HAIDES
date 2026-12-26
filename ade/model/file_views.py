"""The files that the file pane shows in two ways, formatted or as their text: one table, a row a view, and that row is
all that names it: the names that take it, the view of a first start, who makes its pieces (`model.views`, pure), who
draws them (a drawer of the page, `js/drawers`), how much of a file is read. A kind's name is also that of its setting
(`model.settings`), where the person's choice for all the files of that kind is kept. Nothing else in the app names a
view: `usecases.formatted` calls the row's maker, the page the row's drawer. How to add one: `docs/architecture.md`.
Which view a file has is told by its name alone, whatever it holds.
"""
from __future__ import annotations

import re                                                                    # the names
from dataclasses import field, make_dataclass                                # a setting for each row
from typing import Mapping, NamedTuple                                       # the table, one of its rows

from ade.model.views import branches, document, drawing, notebook, sheet, webpage  # who makes the pieces
from ade.model.views.shape import Maker                                      # what each of them is

FORMATTED, TEXT = "formatted", "text"                                        # the two views
VIEWS = (FORMATTED, TEXT)                                                    # what a kind's setting may hold


class TwoViews(NamedTuple):
    """One kind of file with two views."""
    names: re.Pattern[str]                                                   # the end of the names that take it
    first: str                                                               # its view until the person chooses
    make: Maker                                                              # its text → its pieces, or why not
    draw: str                                                                # the page's drawer (`js/drawers`)
    most: "int | None" = None                                                # bytes read of one; None: as every file


def _ends(extensions: str) -> re.Pattern[str]:
    """The names that end in a dot and one of `extensions` (`a|b`), in any case, and in nothing after it."""
    return re.compile(rf"\.({extensions})\Z", re.IGNORECASE)                 # `notes.md` and a line's end is none


TABLE: Mapping[str, TwoViews] = {                                            # kind → its row
    "markdown": TwoViews(_ends("md|markdown"), FORMATTED, document.make, "markdown"),  # `.mdx` holds programs: text
    "svg": TwoViews(_ends("svg"), FORMATTED, drawing.make, "drawing"),       # the picture first
    "csv": TwoViews(_ends("csv|tsv"), FORMATTED, sheet.make, "sheet"),       # the table first
    "json": TwoViews(_ends("json|geojson|webmanifest"), TEXT, branches.make, "branches", branches.BYTES_MOST),
    "html": TwoViews(_ends("html|htm"), TEXT, webpage.make, "webpage"),      # its text first: most are read as code
    "notebook": TwoViews(_ends("ipynb"), FORMATTED, notebook.make, "markdown", branches.BYTES_MOST),  # drawn as one
}
FileViews = make_dataclass("FileViews", [(kind, str, field(default=row.first, kw_only=True)) for kind, row in TABLE.items()],
                           frozen=True, namespace={"__doc__": "How the files of each kind are shown: one of `VIEWS`."})


def two_views(name: str) -> str | None:
    """The kind of the file named `name` (a bare name or a path) when the pane can show it in both ways, else None."""
    return next((kind for kind, row in TABLE.items() if row.names.search(name)), None)  # by its extension
