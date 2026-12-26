"""The made-up view of `docs/architecture.md` («To add a view of a file»), added to a copy of the app by exactly the lines
that stand there: each says which file it goes into."""
from __future__ import annotations

import re                                                                    # the lines of the page
import shutil                                                                # the copy
from pathlib import Path                                                     # the repository

REPO = Path(__file__).resolve().parents[3]                                   # as it is


def steps() -> "list[tuple[str, str]]":
    """Every line of the page's example: its file, its text."""
    page = (REPO / "docs" / "architecture.md").read_text(encoding="utf-8")   # as a person reads it
    block = page.split("### To add a view of a file", 1)[1].split("```\n", 2)[1]  # the first block under the heading
    wide = min(len(line) - len(line[line.index(" "):].lstrip()) for line in block.splitlines())  # where the lines begin
    return [(line.split(" ", 1)[0], line[wide:]) for line in block.splitlines()]  # as they are written there


def added(folder: Path) -> Path:
    """A copy of the app in `folder` with the view added, each line where the page says; the copy's root."""
    shutil.copytree(REPO / "ade", folder / "ade", ignore=shutil.ignore_patterns("__pycache__"))  # the app alone
    for name in ("tests", "product.json"):                                   # what the fake app is started with
        (folder / name).symlink_to(REPO / name)                              # as it is
    for path, line in steps():                                               # in order
        file = folder / path                                                 # where it goes
        text = file.read_text(encoding="utf-8") if file.exists() else ""     # a new file, or one that is there
        if text and re.match(r"(from|import) ", line):                       # an import: before the first one of its kind
            text = re.sub(r"^(?=(from ade|import \* as))", lambda _: f"{line}\n", text, count=1, flags=re.M)
        elif text and line.startswith("    \""):                             # a row: the table's last
            head, rest = text.split("TABLE: ", 1)                            # what stands before the table
            text = f"{head}TABLE: " + rest.replace("\n}\n", f"\n{line}\n}}\n", 1)  # before its end
        else:                                                                # any other line
            text += f"{line}\n"                                              # at the end
        file.write_text(text, encoding="utf-8")                              # written
    return folder                                                            # started from there
