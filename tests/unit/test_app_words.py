"""How the app's own sentences are written, read from the strings of the backend and of the page: a key stands with its
word, a full stop ends a sentence, the raised dot parts short facts, a person «signs in», a CLI has its maker's name.
"""
import re                                                                    # the forms that are wrong
from pathlib import Path                                                     # the tree

import pytest                                                                # one case for each form

from tests.guard.jswalk import js_files                                      # the page's strings
from tests.guard.pywalk import py_files                                      # the backend's

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
WRONG = {                                                                    # what is wrong → how it reads
    "a key without its word: «esc cancel»": re.compile(r"[·•] esc$"),
    "a full stop and a dot: one of them": re.compile(r"[.!?…] · "),
    "a bullet: a space, or « · » between facts": re.compile("•"),
    "«sign in», never «log in»": re.compile(r"\blog(?:ged)? (?:in|out)\b", re.IGNORECASE),
    "a CLI by its own name, with its capitals": re.compile(r"\bclaude code\b")}
SMALL = re.compile(r"\b(?:name|label)\.toLowerCase\(\)")                     # a name written small on its way out
SEARCHES = {"ade/web/js/diff.js"}                                            # its `name` is a sentence, not a CLI


def odd(text: str) -> "list[str]":
    """What is wrong with one string."""
    return [why for why, form in WRONG.items() if form.search(text)]         # by name


def strings() -> "list[tuple[str, int, str]]":
    """Every string of the app outside comments: (file, line, text)."""
    page = [(one.rel, line, text) for one in js_files(REPO) for kind, text, line in one.leaves()
            if kind in ("string_fragment", "template_chars")]                # a template's parts one by one
    return page + [(one.rel, line, text) for one in py_files(REPO, "ade") for text, line in one.strings()]


@pytest.mark.parametrize("text", ["again to hide · esc", "It has the control again. · click to put it away", "n • open",
                                  "Claude Code is not logged in", "Log in with another account", "claude code · work"])
def test_each_wrong_form_is_seen(text):
    # Catches: a form of the list that finds nothing any more.
    assert odd(text), text


def test_the_apps_sentences_are_written_one_way():
    # Catches: `· esc` at an end, a dot after a full stop, a bullet, «log in», a CLI in small
    # letters.
    said = strings()                                                         # every string
    assert len(said) > 3000 and any("quick commands" in text for _rel, _line, text in said)  # both halves were read
    found = [f"{rel}:{line}: {text!r}: {why}" for rel, line, text in said for why in odd(text)]  # each breach
    assert found == [], found


def test_no_name_is_written_small():
    # Catches: a CLI's name taken through `toLowerCase` on its way to the page.
    found = [f"{one.rel}:{n}" for one in js_files(REPO) if one.rel not in SEARCHES
             for n, line in enumerate(one.source.decode("utf-8").splitlines(), 1) if SMALL.search(line)]
    assert found == []
