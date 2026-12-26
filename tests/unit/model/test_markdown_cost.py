"""What one megabyte written against the parser costs it: each text repeats a sign that a careless rule would read again
from every place it stands, the square of its length. The parse runs in a worker thread, but it holds the interpreter's
lock most of the time. Marked `timing`, out of the fast suite:

    .venv/bin/python -m pytest -q -m timing tests/unit/model/test_markdown_cost.py -s

The slowest took 1.6 s on the machine it was written on; a rule that costs the square takes minutes.
"""
import json                                                                  # the size of what the page is given
import time                                                                  # the measure

import pytest                                                                # one case a text; the marker

from ade.model.markdown import parse                                         # under measure

SIZE, MOST_S, MOST_BYTES = 1_000_000, 10.0, 8_000_000                        # a file as long as is read; what it may cost


def paragraphs(sign: str) -> str:
    """The sign over and over, in paragraphs as long as is still read for marks."""
    one = (sign * (19_990 // len(sign) + 1))[:19_990]                        # right under the bound of one text
    return "\n\n".join([one] * (SIZE // 19_992))                             # fifty of them


TEXTS = {
    "emphasis": paragraphs("_a"), "emphasis in emphasis": paragraphs("**a_b*c__"), "brackets": paragraphs("[]"),
    "emphasis never opened": "\n\n".join(["*a " * 3_000 + "b_ " * 3_000] * 50),
    "links never closed": paragraphs("[a]("), "spaces in a link": paragraphs("[a](" + " " * 500),
    "titles never closed": paragraphs('[a](b "'), "fences in a line": paragraphs("`a``b"), "backslashes": paragraphs("\\"),
    "tags never closed": paragraphs("<a "), "addresses": paragraphs("http://a" + ")" * 3_000),
    "one line": "a" * SIZE, "spaces": "# " + " " * SIZE + "x", "a rule that is none": "- " * (SIZE // 2) + "x",
    "quotes": ">" * SIZE, "a quote that goes on": ">a\n" + "b\n" * (SIZE // 2), "blank lines": "- a\n" + "\n" * SIZE + "b",
    "deep lists": "\n".join("  " * (i % 60) + "- a" for i in range(SIZE // 60)), "a table": "a|b\n" * (SIZE // 4),
    "fences": "```\n" * (SIZE // 4), "comments": "<!-- a\n" * (SIZE // 7), "references": "[a]: b\n" * (SIZE // 7),
}


@pytest.mark.timing
@pytest.mark.parametrize("name", TEXTS)
def test_a_megabyte_written_against_the_parser(name):
    """Would catch: a rule that looks again for an end it did not find, a pattern that tries every way to split a run."""
    start = time.perf_counter()                                              # one parse
    document = parse(TEXTS[name], "docs/page.md")                            # to its end
    took, size = time.perf_counter() - start, len(json.dumps(document))      # its time, its answer
    print(f"{took:6.2f} s  {size / 1e6:5.2f} MB  {name}")                    # for the record
    assert took < MOST_S and size < MOST_BYTES                               # far from a square's
