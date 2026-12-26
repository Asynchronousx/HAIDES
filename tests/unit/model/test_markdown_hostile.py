"""`model/markdown` on a file written against its reader: where a link may lead, what a picture may be, a file that
nests, repeats or runs on without end. What is refused is seen as it was written; nothing is lost, nothing raises."""
import json                                                                  # the whole answer as text
import random                                                                # texts no person writes, the same each time
import re                                                                    # what the random texts leave out

import pytest                                                                # one case a target

from ade.model.markdown import parse, shapes                                 # under test; its bounds
from tests.unit.model.markdown_rig import drawn                              # the page as lines

REFUSED = ["javascript:alert(1)", "JaVaScRiPt:alert(1)", "&#106;avascript:alert(1)", "java%73cript:alert(1)", "vbscript:x",
           "data:text/html,<b>x</b>", "file:///etc/passwd", "mailto:a@b.example", "ade-page:x", "blob:x",  # another scheme
           "//evil.example/x", "\\\\\\\\evil\\\\x", "https://", "https:///x", "http:x",  # no host, or a borrowed one
           "../../etc/passwd", "/../etc/passwd", "%2e%2e/%2e%2e/etc/passwd", "a/../../../x", "..", ".",  # out of the checkout
           "docs/", "a%00b.md", "a%0ab.md", "a%E2%80%AEb.md", "a\u202eb.md", "#a%E2%80%8Bb",  # a folder; a hidden character
           "x" * (shapes.ADDRESS_MOST + 1)]                                  # no address of a person's


@pytest.mark.parametrize("target", REFUSED)
def test_a_link_that_may_not_be_followed_stays_as_written(target):
    """In a link, in a picture, through a reference. Would catch: a script's address, a file outside the checkout, an
    address that takes the page's own scheme, a name that hides what it is."""
    seen = target.replace("\\\\", "\\")                                      # a backslash frees the next one
    for text in (f"[a]({target})", f"![a]({target})"):                       # both forms
        blocks = parse(text, "docs/page.md")["blocks"]                       # one paragraph
        assert [(run["link"], run["picture"]) for run in blocks[0]["runs"]] == [(None, None)]  # nothing to press or load
        assert blocks[0]["runs"][0]["text"] in (text, text.replace(target, seen))  # and all of it to read
    blocks = parse(f"[a][x]\n\n[x]: {target}", "docs/page.md")["blocks"]     # its address elsewhere in the file
    assert all(run["link"] is None for block in blocks for run in block.get("runs", []))  # the same


@pytest.mark.parametrize("target, want", [
    ("https://example.com/a?b=c#d", "web https://example.com/a?b=c#d"),      # an address, whole
    ("HTTP://Example.com", "web HTTP://Example.com"),                        # as written
    ("style.md", "file docs/style.md"), ("./a/../style.md#top", "file docs/style.md"),  # from the file's folder
    ("../guide/pages.py?x", "file guide/pages.py"), ("/README.md", "file README.md"),  # and from the checkout's top
    ("a%20b.md", "file docs/a b.md"), ("<a b.md>", "file docs/a b.md"),      # a name with a space, both ways
    ("#Before-You-Start", "heading before-you-start"),                       # a place in the file
    ("a_(b).md", "file docs/a_(b).md"), (r"a\)b.md", "file docs/a)b.md"),    # brackets in a name
    ("https://example.com/?a=1&amp;b=2&copy=3", "web https://example.com/?a=1&b=2&copy=3"),  # `&` by its name, and as it is
])
def test_a_link_that_may_be_followed(target, want):
    """Would catch: a path read from the wrong folder, one with a space or a bracket refused."""
    assert drawn(f"[a]({target})") == [f"p {{a|{want}}}"]                    # one link


def test_what_a_link_says_before_the_press_is_where_it_leads():
    """Words that name another address, a title that does, a picture that would be loaded from elsewhere. Would catch: a
    hint made of the words, or of the title alone."""
    runs = parse('[https://good.example](https://evil.example/x "https://good.example") ![b](https://evil.example/b.png)',
                 "a.md")["blocks"][0]["runs"]                                # a link, a space, a picture
    assert runs[0]["link"] == {"kind": "web", "target": "https://evil.example/x",
                               "hint": "https://evil.example/x · https://good.example"}  # the address first
    assert runs[2]["picture"] is None and runs[2]["text"] == "b"             # not loaded: its words
    assert runs[2]["link"]["hint"] == "a picture elsewhere, not loaded: https://evil.example/b.png"


