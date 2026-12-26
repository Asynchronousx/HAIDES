"""An HTML file as a page without its programs, written anew from its own words. Pure.

The page draws the answer in a frame where nothing runs, nothing is sent and nothing loads (`js/view_webpage`). What is
written here is the other half, for what such a frame does not stop: a link that is followed, a name that a browser looks
up before anything is pressed (`<link rel=preconnect>`, the address of a link). So the file is read by the library's
parser and written again: every `<` in its text escaped, only elements that began as one, without those of `_DROPPED`,
and without the attributes that run, send or lead outside. What the parser and a browser would read differently cannot
come through, since nothing is copied as it stands but the words of a style sheet, whose addresses the frame refuses.

A picture that lies in the checkout keeps its place: its path stands between the pieces, and the page asks for it as it
does for a Markdown file's.
"""
from __future__ import annotations

import posixpath                                                             # the file's folder
import re                                                                    # what a name may be
from html import escape                                                      # a text as text
from html.parser import HTMLParser                                           # the library's reader

from ade.model.markdown.shapes import PICTURES_MOST                          # drawn from one file
from ade.model.markdown.targets import path_to                               # where a picture may lie
from ade.model.views.shape import Made, Source                               # what is given and made

_DROPPED = frozenset({"script", "link", "meta", "base", "iframe", "frame", "frameset", "object", "embed", "applet",
                      "portal", "fencedframe", "audio", "video", "source", "track", "plaintext", "xmp", "noembed",
                      "noframes", "noscript", "template"})                   # the tag goes, the words in it stay
_SILENT = frozenset({"script", "iframe", "object", "applet", "noframes", "noembed", "template"})  # and here they go too
_VOID = frozenset({"area", "br", "col", "hr", "img", "input", "wbr"})        # no end of their own
_NAME = re.compile(r"[a-z][a-z0-9:_.-]*")                                    # an element's or an attribute's
_LEADS = frozenset({"href", "xlink:href", "src", "srcset", "action", "formaction", "ping", "background", "poster",
                    "data", "manifest", "cite", "longdesc", "lowsrc", "dynsrc", "usemap", "codebase", "archive",
                    "classid", "profile", "srcdoc", "target", "http-equiv", "autofocus", "nonce", "is"})  # not copied
_INLINE = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]+")  # a picture that stands in the file
_MARKS = re.compile(r"<!--|-->")                                             # round a sheet, from another century


class _Writer(HTMLParser):
    """Writes the file again, piece by piece: text, and between two texts the path of a picture."""

    def __init__(self, folder: str):
        """Nothing written yet."""
        super().__init__(convert_charrefs=True)                              # `&lt;` is a `<`, escaped again below
        self.folder, self.pictures = folder, PICTURES_MOST                   # where a picture starts; how many more
        self.pieces: "list[list[str]]" = []                                  # `[kind, text]`: `html` or `picture`
        self.words: "list[str]" = []                                         # the text since the last of them
        self.silent, self.style = [], False                                  # what is being left out; inside a sheet

    def put(self, text: str) -> None:
        """Add `text` to the page."""
        self.words.append(text)                                              # joined once: a file may be only `<`

    def cut(self) -> None:
        """The text so far is a piece."""
        self.pieces.append(["html", "".join(self.words)])                    # whole
        self.words = []                                                      # what follows is another one

    def handle_starttag(self, tag: str, attrs: "list[tuple[str, str | None]]") -> None:
        """An element begins: written with what may stay of it."""
        if tag in _SILENT:                                                   # it and what it holds
            self.silent.append(tag)                                          # until its end
        if self.silent or tag in _DROPPED or not _NAME.fullmatch(tag):       # not in the page
            return                                                           # its words may be
        self.put(f"<{tag}")                                                  # begun here, by us
        for name, value in dict(attrs).items():                              # each once
            if name == "src" and tag == "img":                               # a picture
                self.picture(value or "")                                    # of the file or its folder
            elif name in ("href", "xlink:href") and (value or "").strip().startswith("#"):  # a place in the page
                self.put(f' {name}="{escape(value.strip())}"')               # followed in the frame
            elif name == "href" and value:                                   # it leads elsewhere
                self.put(f' title="{escape(value)}"')                        # said when pointed at, never followed
            elif name not in _LEADS and not name.startswith("on") and _NAME.fullmatch(name):  # what only shows
                self.put(f' {name}="{escape(value or "")}"')                 # its words escaped
        self.put(">")                                                        # closed
        self.style = tag == "style"                                          # what follows is a sheet

    def picture(self, src: str) -> None:
        """The `src` of a picture: the bytes that stand in the file, or the path of one in the checkout; else none."""
        path = None if ":" in src or src.startswith("//") else path_to(src, self.folder)  # an address is never asked for
        if _INLINE.fullmatch(src.strip()):                                   # in the file itself
            self.put(f' src="{src.strip()}"')                                # no quote can stand in it
        elif path and self.pictures > 0:                                     # in the folder
            self.pictures -= 1                                               # one more
            self.put(' src="')                                               # its bytes come between these two
            self.cut()                                                       # what stands before it
            self.pieces.append(["picture", path])                            # filled by the page
            self.put('"')                                                    # what stands after it

    def handle_endtag(self, tag: str) -> None:
        """An element ends."""
        if self.silent:                                                      # inside what is left out
            if tag == self.silent[-1]:                                       # its own end
                self.silent.pop()                                            # the page goes on
        elif tag not in _DROPPED and tag not in _VOID and _NAME.fullmatch(tag):  # one that was begun, or a stray end
            self.put(f"</{tag}>")                                            # which a browser passes over
        self.style = False                                                   # a sheet holds no element

    def handle_data(self, data: str) -> None:
        """Words: escaped; a style sheet's as they are, unless they could end it."""
        if self.silent:                                                      # left out
            return                                                           # nothing
        self.put(_MARKS.sub("", data).replace("<", "\\3c ") if self.style else escape(data, quote=False))  # `<`: no end


def make(source: Source) -> Made:
    """`data`: `pieces`, `[kind, text]` each, that make the page when put together: `html` as it is, `picture` a path in
    the checkout in whose place its bytes go. Comments, the document's type and what `_DROPPED` names are left out."""
    writer = _Writer(posixpath.dirname(source.path))                         # its pictures are read from its folder
    writer.feed(source.text)                                                 # any text is a page
    writer.close()                                                           # what was still waiting
    writer.cut()                                                             # and the last text
    return Made(data={"pieces": writer.pieces})                              # with no program in it
