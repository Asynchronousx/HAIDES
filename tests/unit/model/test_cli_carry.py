"""The table `[carry]` of a file that describes a CLI (`model/cli_carry`): what it holds, what is refused by name, and where
a session's file is looked for (`adapters/found_file`).
"""
import asyncio
import os

import pytest

from ade.adapters.found_file import found_file
from ade.model.cli_carry import Carry, carried
from ade.model.cli_description import DescriptionError, parse

WHOLE = '''name = "madeup"
label = "Made up"
program = "madeup"
versions = []
[lines]
start = []
resume = ["--session", "{id}"]
[id]
from = "report"
shape = "{hex:8}"
[account]
variable = "MADEUP_HOME"
folder = ".madeup"
login = []
[carry]
file = "sessions/*/*_{id}.jsonl"
line = ["--fork", "{file}"]
'''


def changed(old: str, new: str) -> str:
    """The file with one thing changed."""
    assert old in WHOLE
    return WHOLE.replace(old, new)


def test_what_it_says():
    """Both keys; a file without the table carries nothing."""
    assert parse(WHOLE, "madeup").carry == Carry("sessions/*/*_{id}.jsonl", ("--fork", "{file}"))
    assert parse(WHOLE.partition("[carry]")[0], "madeup").carry is None


@pytest.mark.parametrize("old, new, key", [
    ('file = "sessions', 'file = "/sessions', "carry.file"), ('file = "sessions/', 'file = "../', "carry.file"),
    ('_{id}', '_x', "carry.file"), ('*/*_{id}', '{id}/{id}', "carry.file"), ('sessions/', 'a//', "carry.file"),
    ('.jsonl"', '/"', "carry.file"), ('"{file}"]', '"x"]', "carry.line"), ('"--fork", "{file}"', "", "carry.line"),
    ('line = ["--fork", "{file}"]', "", "carry.line"), ('[carry]', '[carry]\nmore = 1', "carry.more"),
    ('variable = "MADEUP_HOME"\n', "", "carry"), ('resume = ["--session", "{id}"]\n', "", "carry")])
def test_what_is_wrong_is_named(old, new, key):
    """The key, for whoever wrote it."""
    with pytest.raises(DescriptionError) as refused:
        parse(changed(old, new), "madeup")
    assert str(refused.value).find(key.rpartition(".")[2]) >= 0, refused.value


def test_the_path_of_a_file_is_one_argument():
    """Whatever signs it holds."""
    assert carried(("--fork", "from={file}"), "/a b/$(x) {id}") == ("--fork", "from=/a b/$(x) {id}")
    with pytest.raises(ValueError):
        carried(("{file}",), "/a\0b")


def test_where_the_file_is(tmp_path):
    """By its name below the folder, whatever signs the folder holds; the last one written; a folder is none."""
    root = tmp_path / "a[1]*"
    for number, name in enumerate(("p/1_abc.jsonl", "q/2_abc.jsonl", "q/3_abd.jsonl", "abc.jsonl")):
        (root / "sessions" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "sessions" / name).write_text("")
        os.utime(root / "sessions" / name, (100 - number, 100 - number))
    (root / "sessions" / "r" / "4_abc.jsonl").mkdir(parents=True)
    look = lambda id, folder=str(root): asyncio.run(found_file(folder, "sessions/*/*_{id}.jsonl", id))
    assert look("abc") == str(root / "sessions" / "p" / "1_abc.jsonl")
    assert look("*") is None and look("") is None and look("abc", "elsewhere") is None and look("zzz") is None
