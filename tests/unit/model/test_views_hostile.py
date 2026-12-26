"""Hostile files of each kind, given to the makers of the formatted views: nothing that runs, sends or leads outside is
left in what the page gets, and no file costs more than its size. What the browser then does with the answers is in
`tests/e2e/test_views_hostile.py`."""
import re                                                                    # what may never be in a page
import time                                                                  # what a file costs

import pytest                                                                # a case a file

from ade.model.views import branches, drawing, notebook, sheet, webpage      # under test
from ade.model.views.shape import NotFormatted, Source                       # what is given; the refusal

NS = 'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'  # a drawing's


def page(text: str) -> str:
    """The page made of `text`, its pictures by their path in braces, without the quotes that only stand in a path."""
    return "".join(t if kind == "html" else "{%s}" % t.replace('"', "") for kind, t in webpage.make(Source(text, "d/a.html")).data["pieces"])


RUNNING = [
    "<script>alert(1)</script>", "<SCRIPT SRC=//e.example/x.js></SCRIPT>", "<script/src=x>", "<svg><script>x</script></svg>",
    "<img src=x onerror=alert(1)>", "<body onload=x>", "<svg/onload=x>", "<a href=javascript:alert(1)>x</a>", "<a href=' java\tscript:x'>x</a>",
    "<iframe src=javascript:x></iframe>", "<iframe srcdoc='<script>x</script>'></iframe>", "<object data=x></object>", "<embed src=x>",
    "<form action=//e.example><button formaction=//e.example>b</form>", "<input autofocus onfocus=x>", "<details ontoggle=x open>",
    "<math><mi xlink:href='javascript:x'>x</mi></math>", "<svg><a xlink:href='javascript:x'><text>x</text></a></svg>",
    "<svg><image href=//e.example/x /></svg>", "<svg><use href='//e.example/x#y'/></svg>", "<svg><animate attributeName=href values=javascript:x>"]
LEADING = [
    "<meta http-equiv=refresh content='0;url=//e.example'>", "<base href=//e.example>", "<link rel=stylesheet href=//e.example/x.css>",
    "<link rel=dns-prefetch href=//e.example>", "<img src=//e.example/x.png srcset='//e.example/y 2x'>", "<img src=http://e.example/x>",
    "<img src=file:///etc/passwd>", "<img src='\\\\e.example\\x.png'>", "<video src=//e.example/x poster=//e.example/y></video>",
    "<audio><source src=//e.example/x></audio>", "<table background=//e.example/x>", "<a href=//e.example ping=//e.example/p>x</a>",
    "<area href=//e.example>", "<blockquote cite=//e.example>", "<html manifest=//e.example>", "<img src=../../../etc/x.png>"]
CONFUSING = [
    "<noscript><p title='</noscript><img src=x onerror=alert(1)>'>", "<!--><script>x</script>-->", "<!--><img src=x onerror=x>--!><p>",
    "<style></style><script>x</script>", "<style><!--</style><img src=x onerror=x>--></style>", "<textarea></textarea><script>x</script>",
    "<title><img src=x onerror=x></title>", "<svg><style><img src=x onerror=x></style></svg>", "<math><style><!--</style><img onerror=x src=x>",
    "<plaintext><script>x</script>", "<xmp><img src=x onerror=x></xmp>", "<template><script>x</script></template><img src=x onerror=x>",
    "<a title='x' onclick=x title=\"\"><b/onclick=x>", "<img src='x\" onerror=\"x'>", "<p class='\"><script>x</script>'>", "<x\0y onclick=x>",
    "<![CDATA[<script>x</script>]]>", "<?php <script>x</script> ?>", "<svg><![CDATA[><img src=x onerror=x>]]></svg>", "<scr<script>ipt>x</script>",
    "<p onclick\n=\nx\u00a0onmouseover=x>", "<p/onclick=x/onmouseover=x>", "<style>@import '//e.example';a{background:url(//e.example)}</style\n>",
    "<img src=\"data:image/svg+xml,<svg onload=x>\">", "<img src='data:text/html,x'>", "<b data-x=`onclick=x`>", "</script><script>x", "<script"]


