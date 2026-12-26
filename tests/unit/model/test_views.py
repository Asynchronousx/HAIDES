"""The makers of the formatted views (`model.views`): a table, a JSON file's branches, a drawing, a page, a notebook, each
from a file's text alone. Expected values are written out here. Their hostile files are in `test_views_hostile.py`."""
import json                                                                  # a notebook's file

import pytest                                                                # a case a file

from ade.model.file_views import TABLE, two_views                            # which names take which view
from ade.model.views import branches, drawing, notebook, sheet, webpage      # under test
from ade.model.views.shape import NotFormatted, Source                       # what is given; the refusal


def said(maker, text: str, path: str = "a.x") -> str:
    """Why `maker` refuses `text`, after «shown as text: »."""
    with pytest.raises(NotFormatted) as refused:                             # the one refusal
        maker.make(Source(text, path))                                       # as the use case gives it
    return str(refused.value)                                                # its words


@pytest.mark.parametrize("name, kind", [
    ("a.md", "markdown"), ("a.SVG", "svg"), ("d/a.csv", "csv"), ("a.tsv", "csv"), ("a.json", "json"), ("a.geojson", "json"),
    ("a.webmanifest", "json"), ("a.html", "html"), ("A.HTM", "html"), ("a.ipynb", "notebook"),
    ("a.mdx", None), ("a.jsonl", None), ("a.json5", None), ("a.xhtml", None), ("a.svg\n", None), ("svg", None), ("a.html.bak", None)])
def test_which_names_take_a_view(name, kind):
    # Catches: a name taken by its middle, in one case alone, or by a kind that cannot read it.
    assert two_views(name) == kind                                           # its row, or none


def test_the_first_view_of_each_kind():
    # Catches: a file that opens in the other view than was decided for its kind.
    assert {kind: row.first for kind, row in TABLE.items()} == {
        "markdown": "formatted", "svg": "formatted", "csv": "formatted", "json": "text", "html": "text", "notebook": "formatted"}


def test_a_table():
    # Catches: a quoted cell cut at its comma or its line's end, a row at the wrong line, a number on the wrong side, a
    # formula worked out, an empty line drawn, a short row that breaks the columns.
    text = 'name,amount,"a, b"\r\nfirst,"1,234.50",x\r\n\r\n"two\nlines",-3,=1+1\r\nlast,,\r\nshort\r\n'  # as a program writes it
    made = sheet.make(Source("\ufeff" + text, "a.csv"))                      # with an editor's mark
    assert made.data["head"] == ["name", "amount", "a, b"] and made.data["head_line"] == 1
    assert made.data["rows"] == [[2, ["first", "1,234.50", "x"]], [4, ["two lines", "-3", "=1+1"]], [6, ["last", "", ""]], [7, ["short"]]]
    assert made.data["right"] == [False, True, False] and made.data["wide"] == [9, 8, 4]  # numbers; the longest cell
    assert (made.data["rest"], made.data["wider"], made.lines) == (0, 0, 8)  # whole


@pytest.mark.parametrize("path, text, head", [
    ("a.csv", "a;b;c,d\n1;2;3\n", ["a", "b", "c,d"]), ("a.csv", "a\tb\n1\t2\n", ["a", "b"]), ("a.csv", "a|b\n", ["a", "b"]),
    ("a.tsv", "a,b\tc\n", ["a,b", "c"]), ("a.csv", "alone\n1\n", ["alone"]), ("a.csv", '"x;y;z",b\n', ["x;y;z", "b"])])
def test_what_stands_between_the_cells(path, text, head):
    # Catches: a file of another country's program read as one column; a mark counted inside quotes; a `.tsv` split at commas.
    assert sheet.make(Source(text, path)).data["head"] == head               # the first row's


@pytest.mark.parametrize("cells, right", [(["1", "2.5", "-3"], True), (["$1,000", "12 %", "(3)"], True), (["1e6"], True), (["1", "n/a"], False),
                                          (["1.2.3-beta"], False), (["2026-01-02"], False), (["", ""], False), (["1", ""], True)])
def test_a_column_of_numbers(cells, right):
    # Catches: dates or versions set as numbers, an empty cell that turns a column.
    assert sheet.make(Source("h\n" + "\n".join(f'"{c}"' for c in cells), "a.csv")).data["right"] == [right]


def test_a_table_is_bounded_and_says_what_is_left_out():
    # Catches: 100,000 rows sent to the page, a row or a column left out and not said, a cell of a megabyte.
    made = sheet.make(Source("h\n" + "1\n" * 100_000, "a.csv"))              # long
    assert len(made.data["rows"]) == 2_000 and made.data["rest"] == 98_000   # the first ones, the rest counted
    made = sheet.make(Source(",".join("x" * 1_000 for _ in range(300)) + "\n1", "a.csv"))  # wide
    assert len(made.data["head"]) == len(made.data["wide"]) == 200 and made.data["wider"] == 100  # likewise
    assert made.data["head"][0] == "x" * 500 + "…" and max(made.data["wide"]) == 40  # cut
    assert said(sheet, "\n\n") == said(sheet, "") == "it holds no row"       # nothing to draw


