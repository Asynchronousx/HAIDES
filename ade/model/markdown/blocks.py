"""The lines of a Markdown file as blocks: a list of lines in, blocks out, their words one plain run each, read later
(`document`) once every reference of the file is known. Pure.

A quote or a list item is its lines with the mark taken off, read again by the same rules, `DEPTH_MOST` deep at most;
what stands deeper is shown as written. Every line is read a bounded number of times. A line no rule knows is a
paragraph's; HTML is never read, only shown.
"""
from __future__ import annotations

import re                                                                    # a code block's end
from dataclasses import dataclass, field                                     # what a parse carries

from ade.model.markdown import tables                                        # a table's lines
from ade.model.markdown.inline import freed, label_of                        # a reference's address, its label
from ade.model.markdown.lines import (COMMENT, FENCE, ITEM, LABEL, QUOTE, TASK, UNDERLINE, VERBATIM, Tail,  # one line
                                      heading_of, indent, interrupts, is_markup, is_rule, outdented, words_of)
from ade.model.markdown.shapes import DEPTH_MOST, PIECES_MOST, Block, Item, plain  # what is made; the bounds
from ade.model.markdown.targets import name_of                               # a language as a file name


@dataclass
class Notes:
    """What a parse carries through the whole file: the pieces left (`left`), whether some were left out, the
    references found (label → address, title)."""
    left: int = PIECES_MOST
    cut: bool = False
    labels: dict[str, tuple[str, str]] = field(default_factory=dict)

    def take(self, pieces: int = 1) -> bool:
        """So many pieces more; False once the bound is met, which is remembered."""
        self.left -= pieces                                                  # they count even when they are left out
        self.cut = self.cut or self.left < 0                                 # the page says so
        return self.left >= 0                                                # they may be made


