"""What one line of a Markdown file is: the forms that start a block, and what a line keeps once its container's mark is
taken off. Pure; each test reads a line once, whatever it holds.
"""
from __future__ import annotations

import re                                                                    # the forms

from ade.model.markdown import tables                                        # a table's head over its rule
from ade.model.markdown.shapes import DEPTH_MOST                             # marks inside each other, at most

FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})")                         # a code block's first line, or its last
UNDERLINE = re.compile(r" {0,3}(=+|-+)[ \t]*$")                              # under a paragraph: a heading
QUOTE = re.compile(r" {0,3}>[ \t]?")                                         # taken off each line of a quote
ITEM = re.compile(r"( {0,3})([-+*]|\d{1,9}[.)])([ \t]+|$)")                  # a list's mark
TASK = re.compile(r"\[([ xX])\][ \t]+(?=\S)")                                # a task's box, after the mark
LABEL = re.compile(r" {0,3}\[(?!\^)([^\[\]]{1,200})\]:[ \t]*+(?:<([^<>]*+)>|(\S++))"  # `[label]: address "title"`, a
                   r"(?:[ \t]++(?:\"([^\"]*+)\"|'([^']*+)'|\(([^()]*+)\)))?+[ \t]*+$")  # footnote's `[^1]:` apart
COMMENT = re.compile(r" {0,3}<!--")                                          # HTML's comment: up to its own end
VERBATIM = re.compile(r" {0,3}<(script|style|pre|textarea)(?=[\s>]|$)", re.IGNORECASE)  # up to their own end tag
_HEADING = re.compile(r" {0,3}(#{1,6})(?=[ \t]|$)")                          # `#words` is a word
_LONE_TAG = re.compile(r" {0,3}</?[a-z][a-z0-9-]*+(?:\s[^<>]*+)?/?>[ \t]*+$", re.IGNORECASE)  # a tag alone on its line
_BLOCK_TAG = re.compile(r" {0,3}(?:<[!?]|</?(?:address|article|aside|blockquote|body|caption|center|col|colgroup|dd|"
                        r"details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|"
                        r"header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|"
                        r"search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul)(?=[\s/>]|$))", re.IGNORECASE)


def indent(line: str) -> int:
    """How many columns of space a line starts with, a tab going to the next fourth one."""
    lead = line[:len(line) - len(line.lstrip(" \t"))]                        # the space alone
    return len(lead.expandtabs(4)) if "\t" in lead else len(lead)            # in columns


def outdented(line: str, columns: int) -> str:
    """The line without its first `columns` columns of space, as many as it has."""
    if line[:columns] == " " * columns:                                      # spaces, as nearly always
        return line[columns:]                                                # the rest as written
    return " " * max(0, indent(line) - columns) + line.lstrip(" \t")         # the space that is left, in columns


def words_of(line: str) -> str:
    """A line that goes on with a container's paragraph without its mark, as it is kept: far enough in (four columns)
    that the next reading takes it for that paragraph's too, whatever it starts with."""
    return "    " + line.lstrip(" \t")                                       # a paragraph drops the space again


def is_rule(line: str) -> bool:
    """Three or more of one of `-`, `*`, `_`, spaces between them allowed: a line across."""
    if line.lstrip(" ")[:1] not in ("-", "*", "_"):                          # nearly always
        return False                                                         # words
    marks = "".join(line.split())                                            # without its spaces
    return len(marks) >= 3 and marks == marks[0] * len(marks) and indent(line) < 4  # one sign alone


def heading_of(line: str) -> tuple[int, str] | None:
    """The level and the words of `## words ##`, or None for any other line."""
    found = _HEADING.match(line)                                             # its marks
    if not found:                                                            # `#words`, seven marks
        return None                                                          # no heading
    words = line[found.end():].strip(" \t")                                  # after them
    bare = words.rstrip("#")                                                 # marks may close it too
    return len(found[1]), bare.rstrip(" \t") if not bare or bare[-1] in " \t" else words  # after a space only


def is_markup(line: str) -> bool:
    """HTML that stands as a block: a tag of a block, or any tag alone on its line."""
    return bool(_BLOCK_TAG.match(line) or _LONE_TAG.match(line))             # `<kbd>Esc</kbd> closes` is a paragraph


def interrupts(line: str, after: str) -> bool:
    """Whether `line` ends the paragraph above it: another block starts there. A numbered list does only from 1, a list
    only with words, as CommonMark has it (a year at a line's start is no list); `after` is the line under it."""
    if line.lstrip(" ")[:1].isalpha():                                       # words, as nearly always
        return tables.starts(line, after)                                    # a table's head, or no block
    if FENCE.match(line) or heading_of(line) or is_rule(line) or QUOTE.match(line):  # plainly another block
        return True                                                          # it starts here
    if COMMENT.match(line) or VERBATIM.match(line) or _BLOCK_TAG.match(line):  # HTML that stands apart
        return True                                                          # shown apart
    item = ITEM.match(line)                                                  # a list's mark
    if item and line[item.end():].strip() and item[2] in ("-", "+", "*", "1.", "1)"):  # with words after it
        return True                                                          # a list
    return tables.starts(line, after)                                        # `| a table's | head |`


class Tail:
    """Whether the lines a container has taken so far end inside a paragraph: then, and only then, a line without the
    container's mark goes on with it. Told of each line once, so a long container is read once."""

    def __init__(self):
        """No line yet."""
        self.open, self.fence = False, ""                                    # no paragraph; no code block

    def add(self, line: str) -> None:
        """One more line, its container's mark taken off."""
        for _ in range(DEPTH_MOST):                                          # the marks of what stands inside
            mark = None if is_rule(line) else QUOTE.match(line) or ITEM.match(line)  # a quote's, an item's
            if not mark:                                                     # none left
                break                                                        # its own words
            line = line[mark.end():]                                         # what stands after it
        fence = FENCE.match(line)                                            # code starts, or ends
        if self.fence:                                                       # inside code
            ends = fence and fence[1][0] == self.fence[0] and len(fence[1]) >= len(self.fence)  # as many, or more
            self.fence, self.open = "" if ends else self.fence, False        # never a paragraph
            return
        self.fence = fence[1] if fence else ""                               # code from here on
        words = bool(line.strip()) and not (fence or heading_of(line) or is_rule(line))  # a paragraph's, perhaps
        self.open = words and (self.open or indent(line) < 4)                # four columns of space: code, or its line

    def goes_on(self, line: str, after: str) -> bool:
        """Whether `line`, without the container's mark, is the next line of its last paragraph."""
        return self.open and not ITEM.match(line) and not interrupts(line, after)  # a list starts anywhere here
