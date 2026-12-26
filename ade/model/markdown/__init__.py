"""A Markdown file as a tree of known pieces, for the file pane's formatted view. Pure: a text in, plain values out.

Known: headings, paragraphs, lists, tasks, code, tables, quotes, rules, links, pictures, emphasis (`blocks` reads the
lines, `inline` the text inside them, `targets` where a link may lead). Everything else stays as it is written: HTML and
its comments, footnotes, a link that may not be followed. Nothing of the file is run, fetched or hidden, and the page
draws the answer with elements and text alone, never as HTML. The bounds are in `shapes`.
"""
from __future__ import annotations

from ade.model.markdown.document import parse                               # the one way in
from ade.model.markdown.shapes import Block, Document, Item, Link, Run, Table  # what it answers

__all__ = ["Block", "Document", "Item", "Link", "Run", "Table", "parse"]     # what the use case needs