@pytest.mark.parametrize("text", RUNNING + LEADING + CONFUSING)
def test_a_page_holds_nothing_that_runs_or_leads_outside(text):
    # Catches: a program, a handler, an address that a browser would follow, ask for or look up, in any spelling that this
    # parser and a browser read differently. What is left as words is escaped.
    made = page(text)                                                        # as the page puts it in its frame
    tags = re.findall(r"<(/?[^\s>/]*)([^>]*)", made)                         # every element left in it, ours
    names = {name.lstrip("/").lower() for name, _rest in tags}               # each
    assert not names & {"script", "iframe", "object", "embed", "base", "meta", "link", "form action", "video", "audio", "source",
                        "noscript", "template", "plaintext", "xmp", "frame", "applet"}, made  # none of these
    kept = {name.lower() for _tag, rest in tags for name in re.findall(r'([^\s="]+)="[^"]*"', rest)}  # their attributes
    assert not {name for name in kept if name.startswith("on")} and not kept & {
        "srcset", "action", "formaction", "ping", "poster", "background", "data", "manifest", "srcdoc", "autofocus", "cite"}, made
    for address in re.findall(r'(?:href|src)="([^"]*)"', made):              # those that stay
        assert re.fullmatch(r"#.*|data:image/(png|jpeg|gif|webp);base64,.*|\{d?/?[^:]*\}|", address), made  # in the page, or a path


def test_a_sheet_cannot_end_itself():
    # Catches: a style sheet whose text closes its element and goes on as a page.
    made = page("<style>a{content:'</sty le><img src=x onerror=x>'}\nb{x:'<\\/style><script>'}</style>")  # words with `<`
    assert made.count("<") == 2 and made.startswith("<style>") and made.endswith("</style>")  # its own two alone


BOMB = "".join(f'<g id="g{i}">' + f'<use xlink:href="#g{i - 1}"/>' * 10 + "</g>" for i in range(1, 10))  # ten times the one before


@pytest.mark.parametrize("text, why", [
    ('<!DOCTYPE svg [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><svg %s>&b;</svg>' % NS, "declares entities"),
    ('<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg %s>&x;</svg>' % NS, "declares entities"),
    ('<!DOCTYPE svg [<!ENTITY %% p SYSTEM "http://e.example/x">]><svg %s/>' % NS, "declares entities"),
    (f'<svg {NS}><g id="g0"><path/></g>{BOMB}</svg>', "draws more than 100,000 parts"),
    (f"<svg {NS}>{BOMB.replace('<use xlink:href=\"#', '<g mask=\"url(#').replace('\"/>', ')\"/>')}<g id=\"g0\"><path/></g></svg>", "draws more than"),
    (f'<svg {NS}>{"<g/>" * 100_001}</svg>', "draws more than 100,000 parts"), (f'<svg {NS}>{"<g>" * 5_000}', "parts")])
def test_a_drawing_that_is_huge_once_drawn_stays_text(text, why):
    # Catches: a few hundred bytes that take a browser's memory: entities, parts behind references ten times over, a file
    # read from the disk or asked for on the network.
    started = time.perf_counter()                                            # what the refusal costs
    with pytest.raises(NotFormatted, match=why):                             # said
        drawing.make(Source(text, "a.svg"))                                  # as the use case gives it
    assert time.perf_counter() - started < 2                                 # bounded


def test_a_drawing_that_refers_to_itself_is_no_bomb():
    # Catches: a loop of references that never ends here (a browser draws nothing for it).
    text = f'<svg {NS}><g id="a"><use href="#b"/></g><g id="b"><use href="#a"/></g><use href="#a"/></svg>'  # round and round
    assert drawing.make(Source(text, "a.svg")).data == {"svg": text}         # drawn


