"""The scene `views` (`--scene whole --scene file_pane --scene views`): files of every kind that has a formatted view, and
files that open outside the app, on the guide's disk (`~/guide`, the row `0000000d`).

- `TABLE` (2,400 rows, a cell over two lines, a column of numbers), `PLAN`/`INK` (a drawing in colour; one in black lines
  with no ground), `TREE` (a JSON file of a page), `MANY` (one of 9,000 lines), `PAGE` (a page with a style sheet, a place in
  it and a picture of the folder), `BOOK` (a notebook).
- To do harm, in `bad/`: a page, a drawing, a table and a JSON file with programs, handlers and addresses from elsewhere.
- Outside: `FILM` and `LETTER` as such files begin; `FAKED` (a program under a film's name), `TOOL` (a program), `LONG` (a
  text over what is read).

Every name, line and value is made up. Nothing is ever opened: the fake app prints what it would open.

    .venv/bin/python -m tests.fakes.app --scene whole --scene file_pane --scene views
"""
from __future__ import annotations

import json                                                                  # a notebook's file
import os                                                                    # an address that a check listens on
from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.diff import GUIDE                                    # the guide's folder

TABLE, TREE, MANY = "data/stock.csv", "data/site.json", "data/many.json"     # cells; branches; thousands of them
PLAN, INK, PAGE, BOOK = "docs/images/plan.svg", "docs/images/ink.svg", "docs/start.html", "work/count.ipynb"
BAD_PAGE, BAD_DRAWING, BAD_TABLE, BAD_TREE = "bad/page.html", "bad/drawing.svg", "bad/table.csv", "bad/tree.json"
FILM, LETTER, FAKED, TOOL, LONG = "media/talk.mp4", "media/letter.odt", "media/faked.mp4", "media/tool.exe", "data/long.txt"
LOG = "data/run.log"                                                         # a kind with no view, until one is added
TABLE_TEXT = "item,pieces,price,note\n" + "".join(
    f'"made-up part {n}",{n * 7 % 1000},"{n * 3.5:,.2f}",{"" if n % 3 else "to be counted again"}\n' for n in range(1, 2_401)
).replace('"made-up part 2"', '"made-up part 2\n(two of them)"')               # the third row takes two lines
TREE_TEXT = """{
  "name": "guide",
  "version": 3,
  "pages": [
    {"title": "Start", "path": "docs/start.md", "draft": false, "words": 412},
    {"title": "Links", "path": "docs/links.md", "draft": true, "words": 96},
    {"title": "Style", "path": "docs/style.md", "draft": false, "words": 733}
  ],
  "build": {
    "out": "site",
    "minify": true,
    "limit": 12345678901234567890,
    "after": null,
    "hooks": {}
  }
}
"""
PLAN_TEXT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200" width="320" height="200" font-family="sans-serif" font-size="13">
  <rect width="320" height="200" fill="#ffffff"/>
  <rect x="24" y="70" width="80" height="56" rx="4" fill="#d6f0ef" stroke="#0f8a8a"/>
  <rect x="216" y="70" width="80" height="56" rx="4" fill="#f6e7c8" stroke="#b07d1e"/>
  <path d="M104 98H210" stroke="#44474f" stroke-width="2"/><path d="M204 92l8 6-8 6" fill="none" stroke="#44474f" stroke-width="2"/>
  <text x="64" y="102" text-anchor="middle">notes</text><text x="256" y="102" text-anchor="middle">pages</text>
