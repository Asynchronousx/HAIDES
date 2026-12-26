"""A notebook (`.ipynb`) as a Markdown file's pieces: its texts read as Markdown, its code and what it printed as blocks
of code. Pure. Pictures and tables a cell made are named, not drawn: they are HTML and bytes of a program's making.
"""
from __future__ import annotations

import json                                                                  # the file
import re                                                                    # the colours of an error's text
from typing import Iterator, Mapping                                         # a cell

from ade.model.markdown import parse                                         # a cell of text
from ade.model.markdown.targets import name_of                               # its language, as a file's name
from ade.model.views.shape import Made, NotFormatted, Source                 # what is given and made

CELLS_MOST = 1_000                                                           # drawn of one notebook
PRINTED_MOST = 20_000                                                        # characters of what one cell printed
_COLOUR = re.compile(r"\x1b\[[0-9;]*m")                                      # a terminal's, in an error's text
_NONE = "it is not a notebook of the format 4"                               # the one written since 2015


def _text(value: object) -> str:
    """A text of the format: one string, or its lines."""
    return "".join(map(str, value)) if isinstance(value, list) else value if isinstance(value, str) else ""


def _printed(output: Mapping) -> str:
    """What an output shows as text; a picture and a page are named."""
    data = output.get("data") if isinstance(output.get("data"), dict) else {}  # by its kind
    if output.get("output_type") == "error":                                 # what went wrong
        return _COLOUR.sub("", "\n".join(map(str, output.get("traceback") or [])))  # as plain text
    said = _text(output.get("text")) or _text(data.get("text/plain"))        # printed, or a value
    return said + "".join(f"\n[a picture: {kind}]" for kind in data if str(kind).startswith("image/"))  # not drawn


def _cell(cell: Mapping, path: str, language: str) -> "Iterator[dict]":
    """The blocks of one cell."""
    text = _text(cell.get("source"))                                         # what the person wrote
    if cell.get("cell_type") == "markdown":                                  # words
        yield from ({k: v for k, v in block.items() if k != "line"} for block in parse(text, path)["blocks"])
        return                                                               # the lines are the cell's, not the file's
    if text.strip():                                                         # code, or a raw cell
        yield {"kind": "code", "name": language if cell.get("cell_type") == "code" else "code", "text": text}
    printed = "\n".join(filter(None, (_printed(o).strip("\n") for o in cell.get("outputs") or () if isinstance(o, dict))))
    if printed:                                                              # under its code, a line at its left
        cut = printed if len(printed) <= PRINTED_MOST else f"{printed[:PRINTED_MOST]}…"  # the text has it whole
        yield {"kind": "quote", "blocks": [{"kind": "code", "name": "code", "text": cut}]}  # told from the code


def make(source: Source) -> Made:
    """The notebook's cells, one under the other."""
    try:
        book = json.loads(source.text)                                       # the whole file
    except (ValueError, RecursionError):                                     # cut, or another thing
        raise NotFormatted("it is not valid JSON") from None                 # said
    cells = book.get("cells") if isinstance(book, dict) and book.get("nbformat") == 4 else None  # its cells
    if not isinstance(cells, list):                                          # an older one, or none
        raise NotFormatted(_NONE)                                            # said
    about = book.get("metadata") if isinstance(book.get("metadata"), dict) else {}  # what it runs on
    spoken = about.get("language_info") if isinstance(about.get("language_info"), dict) else {}  # its language
    language = name_of(str(spoken.get("name") or "python"))                  # most are Python's
    blocks = [block for cell in cells[:CELLS_MOST] if isinstance(cell, dict) for block in _cell(cell, source.path, language)]
    return Made(blocks=blocks, more=len(cells) > CELLS_MOST)                 # as a Markdown file is drawn