PATTERNS = "".join(f'<pattern id="p{i}"><g %s>{"<rect/>" * 10}</g></pattern>' % f'fill="url(#p{i + 1})"' for i in range(9))
SHEET = "".join(f"/* {{ */ g.c{i} , #none {{ stroke: red; fill : url( '#p{i + 1}' ) }}" for i in range(9))  # the same, by class


@pytest.mark.parametrize("inside", [
    PATTERNS, re.sub(r'fill="(url\(#p\d+\))"', r'style="stroke:red;fill:\1"', PATTERNS),
    f"<style>{SHEET}</style>" + re.sub(r'fill="url\(#p(\d+)\)"', lambda m: f'class="a c{int(m[1]) - 1}"', PATTERNS),
    f'<style>:not(b){{fill:url(#p)}}</style><pattern id="p">{"<path/>" * 90}</pattern>' + "<rect/>" * 2_000,
    '<use href="#b"/><g id="b"><use href="#a"/>' + "<path/>" * 900 + '</g><g id="a">' + '<use href="#b"/>' * 9 + "</g>" + '<use href="#a"/>' * 40])
def test_what_each_part_inside_takes_is_counted_for_each(inside):
    # Catches: a fill said once and drawn by ten parts, ten deep, by an attribute, a style, a class or any other way; a part
    # counted without what it draws because it was first met inside itself.
    with pytest.raises(NotFormatted, match="draws more than"):               # its text is shown
        drawing.make(Source(f'<svg {NS}>{inside}<rect fill="url(#p0)"/></svg>', "a.svg"))


@pytest.mark.parametrize("many", [1, 12, 200])
def test_a_drawing_as_the_drawing_programs_write_it_is_drawn(many):
    # Catches: a common file kept as text: a gradient for each class of the sheet, some built on another, one mask for all.
    every = range(many)                                                      # each colour of the picture
    text = (f'<svg {NS}><defs><style>' + "".join(f".c{i}{{fill:url(#g{i});}}" for i in every) + ".m{mask:url(#m)}</style>"
            + "".join(f'<linearGradient id="g{i}" xlink:href="#g0"><stop offset="0"/><stop offset="1"/></linearGradient>' for i in every)
            + f'<mask id="m">{"<path/>" * 90}</mask></defs><g class="m" style="mask:url(#m)">' + "".join(f'<path class="c{i}"/>' * 9 for i in every) + "</g></svg>")
    assert drawing.make(Source(text, "a.svg")).data == {"svg": text}         # drawn


@pytest.mark.parametrize("maker, text", [
    (sheet, "x," * 100_000 + "x\n1"), (sheet, "\n".join(["a,b"] * 200_000)), (sheet, '"' * 500_001), (sheet, "1" * 400 + " " * 90 + "x\n1"),
    (sheet, ",".join(["1" + " " * 499 + "x"] * 200)), (branches, "[" * 100_000), (branches, "[" * 150 + "]" * 150), (branches, "[" + "1," * 600_000 + "1]"),
    (branches, '"' + "\\\\" * 500_000 + '"'), (branches, '{"a":' * 90_000), (drawing, "<" * 500_000), (webpage, "<" * 500_000),
    (webpage, "<p " + "a " * 200_000 + ">"), (webpage, "<div>" * 100_000), (webpage, "<!--" * 100_000), (webpage, "&" * 500_000),
    (webpage, "<script>" * 60_000), (webpage, "<style>" + "<!-" * 200_000), (notebook, "[" * 100_000), (notebook, '{"nbformat": 4, "cells": [1, null, {}]}')])
def test_no_file_costs_more_than_its_size(maker, text):
    # Catches: a maker that a small file keeps busy for minutes, or that ends the request with an error of Python's.
    started = time.perf_counter()                                            # its cost
    try:
        maker.make(Source(text, "a.x"))                                      # made, …
    except NotFormatted as refused:                                          # … or refused in words
        assert str(refused)                                                  # never empty
    assert time.perf_counter() - started < 5                                 # half a megabyte
