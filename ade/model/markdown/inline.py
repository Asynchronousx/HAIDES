"""The text inside a block, read for code spans, links, pictures, emphasis and line breaks: a text in, runs out. Pure.

CommonMark's own way, for the marks these files use: one pass finds the marks and the brackets (`_Reader`), a stack
pairs the brackets as they close, `emphasis.pair` pairs the stars and underlines, and a last sweep gives each stretch of
text its looks (`_runs`). Each step reads a character a bounded number of times, whatever the text holds: the patterns
never step back over what they took (`*+`, `++`). What does not pair, a link that may not be followed, a tag and
anything else stays as it is written.
"""
from __future__ import annotations

import html                                                                  # a character by its name
import re                                                                    # the marks
import string                                                                # the characters a backslash frees
from bisect import bisect_right                                              # the next run of backticks of one length
from collections.abc import Callable                                         # what counts the pictures

from ade.model.markdown.emphasis import Node, flanks, pair                   # the stretches; the stars paired
from ade.model.markdown.shapes import CODE, FILE, HEADING, INLINE_MOST, WEB, Link, Run, plain  # a run; the bound
from ade.model.markdown.targets import link_to                               # where a link may lead

_MARK = re.compile(r"\\|`+|\*+|_+|~~+|!\[|\[|\]|<|&|\n|https?://", re.IGNORECASE)  # where the plain text stops
_ANGLED = re.compile(r"<(https?://[^\s<>]++)>", re.IGNORECASE)               # `<https://…>`
_BREAK = re.compile(r"<br ?/?>", re.IGNORECASE)                              # the one tag that is read: a line's end
_TAG = re.compile(r"</?[a-z][a-z0-9-]*+(?:\s[^<>]*+)?/?>|<!--[^<>]*+>", re.IGNORECASE)  # any other: as written, whole
_ENTITY = re.compile(r"&(?:#[0-9]{1,7}|#x[0-9a-f]{1,6}|[a-z][a-z0-9]{1,31});", re.IGNORECASE)  # `&lt;`, `&#169;`
_BARE = re.compile(r"https?://[^\s<>\"`|*\[\]]*[^\s<>\"`|*\[\]_~]", re.IGNORECASE)  # an address written plainly
_TARGET = re.compile(r"\(\s*+(?:<([^<>\n]*+)>|((?:[^\s()\\]|\\.|\((?:[^\s()\\]|\\.)*+\))*+))"  # `(address`, one pair of
                     r"(?:\s++(?:\"([^\"]*+)\"|'([^']*+)'|\(([^()]*+)\)))?+\s*+\)")  # brackets inside, then `"title")`
_LABEL_MOST = 200                                                            # characters of a reference's label
_LABEL = re.compile(r"\[([^\[\]]{0,%d})\]" % _LABEL_MOST)                   # `[label]` after `[words]`
_FREED = re.compile(r"\\([%s])|%s" % (re.escape(string.punctuation), _ENTITY.pattern), re.IGNORECASE)  # both, in one


def freed(text: str) -> str:
    """An address or a title as its author meant it: `\\*` is `*`, `&amp;` is `&`. Read before it is judged, so that no
    name hides a scheme."""
    return _FREED.sub(lambda found: found[1] or html.unescape(found[0]), text)  # each once, from the left


def label_of(text: str) -> str:
    """A reference's label as it is compared: case and spaces folded."""
    return " ".join(text.split()).casefold()                                 # `[Foo  Bar]` is `[foo bar]`


def runs_of(text: str, folder: str, labels: dict[str, tuple[str, str]], picture: Callable[[], bool]) -> list[Run]:
    """The runs of `text`, in a file of `folder`; `labels` holds the file's own references (label → address, title);
    `picture` says whether one more picture may be drawn, asked once for each. A text over `INLINE_MOST` characters is
    one plain run."""
    if len(text) > INLINE_MOST:                                              # no paragraph of a person's
        return [plain(text)]                                                 # as written
    reader = _Reader(text, folder, labels, picture)                          # one pass
    reader.read()                                                            # its marks, its brackets
    pair(reader.nodes, 0, len(reader.nodes))                                 # the stars left outside the brackets
    return _runs(reader.nodes)                                               # each stretch with its looks


def _runs(nodes: list[Node]) -> list[Run]:
    """The stretches in order, each with the looks open over it; neighbours of one look and one target are one run."""
    out: list[Run] = []                                                      # in order
    depth: dict[str, int] = {}                                               # look → how many times it is open
    for node in nodes:                                                       # each stretch
        for look in node.ends:                                               # looks that end before it
            depth[look] -= 1                                                 # one less
        if node.text:                                                        # something to draw
            look = "".join(k for k in sorted(depth) if depth[k]) + (CODE if node.code else "")  # the open ones
            last = out[-1] if out else None                                  # the run before
            if last and (last["look"], last["link"], last["picture"], node.picture) == (look, node.link, None, None):
                last["text"] += node.text                                    # the same look: one run
            else:                                                            # another one
                out.append(Run(text=node.text, look=look, link=node.link, picture=node.picture))
        for look in node.starts:                                             # looks that begin after it
            depth[look] = depth.get(look, 0) + 1                             # one more
    return out                                                               # what the page draws


