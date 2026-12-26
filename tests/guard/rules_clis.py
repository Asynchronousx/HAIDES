"""The rule on the coding CLIs that a file describes: their names stand in `ade/clis/` and nowhere in the code, so that
one more CLI is one more file and never one more branch. Claude Code has modules of its own and no such file."""
import re                                                                    # a whole word
import tomllib                                                               # the described CLIs' names
from pathlib import Path                                                     # the root

from tests.guard.jswalk import js_files                                      # the page's walker
from tests.guard.pywalk import py_files                                      # the code's

FOLDER = "ade/clis"                                                          # the files that come with the app
KEYS = ("name", "label", "program")                                          # what each is called


def cli_names(root: Path) -> "list[str]":
    """A text of the app or of the page that holds the name of a described CLI, as a word of its own in any case;
    docstrings and comments may name them."""
    files = [tomllib.loads(path.read_text(encoding="utf-8")) for path in sorted((root / FOLDER).glob("*.toml"))]
    names = sorted({str(one[key]).lower() for one in files for key in KEYS if key in one})  # each once
    if not names:                                                            # none is described
        return []                                                            # nothing to look for
    word = re.compile(rf"(?<![A-Za-z0-9])(?:{'|'.join(map(re.escape, names))})(?![A-Za-z0-9])", re.IGNORECASE)
    texts = [(f.rel, text, line) for f in py_files(root, "ade") for text, line in f.strings()]  # the code's texts
    texts += [(f.rel, text, line) for f in js_files(root)                    # and the page's
              for kind, text, line in f.leaves() if kind == "string_fragment"]
    return [f"{rel}:{line}: {text!r} names a CLI that {FOLDER}/ describes: read it from there"
            for rel, text, line in texts if word.search(text)]