class Reader:
    """Reads one list of lines, a file's or a container's, into blocks."""

    def __init__(self, lines: list[str], notes: Notes, depth: int = 0, first: int = 0):
        """Nothing read yet; `depth` counts the quotes and lists around these lines, `first` is the file's number of the
        first one (0: they are a container's), `apart` becomes true when a blank line stands between two blocks."""
        self.lines, self.notes, self.depth, self.first = lines, notes, depth, first  # what is read, and where it stands
        self.at, self.apart = 0, False                                       # from the first line

    def read(self) -> list[Block]:
        """Every block, in order, up to the bound."""
        out, blank = [], False                                               # the blocks; a blank line just before
        while self.at < len(self.lines):                                     # something is left
            if not self.lines[self.at].strip():                              # a blank line
                blank = bool(out)                                            # separates, no more
                self.at += 1                                                 # the next one
                continue
            if not self.notes.take():                                        # the bound of the file
                break                                                        # the page says that more was there
            self.apart, blank = self.apart or blank, False                   # for a list's look
            line = {"line": self.first + self.at} if self.first else {}      # before it is read
            out.append(Block(**self.block(), **line))                        # one more
        return out                                                           # in order

    def block(self) -> Block:
        """The block that starts at this line: the first rule that knows it, else a paragraph."""
        for rule in (self.fence, self.heading, self.rule, self.quote, self.items, self.markup, self.references,
                     self.table, self.indented):                             # in this order
            if (made := rule()) is not None:                                 # it knows the line
                return made                                                  # and has read past it
        return self.paragraph()                                              # knows every line

    def line(self, at: int) -> str:
        """The line at `at`, "" past the end."""
        return self.lines[at] if at < len(self.lines) else ""                # as a blank one

    def heading(self) -> Block | None:
        """`# words`."""
        found = heading_of(self.lines[self.at])                              # its level, its words
        if not found:                                                        # none
            return None                                                      # another rule's
        self.at += 1                                                         # one line
        return Block(kind="heading", level=found[0], runs=[plain(found[1])])  # read for marks later

    def rule(self) -> Block | None:
        """`---`."""
        if not is_rule(self.lines[self.at]):                                 # `--`
            return None                                                      # another rule's
        self.at += 1                                                         # one line
        return Block(kind="rule")                                            # a line across

    def fence(self) -> Block | None:
        """Code between two fences, as written; without an end it goes to the container's."""
        line = self.lines[self.at]                                           # its mark, its language
        found = FENCE.match(line)                                            # three or more of one sign
        if not found:                                                        # no fence
            return None                                                      # another rule's
        end = re.compile(r" {0,3}%s{%d,}[ \t]*+$" % (re.escape(found[1][0]), len(found[1])))  # as many, or more
        first = self.at + 1                                                  # its first line of code
        last = next((n for n in range(first, len(self.lines)) if end.match(self.lines[n])), len(self.lines))  # its end
        self.at = min(last + 1, len(self.lines))                             # after it
        code = [outdented(text, min(indent(line), indent(text))) for text in self.lines[first:last]]  # as far in as it
        return Block(kind="code", text="\n".join(code), name=name_of(line[found.end():]))  # coloured by its language

    def indented(self) -> Block | None:
        """Four columns of space: code, blank lines inside it kept."""
        if indent(self.lines[self.at]) < 4:                                  # a paragraph's
            return None                                                      # another rule's
        first, last = self.at, self.at                                       # its lines so far
        while self.at < len(self.lines) and (not self.lines[self.at].strip() or indent(self.lines[self.at]) >= 4):
            last = self.at if self.lines[self.at].strip() else last          # a blank one counts once another follows
            self.at += 1                                                     # the next one
        self.at = last + 1                                                   # after its last line
        return Block(kind="code", text="\n".join(outdented(text, 4) for text in self.lines[first:self.at]), name="code")

    def markup(self) -> Block | None:
        """HTML, as written and never read: a comment to its end, a script or a style to its own, any other tag to a
        blank line."""
        line, first = self.lines[self.at], self.at                           # where it starts
        verbatim = VERBATIM.match(line)                                      # one with an end tag
        if COMMENT.match(line):                                              # `<!-- … -->`
            ends = lambda text: "-->" in text                                # wherever it stands
        elif verbatim:                                                       # `<script>…</script>`
            ends = lambda text: f"</{verbatim[1].lower()}" in text.lower()   # its own
        elif is_markup(line):                                                # `<div>`, `<!DOCTYPE …>`
            ends = lambda text: not text.strip()                             # a blank line
        else:                                                                # `<https://…>`, `<3`, `<kbd>Esc</kbd> closes`
            return None                                                      # another rule's
        last = next((n for n in range(first, len(self.lines)) if ends(self.lines[n])), len(self.lines))  # or the end
        self.at = min(last + 1, len(self.lines))                             # after it
        return Block(kind="raw", text="\n".join(self.lines[first:self.at]).rstrip())  # nothing hidden

    def references(self) -> Block | None:
        """`[label]: address "title"` lines: kept for the links that name them, and shown as written."""
        first = self.at                                                      # where they start
        while found := LABEL.match(self.line(self.at)):                      # one after another
            raw = found[2] if found[2] is not None else found[3]             # `<with spaces>`, or plain
            title = next((t for t in found.groups()[3:] if t), "")           # in any of its three quotes
            self.notes.labels.setdefault(label_of(found[1]), (freed(raw), freed(title)))  # the first one counts
            self.at += 1                                                     # the next line
        if self.at == first:                                                 # none
            return None                                                      # another rule's
        return Block(kind="raw", text="\n".join(self.lines[first:self.at]))  # nothing hidden

    def table(self) -> Block | None:
        """A head, a rule of dashes under it, rows down to a blank line or another block, within the bound."""
        first = self.at                                                      # its head
        if indent(self.lines[first]) >= 4 or not tables.starts(self.lines[first], self.line(first + 1)):  # none
            return None                                                      # another rule's
        columns = tables.width(self.lines[first])                            # what each row costs
        fits = self.notes.take(columns)                                      # the head's cells
        self.at += 2                                                         # its rows
        while fits and self.line(self.at).strip() and not interrupts(self.lines[self.at], ""):  # one a line
            if not self.notes.take(columns):                                 # the bound of the file
                break                                                        # this row and what follows are left out
            self.at += 1                                                     # the next one
        return Block(kind="table", table=tables.read(self.lines[first:self.at]))  # its cells read later

    def paragraph(self) -> Block:
        """Lines of text up to a blank one or another block; one of `===` or `---` under them makes them a heading."""
        words = [self.lines[self.at].lstrip(" \t")]                          # its first line
        self.at += 1                                                         # the next one
        while self.line(self.at).strip():                                    # up to a blank line
            line = self.lines[self.at]                                       # what follows
            under = UNDERLINE.match(line)                                    # a heading's
            if under:                                                        # before a rule, a list
                self.at += 1                                                 # it is the paragraph's
                level = 1 if under[1][0] == "=" else 2                       # by its sign
                return Block(kind="heading", level=level, runs=[plain("\n".join(words).rstrip())])
            if interrupts(line, self.line(self.at + 1)):                     # another block starts
                break                                                        # not one of these
            words.append(line.lstrip(" \t"))                                 # one more line of the same
            self.at += 1                                                     # the next one
        return Block(kind="text", runs=[plain("\n".join(words).rstrip())])   # read for marks later

    def quote(self) -> Block | None:
        """Lines that start with `>`, and those that go on with their last paragraph without it."""
        if not QUOTE.match(self.lines[self.at]):                             # none
            return None                                                      # another rule's
        inside, tail = [], Tail()                                            # its lines, the mark taken off
        while self.line(self.at).strip():                                    # a blank line ends it
            line = self.lines[self.at]                                       # one of them, perhaps
            mark = QUOTE.match(line)                                         # `>`
            if not mark and not tail.goes_on(line, self.line(self.at + 1)):  # another block
                break                                                        # not the quote's
            inside.append(line[mark.end():] if mark else words_of(line))     # what it says
            tail.add(inside[-1])                                             # for the next line
            self.at += 1                                                     # which comes now
        return Block(kind="quote", blocks=self.inner(inside)[0])             # read again

    def items(self) -> Block | None:
        """Items with one kind of mark, one after another; a blank line inside the list makes it `loose`."""
        found = ITEM.match(self.lines[self.at])                              # the first one's mark
        if not found:                                                        # no list
            return None                                                      # another rule's
        sign, number, made, loose = found[2][-1], found[2][:-1], [], False   # `-`, `*`, `+`, `.` or `)`; its number
        while found and (not made or self.notes.take()):                     # up to the bound (the first is the list's)
            item, apart = self.item(found)                                   # this one's lines, read
            made.append(item)                                                # in order
            after = self.at                                                  # where its lines end
            while self.at < len(self.lines) and not self.lines[self.at].strip():  # blank lines
                self.at += 1                                                 # inside the list, perhaps
            found = ITEM.match(self.line(self.at))                           # another item, or not
            if not found or found[2][-1] != sign or is_rule(self.lines[self.at]):  # the list ends
                found, self.at = None, after                                 # what follows is the caller's
            loose = loose or apart or self.at > after                        # a blank line between two
        return Block(kind="list", first=int(number) if number else None, loose=loose, items=made)

    def item(self, found: re.Match) -> tuple[Item, bool]:
        """One item from its mark: the lines that stand under its words, or go on with them; and whether a blank line
        stands between two of its blocks."""
        mark, words = found.end(2), self.lines[self.at][found.end():]        # the column after the mark; its words
        space = len((" " * mark + found[3]).expandtabs(4)) - mark            # the columns between the two
        deep = mark + (space if words and space <= 4 else 1)                 # where its words stand; code keeps the rest
        task = TASK.match(words)                                             # `[x] `
        first = words[task.end():] if task else " " * (space - 1 if space > 4 and words else 0) + words  # without it
        inside, tail = [first], Tail()                                       # its lines, the mark taken off
        tail.add(first)                                                      # for the next line
        self.at += 1                                                         # which comes now
        while self.at < len(self.lines):                                     # something is left
            line = self.lines[self.at]                                       # one of its lines, perhaps
            if not line.strip():                                             # blank: its own when more of it follows
                after = next((n for n in range(self.at, len(self.lines)) if self.lines[n].strip()), len(self.lines))
                if indent(self.line(after)) < deep or inside == [""]:        # nothing more under its words, or no words
                    break                                                    # the list's, or the end
                inside += [""] * (after - self.at)                           # kept
                self.at, line = after, self.lines[after]                     # the line that follows
                tail.add("")                                                 # no paragraph is open any more
            if indent(line) < deep and not tail.goes_on(line, self.line(self.at + 1)):  # another block
                break                                                        # not the item's
            inside.append(outdented(line, deep) if indent(line) >= deep else words_of(line))  # what it says
            tail.add(inside[-1])                                             # for the next line
            self.at += 1                                                     # which comes now
        blocks, apart = self.inner(inside)                                   # read again
        return Item(done=task[1] != " " if task else None, blocks=blocks), apart

    def inner(self, lines: list[str]) -> tuple[list[Block], bool]:
        """What stands inside a container, read by the same rules, and whether its blocks stand apart; too deep, as
        written."""
        if self.depth + 1 >= DEPTH_MOST:                                     # nobody nests so deep
            return [Block(kind="raw", text="\n".join(lines))], False         # nothing hidden
        reader = Reader(lines, self.notes, self.depth + 1)                   # one level down
        return reader.read(), reader.apart                                   # its blocks, its look