@pytest.mark.parametrize("text, want", [
    ("![a](../images/x.png)", "p {a|picture images/x.png}"),                 # inside the checkout
    ("![](images/x.png)", "p {x.png|picture docs/images/x.png}"),            # no words: its name
    ("![*a*](x.png)", "p {a|picture docs/x.png}"),                           # words with no looks
    ("[![a](x.png)](https://example.com)", "p {a|picture docs/x.png}"),      # a link around it (see the next line)
    ("[a [b](c.md) d](e.md)", "p [a {b|file docs/c.md} d](e.md)"),           # a link holds no link
    ("[](e.md) [ ](e.md)", "p [](e.md) [ ](e.md)"),                          # a link nobody could see
    ("![a [b](c.md)](data:x) [d](e.md)", "p ![a [b](c.md)](data:x) {d|file docs/e.md}"),  # a refused one, then a good one
    ("see https://example.com/a_b. (https://example.com/c)", "p see {https://example.com/a_b|web https://example.com/a_b}. "
     "({https://example.com/c|web https://example.com/c})"),                 # written plainly, without the sentence's end
    ("<https://example.com> <a@b.example>", "p {https://example.com|web https://example.com} <a@b.example>"),
    ("[a][b] [b][] [b] [c]\n\n[B]: style.md", "p {a|file docs/style.md} {b|file docs/style.md} {b|file docs/style.md} [c]"),
    ("[a]\n\n[a]: b.md\n[a]: c.md", "p {a|file docs/b.md}"),                 # named twice: the first
    ("a[^1]\n\n[^1]: note", "p a[^1]"),                                      # a footnote is no link
])
def test_pictures_and_the_other_forms_of_a_link(text, want):
    """Would catch: a picture of another folder, an address that takes the full stop, a reference lost."""
    assert drawn(text)[0] == want                                            # the first paragraph


def test_a_picture_inside_a_link_leads_where_the_link_does():
    """Would catch: a badge that opens its own file."""
    run = parse("[![a](x.png)](https://example.com)", "a.md")["blocks"][0]["runs"][0]  # a badge
    assert (run["picture"], run["link"]["target"]) == ("x.png", "https://example.com")  # its file, its link


def test_the_bounds_of_one_file():
    """Pieces, depth, pictures, runs, one text. Would catch: a file that holds the thread or fills the page; and a bound
    that hides without saying so."""
    half = shapes.PIECES_MOST // 2                                           # an item is one, its paragraph another
    exact, more = (parse("- a\n" * n, "a.md") for n in (half, half + 1))     # as many as a page draws; one more
    assert exact["cut"] is False and len(exact["blocks"][0]["items"]) == half  # whole
    assert more["cut"] is True and len(more["blocks"][0]["items"]) == half   # said
    rows = parse("|a|b|\n|-|-|\n" + "|1|2|\n" * shapes.PIECES_MOST, "a.md")  # a table's cells count
    assert rows["cut"] is True and len(rows["blocks"][0]["table"]["rows"]) == shapes.PIECES_MOST // 2 - 2
    deep = drawn(">" * 40 + " a")                                            # forty quotes
    assert [line.strip() for line in deep] == ["quote"] * shapes.DEPTH_MOST + ["raw", ">" * (40 - shapes.DEPTH_MOST) + " a"]
    pictures = parse("![a](b.png)\n\n" * (shapes.PICTURES_MOST + 2), "a.md")["blocks"]  # each asks for a file
    kept = [block["runs"][0]["picture"] for block in pictures]               # the first ones are drawn
    assert kept.count("b.png") == shapes.PICTURES_MOST and kept[-2:] == [None, None]  # the others are links
    assert pictures[-1]["runs"][0]["link"]["target"] == "b.png"              # to press
    long = "*a* " * (shapes.INLINE_MOST // 4 + 1)                            # one text of more than the bound
    assert parse(long, "a.md")["blocks"][0]["runs"] == [shapes.plain(long.rstrip())]  # as written
    runs = parse("\n\n".join(["*a* b " * 3_000] * 5), "a.md")["blocks"]      # thirty thousand runs asked for
    assert sum(len(block["runs"]) for block in runs) < shapes.RUNS_MOST + 6_100 and runs[-1]["runs"][0]["text"][:3] == "*a*"


def test_no_word_of_a_file_is_ever_lost():
    """Three thousand texts of signs and numbered words: each gives a document, and each word is somewhere in it, drawn,
    in what a link says, or as written. Would catch: a sign that swallows what follows, a case that raises."""
    signs = ["*", "**", "_", "`", "``", "[", "]", "(", ")", "](", "![", "<", ">", "\\", "\n", "\n\n", "    ", "# ", "- ", "1. ",
             "|", "|-|-|\n", "~~", ": ", "> ", "---\n", "===\n", "<b>", "</b>", "<!--", "-->", "https://", "&amp;", '"', " ", " "]
    dice = random.Random(20261222)                                           # the same texts at every run
    for _ in range(3_000):                                                   # each made of forty pieces
        parts = [dice.choice(signs) if dice.random() < 0.6 else f"w{n}w" for n in range(40)]
        text = re.sub(r"`{3,}|~{3,}", "``", "".join(parts))                  # a fence's own line is not drawn: left out
        whole = json.dumps(parse(text, "a.md"))                              # everything the page is given
        lost = [word for word in re.findall(r"w\d+w", text) if word not in whole]  # not one
        assert not lost, (text, lost)                                        # the text that lost it