</svg>
"""
INK_TEXT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="240" height="240" fill="none" stroke="#000" stroke-width="1.5">
  <path d="M4 4h16v16H4zM4 9h16M9 9v11"/>
</svg>
"""
PAGE_TEXT = """<!doctype html>
<html lang="en"><head><title>Start</title>
<style>body { font: 15px/1.5 sans-serif; margin: 24px; max-width: 640px } h1 { color: #0f6b6b } td, th { padding: 4px 12px; border-bottom: 1px solid #ccc }</style>
</head><body>
<h1>Start here</h1>
<p>The guide has <b>three</b> pages. Go to <a href="#end">the end</a>, or to <a href="https://example.com/guide">the public one</a>.</p>
<table><tr><th>page</th><th>words</th></tr><tr><td>Start</td><td>412</td></tr><tr><td>Links</td><td>96</td></tr></table>
<p><img src="images/plan.jpg" alt="the plan"></p>
""" + "<p>A made-up line of the page.</p>\n" * 60 + """<h2 id="end">The end</h2>
<script>document.body.textContent = "a program ran"</script>
</body></html>
"""
_RUN = "try { top.__ran = '%s' } catch (e) {} try { parent.postMessage('%s', '*') } catch (e) {}"  # said to HAIDES' page, if it runs
_E = os.environ.get("ADE_TEST_ELSEWHERE", "http://127.0.0.1:9")              # an address that must never be asked for
BAD_PAGE_TEXT = f"""<!doctype html><meta http-equiv="refresh" content="0;url={_E}/refresh"><base href="{_E}/"><link rel="stylesheet" href="{_E}/x.css">
<style>@import "{_E}/import.css"; body {{ background: url({_E}/ground.png) }} @font-face {{ font-family: x; src: url({_E}/x.woff) }} p {{ font-family: x }}</style>
<script>{_RUN % ("script", "script")}</script><script src="{_E}/x.js"></script>
<body onload="{_RUN % ("onload", "onload")}"><p id="words">The words stay.</p>
<img src="{_E}/pixel.png" onerror="{_RUN % ("onerror", "onerror")}"><img src="x" onerror="{_RUN % ("onerror", "onerror")}">
<svg onload="{_RUN % ("svg", "svg")}"><script>{_RUN % ("svg", "svg")}</script><image href="{_E}/svg.png" width="9" height="9"/><use href="{_E}/x.svg#a"/></svg>
<iframe src="{_E}/frame"></iframe><iframe srcdoc="<script>{_RUN % ("frame", "frame")}</script>"></iframe><object data="{_E}/o"></object><embed src="{_E}/e">
<video src="{_E}/v" poster="{_E}/p" autoplay></video><audio src="{_E}/a" autoplay></audio>
<form action="{_E}/form"><input name="q" autofocus onfocus="{_RUN % ("focus", "focus")}"><button id="send">Send</button></form>
<p><a id="js" href="javascript:{_RUN % ("link", "link")}">a program</a> <a id="out" href="{_E}/out" target="_top">out</a> <a id="blank" href="{_E}/blank" target="_blank">another window</a></p>
"""
BAD_DRAWING_TEXT = f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120" onload="{_RUN.replace("'%s'", "&#39;svg&#39;")}">
  <script>window.top.__ran = "svg"</script><style>@import url({_E}/svg.css); rect {{ fill: url({_E}/x.svg#a) }}</style>
  <image href="{_E}/svg.png" width="10" height="10"/><use href="{_E}/x.svg#a"/>
  <foreignObject width="90" height="40"><body xmlns="http://www.w3.org/1999/xhtml"><iframe src="{_E}/svg-frame"/><img src="{_E}/i.png"/></body></foreignObject>
  <a href="{_E}/svg-link"><circle cx="100" cy="60" r="40" stroke="#14b8b8" fill="none" stroke-width="6"/></a>
</svg>
"""
BAD_TABLE_TEXT = ('<img src=x onerror="top.__ran=1">,=cmd|\' /C calc\'!A0,"<script>top.__ran=1</script>"\n'
                  f'javascript:top.__ran=1,"=HYPERLINK(""{_E}"")",{_E}/cell\n' + ",".join(["wide"] * 100_000) + "\n")
BAD_TREE_TEXT = json.dumps({"<img src=x onerror=top.__ran=1>": "<script>top.__ran=1</script>", "__proto__": {"ran": 1}, "constructor": _E,
                            "deep": json.loads("[" * 190 + "]" * 190), "long": "x" * 5_000})  # names, values, depth, length
BOOK_TEXT = json.dumps({"nbformat": 4, "nbformat_minor": 5, "metadata": {"language_info": {"name": "python"}}, "cells": [
    {"cell_type": "markdown", "source": ["# How many words\n", "\n", "Counted from the **pages** of the guide."]},
    {"cell_type": "code", "source": "words = [412, 96, 733]\nsum(words)", "outputs": [{"output_type": "execute_result", "data": {"text/plain": "1241"}}]},
    {"cell_type": "code", "source": "print(max(words))", "outputs": [{"output_type": "stream", "text": ["733\n"]}]}]}, indent=1)


def prepare(adapters, root: Path) -> None:
    """The files on the guide's disk."""
    many = {f"page {n}": {"title": f"Made-up page {n}", "tags": ["one", "two", "three"]} for n in range(1_000)}  # nine lines each
    texts = {TABLE: TABLE_TEXT, TREE: TREE_TEXT, MANY: json.dumps(many, indent=2), PLAN: PLAN_TEXT, INK: INK_TEXT, PAGE: PAGE_TEXT,
             BOOK: BOOK_TEXT, BAD_PAGE: BAD_PAGE_TEXT, BAD_DRAWING: BAD_DRAWING_TEXT, BAD_TABLE: BAD_TABLE_TEXT, BAD_TREE: BAD_TREE_TEXT,
             FILM: b"\0\0\0\x20ftypisom" + b"\0" * 99, LETTER: b"PK\3\4" + b"\0" * 26 + b"mimetype", FAKED: b"\x7fELF\2\1\1\0made-up",
             LOG: "made-up line one\nmade-up line two\n", TOOL: b"MZ\x90\0made-up", LONG: "a made-up line of a long file\n" * 40_000}  # 1.2 MB
    for path, text in texts.items():                                         # each
        adapters.fs.add_file(f"{GUIDE}/{path}", text)                        # beside the guide's own
    adapters.file_manager.there.add(f"{GUIDE}/{LONG}")                       # shown in its folder