def test_the_branches_of_a_json_file():
    # Catches: a value worked out (a long number, an escape), a line that is not the file's, a comma lost, a branch whose
    # end or size is wrong, an empty one that can be folded.
    text = '{"a": 12345678901234567890.10, "b\\u00e9": [true, null,\n "x"], "c": {}, "d": {"e": []}}'  # two lines
    assert branches.make(Source(text, "a.json")).data["lines"] == [
        [0, "", "", "{", 1, 11, 4], [1, '"a"', "number", "12345678901234567890.10,", 1, 0, 0],
        [1, '"b\\u00e9"', "", "[", 1, 6, 3], [2, "", "keyword", "true,", 1, 0, 0], [2, "", "keyword", "null,", 1, 0, 0],
        [2, "", "string", '"x"', 2, 0, 0], [1, "", "", "],", 2, 0, 0], [1, '"c"', "", "{},", 2, 0, 0],
        [1, '"d"', "", "{", 2, 10, 1], [2, '"e"', "", "[]", 2, 0, 0], [1, "", "", "}", 2, 0, 0], [0, "", "", "}", 2, 0, 0]]
    assert [made[3] for made in branches.make(Source(" 7 ", "a.json")).data["lines"]] == ["7"]  # one value alone


@pytest.mark.parametrize("text, why", [
    ('{"a": 1,}', "line 1"), ("{\n 'a': 1}", "line 2"), ("", "line 1"), ("[NaN]", "NaN is no value"), ("[1] // x", "line 1"), ("[1", "line 1")])
def test_what_is_no_json_says_where(text, why):
    # Catches: a file with comments drawn half, or one refused without a word that helps.
    assert said(branches, text).startswith("it is not valid JSON (") and why in said(branches, text)


def test_a_drawing_is_its_own_text_and_nothing_else_is_one():
    # Catches: a drawing changed on its way, another XML, or a file with no namespace (a browser draws neither) taken for one.
    text = '<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><g id="a"/><use href="#a"/></svg>'  # small
    assert drawing.make(Source("\ufeff" + text, "a.svg")).data == {"svg": text}  # as written
    assert said(drawing, "<svg><g/></svg>") == said(drawing, "<html xmlns='x'/>") == "it is not an SVG picture"
    assert said(drawing, "<svg xmlns='http://www.w3.org/2000/svg'>\n<g></svg>") == "it is not a well-formed SVG (line 2)"


def test_a_page_keeps_its_look_its_places_and_its_folders_pictures():
    # Catches: a page without its styles, a picture of the folder lost or read from another place, a link inside the page
    # that leads nowhere, words lost or turned into elements.
    text = ('<!doctype html><style>p > b { color: red }</style><h1 id="t" class="x">A &lt;b&gt; &amp; c</h1><a href="#t">up</a>'
            '<img src="i/a.png" alt="p"><img src="data:image/png;base64,AAAA"><a href="https://example.com/?a=1&b=2">out</a><br>')
    assert webpage.make(Source(text, "docs/a.html")).data["pieces"] == [
        ["html", '<style>p > b { color: red }</style><h1 id="t" class="x">A &lt;b&gt; &amp; c</h1><a href="#t">up</a><img src="'],
        ["picture", "docs/i/a.png"],
        ["html", '" alt="p"><img src="data:image/png;base64,AAAA"><a title="https://example.com/?a=1&amp;b=2">out</a><br>']]


def test_a_notebook_is_its_texts_its_code_and_what_it_printed():
    # Catches: an output lost, a picture drawn from a program's bytes, an error's colours as rubbish, a line of a cell taken
    # for one of the file.
    cells = [{"cell_type": "markdown", "source": ["# T\n", "words"]},
             {"cell_type": "code", "source": "1+1", "outputs": [
                 {"output_type": "stream", "text": ["hi\n"]},
                 {"output_type": "execute_result", "data": {"text/plain": "2", "image/png": "AAAA", "text/html": "<b>"}},
                 {"output_type": "error", "traceback": ["\x1b[31mBad\x1b[0m", "line"]}]}, {"cell_type": "raw", "source": "raw"}]
    book = {"nbformat": 4, "metadata": {"language_info": {"name": "python"}}, "cells": cells}  # as Jupyter writes it
    made = notebook.make(Source(json.dumps(book), "a.ipynb"))                # its pieces
    assert [block["kind"] for block in made.blocks] == ["heading", "text", "code", "quote", "code"] and made.lines == 0
    assert "line" not in made.blocks[0] and made.blocks[2]["text"] == "1+1"  # no place in the file
    assert made.blocks[3]["blocks"][0]["text"] == "hi\n2\n[a picture: image/png]\nBad\nline"  # named, never drawn
    assert said(notebook, json.dumps({"nbformat": 3, "worksheets": []})) == "it is not a notebook of the format 4"
    assert said(notebook, "{") == "it is not valid JSON"                     # cut
