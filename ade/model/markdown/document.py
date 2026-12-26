"""A Markdown file as a tree of known pieces: its lines into blocks (`blocks`), then the words of every block into runs
(`inline`), once all its references are known. Pure, and total: any text gives a document, never an error.
"""
from __future__ import annotations

import posixpath                                                             # the file's folder
import re                                                                    # the first line of a front matter

from ade.model.markdown.blocks import Notes, Reader                          # the lines
from ade.model.markdown.inline import runs_of                                # the words
from ade.model.markdown.shapes import PICTURES_MOST, RUNS_MOST, Block, Document, Run  # what is made; the bounds
from ade.model.markdown.targets import anchor_of                             # a heading's anchor

_FRONT_MOST = 200                                                            # lines of a front matter
_KEY = re.compile(r"[\w-]+[ \t]*:")                                          # how its first line starts


def parse(text: str, path: str) -> Document:
    """The document `text` is, the file at `path` (relative to the checkout: its links are read from its folder)."""
    lines = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")  # one kind of line's end
    front, rest = _front(lines)                                              # its settings, when it starts with some
    notes = Notes()                                                          # the bound, the references
    blocks = front + Reader(rest, notes, first=len(lines) - len(rest) + 1).read()  # the lines, each numbered
    _Words(posixpath.dirname(path), notes.labels).read(blocks)               # their words
    return Document(blocks=blocks, lines=len(lines), cut=notes.cut)          # what the page draws


def _front(lines: list[str]) -> tuple[list[Block], list[str]]:
    """A front matter (`---`, `key: value` lines, `---`, first in the file) as a block of code, and what follows it."""
    if lines[0].rstrip() != "---" or not _KEY.match(lines[1] if len(lines) > 1 else ""):  # a rule, or words
        return [], lines                                                     # none
    end = next((n for n, line in enumerate(lines[1:_FRONT_MOST], 1) if line.rstrip() in ("---", "...")), None)  # its end
    if end is None:                                                          # never closed
        return [], lines                                                     # a rule over a paragraph
    front = Block(kind="code", text="\n".join(lines[1:end]), name="code.yaml", line=1)  # as written, coloured
    return [front], lines[end + 1:]                                          # and the page after it


class _Words:
    """Reads the words of every block of one file, within the file's bounds."""

    def __init__(self, folder: str, labels: dict[str, tuple[str, str]]):
        """Nothing read yet."""
        self.folder, self.labels, self.anchors = folder, labels, {}          # where links start; references; headings
        self.left, self.pictures = RUNS_MOST, PICTURES_MOST                  # runs, pictures

    def read(self, blocks: list[Block]) -> None:
        """Every block's words, the inner ones too, in the order of the file."""
        for block in blocks:                                                 # from the top
            if "runs" in block:                                              # a heading, a paragraph
                block["runs"] = self.runs(block["runs"])                     # its marks read
            if block["kind"] == "heading":                                   # a place a link may lead to
                block["anchor"] = anchor_of("".join(run["text"] for run in block["runs"]), self.anchors)
            if "table" in block:                                             # its cells
                table = block["table"]                                       # its head, its rows
                table["head"] = [self.runs(cell) for cell in table["head"]]  # each on its own
                table["rows"] = [[self.runs(cell) for cell in row] for row in table["rows"]]
            for item in block.get("items", ()):                              # a list's
                self.read(item["blocks"])                                    # each item's own blocks
            self.read(block.get("blocks", []))                               # a quote's

    def runs(self, words: list[Run]) -> list[Run]:
        """One text's runs; past the bound of the file, as written."""
        if self.left <= 0 or not words[0]["text"]:                           # enough of them, or no words
            return words                                                     # one plain run
        made = runs_of(words[0]["text"], self.folder, self.labels, self.picture)  # its marks
        self.left -= len(made)                                               # what it cost
        return made                                                          # what is drawn

    def picture(self) -> bool:
        """One picture more: whether it is drawn."""
        self.pictures -= 1                                                   # it counts
        return self.pictures >= 0                                            # within the bound