class _Reader:
    """One pass over a text: `nodes` grows; `open` holds the brackets not closed yet, as (node, where its words start,
    whether it is a picture's)."""

    def __init__(self, text: str, folder: str, labels: dict[str, tuple[str, str]], picture: Callable[[], bool]):
        """Nothing read yet."""
        self.text, self.folder, self.labels, self.picture = text, folder, labels, picture  # what it reads, and from
        self.nodes: list[Node] = []                                          # the stretches so far
        self.open: list[tuple[int, int, bool]] = []                          # the brackets
        self.no_links_before = 0                                             # brackets under this one hold a link already
        self.ticks: dict[int, list[int]] = {}                                # length → where runs of backticks start
        for run in re.finditer(r"`+", text):                                 # all of them, once
            self.ticks.setdefault(len(run[0]), []).append(run.start())       # by their length

    def read(self) -> None:
        """The whole text: plain up to each mark, then what the mark is."""
        at = 0                                                               # read up to here
        while mark := _MARK.search(self.text, at):                           # the next mark
            self.plain(self.text[at:mark.start()])                           # what stands before it
            at = self.mark(mark)                                             # what it is; where the text goes on
        self.plain(self.text[at:])                                           # what is left

    def plain(self, text: str) -> None:
        """A stretch of plain text."""
        if text:                                                             # none between two marks
            self.nodes.append(Node(text))                                    # as written

    def mark(self, mark: re.Match) -> int:
        """One mark read; where the text goes on."""
        found, at = mark[0], mark.start()                                    # which one, where
        if found == "\\":                                                    # frees the next character
            return self.freed(at)                                            # or is a backslash
        if found[0] == "`":                                                  # code, or backticks
            return self.code(at, len(found))                                 # to the next run of the same length
        if found[0] in "*_~":                                                # emphasis, once paired
            can = flanks(self.text, at, mark.end())                          # open, close, both or neither
            self.nodes.append(Node(found, mark=found[0], size=len(found), **can))  # text until it is paired
            return mark.end()                                                # after it
        if found in ("[", "!["):                                             # a link's words, a picture's
            self.open.append((len(self.nodes), mark.end(), found == "!["))   # until its bracket
            self.nodes.append(Node(found))                                   # as written until then
            return mark.end()                                                # after it
        if found == "]":                                                     # closes one of them, or nothing
            return self.closed(at)                                           # after its address
        if found == "\n":                                                    # a line's end inside a paragraph
            return self.line_end(at)                                         # a space, or a break asked for
        return self.tagged(at) if found == "<" else self.other(mark)         # a tag; a character's name, an address

    def freed(self, at: int) -> int:
        """A backslash: the punctuation after it is itself; a line's end after it is a break."""
        after = self.text[at + 1:at + 2]                                     # what it frees
        if after == "\n" or (after and after in string.punctuation):         # one of those
            self.nodes.append(Node(after))                                   # itself, no mark
            return at + 2                                                    # after both
        self.nodes.append(Node("\\"))                                        # a backslash
        return at + 1                                                        # after it

    def code(self, at: int, length: int) -> int:
        """A code span up to the next run of as many backticks; without one, the backticks as written."""
        starts = self.ticks.get(length, [])                                  # the runs of this length
        next_ = bisect_right(starts, at)                                     # the first after this one
        if next_ == len(starts):                                             # never closed
            self.nodes.append(Node("`" * length))                            # as written
            return at + length                                               # after them
        inside = self.text[at + length:starts[next_]].replace("\n", " ")     # one line
        if inside.startswith(" ") and inside.endswith(" ") and inside.strip():  # `` ` `` needs its spaces
            inside = inside[1:-1]                                            # one on each side is not its text
        self.nodes.append(Node(inside, code=True))                           # nothing in it is a mark
        return starts[next_] + length                                        # after its end

    def line_end(self, at: int) -> int:
        """A line's end: a space, or a line of its own after two spaces."""
        last = self.nodes[-1] if self.nodes else Node("")                    # what stands before it
        broken = last.text.endswith("  ") and not last.code                  # asked for by the author
        if not last.code:                                                    # code keeps its own
            last.text = last.text.rstrip(" ")                                # never drawn before a break
        self.nodes.append(Node("\n" if broken else " "))                     # what is drawn
        return at + 1                                                        # the next line

    def tagged(self, at: int) -> int:
        """`<https://…>` is a link, `<br>` a line's end; any other tag stays as written, whole: no mark is read in it."""
        if _BREAK.match(self.text, at):                                      # common in tables
            self.nodes.append(Node("\n"))                                    # a line of its own
            return self.text.index(">", at) + 1                              # after it
        angled = _ANGLED.match(self.text, at)                                # an address between the two
        link = link_to(angled[1], "", self.folder) if angled else None       # one that may be followed
        if link:                                                             # its words are its address
            self.nodes.append(Node(angled[1], link=link))                    # without the two signs
            return angled.end()                                              # after it
        tag = angled or _TAG.match(self.text, at)                            # `<kbd>`, `<a href="…">`, `<!-- … -->`
        self.nodes.append(Node(tag[0] if tag else "<"))                      # as written; `<` alone is a character
        return tag.end() if tag else at + 1                                  # after it

    def other(self, mark: re.Match) -> int:
        """A character by its name (`&lt;`), or an address written plainly; else the mark as written."""
        at = mark.start()                                                    # where it stands
        entity, bare = _ENTITY.match(self.text, at), _BARE.match(self.text, at)  # each form, here
        char = html.unescape(entity[0]) if entity else ""                    # what the name means
        if char == "\u00a0" or (char and char != entity[0] and char.isprintable()):  # one that is seen
            self.nodes.append(Node(char))                                    # itself; a hidden one stays as written
            return entity.end()                                              # after it
        if not bare:                                                         # `&foo`, `https://` alone
            self.nodes.append(Node(mark[0]))                                 # as written
            return mark.end()                                                # after it
        link = link_to(bare[0], "", self.folder)                             # without the sentence's own end
        words = link["target"] if link else bare[0]                          # its words are its address
        self.nodes.append(Node(words, link=link))                            # or as written, whole
        return at + len(words)                                               # after it

    def closed(self, at: int) -> int:
        """A closing bracket: the link or the picture it ends, or a bracket. Its target stands after it, or in the
        file's references by its label; one that may not be followed leaves everything as written."""
        if not self.open:                                                    # closes nothing
            self.nodes.append(Node("]"))                                     # as written
            return at + 1                                                    # after it
        first, start, picture = self.open.pop()                              # the bracket it closes
        target, end = self.target(start, at) if picture or first >= self.no_links_before else (None, 0)
        if target is None:                                                   # no address: two brackets
            self.nodes.append(Node("]"))                                     # as written
            return at + 1                                                    # after it
        pair(self.nodes, first + 1, len(self.nodes))                         # its own stars, before the others
        made = self.drawn(target, first) if picture else self.linked(target, first)  # its run, or its words' target
        if not made:                                                         # not followed: its source, whole
            self.whole(first, Node(self.text[start - (2 if picture else 1):end]))  # from its bracket to its end
        return end                                                           # after its target

    def whole(self, first: int, node: Node) -> None:
        """`node` in the place of everything from the node `first` on."""
        self.nodes[first:] = [node]                                          # one stretch, no mark in it
        self.no_links_before = min(self.no_links_before, first)              # no link is left past it

    def target(self, start: int, at: int) -> tuple[tuple[str, str] | None, int]:
        """The address and the title after the bracket at `at` whose words begin at `start`, and where they end:
        `(address "title")`, `[label]`, `[]`, or the words themselves as a label. None when there is none."""
        if found := _TARGET.match(self.text, at + 1):                        # right after it
            raw = found[1] if found[1] is not None else found[2]             # `<with spaces>`, or plain
            title = next((t for t in found.groups()[2:] if t), "")           # in any of its three quotes
            return (freed(raw), freed(title)), found.end()                   # as the author meant it
        label = _LABEL.match(self.text, at + 1)                              # `[words][label]`
        words = self.text[start:at] if at - start <= _LABEL_MOST else ""     # no label is longer
        name = label_of((label[1] if label else "") or words)                # `[words][]` and `[words]` too
        if name in self.labels:                                              # written in this file
            return self.labels[name], label.end() if label else at + 1       # after what named it
        return None, 0                                                       # brackets, no more

    def linked(self, target: tuple[str, str], first: int) -> bool:
        """The words since the node `first` lead to `target`. False when it may not be followed, or has no words: a
        link nobody could see stays as written."""
        link = link_to(*target, self.folder)                                 # where it leads
        words = "".join(node.text for node in self.nodes[first + 1:])        # what would be pressed
        if link is None or not words.strip():                                # not one of the three ways; or invisible
            return False                                                     # its source stays
        self.nodes[first].text = ""                                          # the bracket is no text
        for node in self.nodes[first:]:                                      # every word of it, a picture's too
            node.link = link                                                 # the outer one wins
        self.no_links_before = len(self.nodes)                               # a link holds no other link
        return True                                                          # done

    def drawn(self, target: tuple[str, str], first: int) -> bool:
        """A picture instead of its words: a file of the checkout, drawn; past the bound, or for an address elsewhere,
        its words, which lead to it. Nothing is ever loaded from elsewhere. False when it may not be followed."""
        link = link_to(*target, self.folder)                                 # where the picture is
        if link is None or link["kind"] == HEADING:                          # `data:`, no picture's place
            return False                                                     # its source stays
        words = "".join(node.text for node in self.nodes[first + 1:]).strip()  # what stands for it
        words = words or link["target"].rstrip("/").rsplit("/", 1)[-1]       # a picture with no words: its name
        if link["kind"] == WEB:                                              # elsewhere
            link["hint"] = f"a picture elsewhere, not loaded: {link['hint']}"  # said before the press
        kept = link["target"] if link["kind"] == FILE and self.picture() else None  # within the bound
        self.whole(first, Node(words, link=link, picture=kept))              # one stretch
        return True                                                          # done
