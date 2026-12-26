"""A parsed Markdown file written as lines, one a block, so that a test's expectation reads like the page it describes.

`h2 Words #words` a heading and its anchor; `p …` a paragraph; `code NAME` with its lines under it; `rule`; `raw` with
its lines; `quote`, `ul`, `ol 3` (its first number; `loose` when its items stand apart) with what they hold two columns
in, each item after `-`, `[x]` or `[ ]`; `table left,,right` with its rows, the head first. In a text, `b(…)`, `i(…)`,
`s(…)` and `c(…)` are its looks, `{…|web ADDRESS}`, `{…|file PATH}`, `{…|heading ANCHOR}` a link, `{…|picture PATH}` a
picture that is drawn, `/` a line's end asked for.
"""
from __future__ import annotations

from ade.model.markdown import Block, Run, parse                             # what is written out


def words(runs: list[Run]) -> str:
    """A text's runs, in one line."""
    out = []                                                                 # in order
    for run in runs:                                                         # each stretch
        text = run["text"].replace("\n", "/")                                # a break is seen
        text = f"{run['look']}({text})" if run["look"] else text             # its looks
        if run["picture"]:                                                   # drawn
            text = f"{{{text}|picture {run['picture']}}}"                    # from where
        elif run["link"]:                                                    # pressed
            text = f"{{{text}|{run['link']['kind']} {run['link']['target']}}}"  # where it leads
        out.append(text)                                                     # as written above
    return "".join(out)                                                      # one line


def lines(blocks: list[Block]) -> list[str]:
    """Blocks as lines, what a container holds two columns in."""
    out = []                                                                 # in order
    for block in blocks:                                                     # each
        kind = block["kind"]                                                 # says what it has
        if kind == "heading":                                                # its level, its words, its anchor
            out.append(f"h{block['level']} {words(block['runs'])} #{block['anchor']}")
        elif kind == "text":                                                 # a paragraph
            out.append(f"p {words(block['runs'])}")
        elif kind in ("code", "raw"):                                        # as written
            out += [kind + (f" {block['name']}" if kind == "code" else ""), *(f"  {x}" for x in block["text"].split("\n"))]
        elif kind == "quote":                                                # what it holds
            out += ["quote", *(f"  {x}" for x in lines(block["blocks"]))]
        elif kind == "list":                                                 # its items
            out.append(("ul" if block["first"] is None else f"ol {block['first']}") + (" loose" if block["loose"] else ""))
            for item in block["items"]:                                      # each on its own
                held = lines(item["blocks"]) or [""]                         # nothing, in an empty one
                out += [f"  {({None: '-', True: '[x]', False: '[ ]'})[item['done']]} {held[0]}", *(f"    {x}" for x in held[1:])]
        elif kind == "table":                                                # its sides, its rows
            table = block["table"]                                           # the head first
            out += [f"table {','.join(table['aligns'])}",
                    *(f"  {' | '.join(words(cell) for cell in row)}" for row in [table["head"], *table["rows"]])]
        else:                                                                # a line across
            out.append(kind)
    return out                                                               # the page, as lines


def drawn(text: str, path: str = "docs/page.md") -> list[str]:
    """`text`, the file at `path`, parsed and written as lines."""
    return lines(parse(text, path)["blocks"])                                # what the page would draw
