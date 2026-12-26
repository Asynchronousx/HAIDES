"""A file's kind for its icon, by its name alone. Pure.

One rule for both pages: the Files tree's nodes and the Diff tab's files carry the kind, and each page draws the one
glyph its kind takes, in the palette's role for that kind (diff.css: code blue, data yellow, image purple, table
green, pdf red, text and other in the text colour, archive and binary dim), deciding nothing. Nine kinds, read from the
base name (a path's last part), the first that matches, case ignored: code, text, pdf, image, table, data, archive,
binary, else other. One kind, one glyph: the page never chooses between two. Which files the file pane can also show
formatted is apart from these kinds: `model.file_views`.
"""
from __future__ import annotations

import re                                                                    # the names

CODE, TEXT, PDF, IMAGE, DATA = "code", "text", "pdf", "image", "data"         # the kinds, by name
TABLE, ARCHIVE, BINARY, OTHER = "table", "archive", "binary", "other"        # (cont.)
_RULES = (                                                                   # kind, the base names that take it
    (CODE, re.compile(r"\.(py|pyi|js|mjs|cjs|ts|tsx|jsx|java|kt|cs|go|rs|rb|php|c|h|cc|cpp|hpp|swift|sh|bash|zsh|fish"
                      r"|sql|css|scss|html|vue|svelte|lua|zig)$|^(Makefile|Dockerfile|Justfile)$", re.IGNORECASE)),
    (TEXT, re.compile(r"\.(md|markdown|mdx|rst|txt|text|adoc|org|log)$|^(LICENSE|COPYING|README|CHANGELOG|NOTICE"
                      r"|AUTHORS)$", re.IGNORECASE)),                        # prose, and the files named as prose
    (PDF, re.compile(r"\.pdf$", re.IGNORECASE)),                             # a document laid out
    (IMAGE, re.compile(r"\.(png|jpe?g|gif|webp|svg|ico|bmp|avif|tiff?)$", re.IGNORECASE)),  # a picture
    (TABLE, re.compile(r"\.(csv|tsv)$", re.IGNORECASE)),                     # rows and columns
    (DATA, re.compile(r"\.(json|jsonl|ya?ml|toml|xml|ini|cfg|conf|env|lock|properties)$"
                      r"|^\.(gitignore|editorconfig|gitattributes)$", re.IGNORECASE)),  # settings and records
    (ARCHIVE, re.compile(r"\.(zip|tar|gz|tgz|bz2|xz|zst|7z|rar|whl|jar|deb|rpm|appimage)$", re.IGNORECASE)),  # packed
    (BINARY, re.compile(r"\.(so|dll|dylib|exe|bin|o|a|wasm|pyc)$", re.IGNORECASE)),  # machine code
)


def file_kind(name: str) -> str:
    """The kind of the file named `name` (a bare name or a path: only its last part is read): `CODE`, `TEXT`, `PDF`,
    `IMAGE`, `TABLE`, `DATA`, `ARCHIVE`, `BINARY` or `OTHER`."""
    base = name.rstrip("/").rsplit("/", 1)[-1]                               # the last part
    for kind, names in _RULES:                                               # in order: the first match
        if names.search(base):                                               # this kind's names
            return kind                                                      # its glyph on the page
    return OTHER                                                             # anything else: a plain file
