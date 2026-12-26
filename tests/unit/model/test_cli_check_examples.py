"""The right value of each key of a CLI's description (`model/cli_check/examples`), shown to who wrote another."""
import tomllib                                                               # each example, read on its own

import pytest                                                                # the tables

from ade.model import cli_table                                              # the reader: what it asks for
from ade.model.cli_check.examples import EXAMPLES, SHORT, inline, meant, named, right, smallest  # under test
from ade.model.cli_description import DescriptionError, parse                # what refuses a file

LISTED = ("answer.list", "answer.at", "answer.entry")                       # a record that is printed: none beside
                                                                             # one that is a file
TABLED = ("models.thinks", "models.before", "models.ready", "models.set.file",
          "models.set.here")                                                 # none beside a list that is JSON, or
                                                                             # a model that a line tells
OTHERS = (*LISTED, *TABLED, "title", "history", "id.", "server.", "carry.",  # the keys of a CLI without a list of its
          *(f"lines.{key}" for key in (                                      # own: refused beside one
              "start", "prompt", "resume", "interrupt", "end_commands", "worktree")))


ANSWERED = ("id.at", "id.id", "id.name")                                     # of a list that is one JSON answer
OF_LISTS = ("sessions.", "id.file", "id.folders", "answer.file", *TABLED)    # not beside ids that a list tells


def whole(without: "tuple[str, ...]" = (*OF_LISTS, *ANSWERED), source: str = "list") -> str:
    """All the examples that one file can hold, but for the keys that start with one of `without`: those at the top,
    then each table with its own. `source`: where a session's id comes from."""
    tables: "dict[str, list[str]]" = {"": []}
    for key, line in ({**EXAMPLES, "id.from": f'from = "{source}"'}).items():
        if not key.startswith(without):
            tables.setdefault(key.rpartition(".")[0], []).append(line)
    return "\n".join((f"[{name}]\n" if name else "") + "\n".join(lines) + "\n" for name, lines in tables.items())


# A CLI whose session is made before it is opened, with a list that is a table, and settings in files.
FOURTH = """name = "madeup"
label = "Made up"
program = "madeup"
versions = []
[lines]
start = ["--session", "{id}"]
resume = ["--session", "{id}"]
[id]
from = "ours"
shape = "{hex:8}"
[models]
read = "table"
id = "{provider}/{model}"
efforts = ["low", "high"]
""" + "\n".join((*(EXAMPLES[f"models.{key}"] for key in (
    "list", "thinks", "effort", "before", "before_effort", "ready")),
                "[models.set]", *(EXAMPLES[f"models.set.{key}"] for key in ("file", "here", "model")),
                "[models.set.agent]", *(line for key, line in EXAMPLES.items() if key.startswith("models.set.agent."))))


def test_together_they_are_five_files_with_every_key_the_reader_knows(monkeypatch):
    """Read by the reader itself: it refuses none, and asks for none that has no example. Five files, for a CLI has a
    list of its own, or one that ids are found in, in lines or as JSON, or tells them and keeps a file beside, or takes an id of ours."""
    # Catches: a key that is added to the description and never shown to anybody, and an example that is wrong itself.
    asked, take = set(), cli_table.Table.take

    def noted(table, key, *rest):
        """The key it asks for, by its whole name; then as ever."""
        asked.add(table._at + key)
        return take(table, key, *rest)
    monkeypatch.setattr(cli_table.Table, "take", noted)
    assert parse(whole(without=OTHERS), "madeup").sessions
    assert parse(whole(), "madeup").ids.listed
    assert parse(whole(without=OF_LISTS), "madeup").ids.key
    assert parse(whole(without=("sessions.", "id.list", *ANSWERED, *LISTED, *TABLED), source="report"), "madeup").ids.file
    assert parse(FOURTH, "madeup").models.set_by.here
    assert asked == {*EXAMPLES, *SHORT}


@pytest.mark.parametrize("wrong, right_one", [
    ("lines.promt", "lines.prompt"), ("labl", "label"), ("server.runing", "server.running"), ("id.form", "id.from"),
    ("resume", "lines.resume"), ("model", "models"), ("lines.zzzz", "lines"), ("zzzz", "lines"),
    ("sessions.atach", "sessions.attach"), ("sessions.zzzz", "sessions"), ("session", "sessions"),
])
def test_a_slip_gets_the_key_that_was_meant(wrong, right_one):
    """The nearest of its table, then of the file; the table itself when nothing is near."""
    # Catches: `promt` refused, with an example of something else.
    assert meant(wrong) == right_one


def test_what_is_shown_can_be_written_as_it_stands():
    """For every key: TOML, the key in its table, and beside it what it is worth nothing without."""
    # Catches: a person who copies the example into the file and gets the next refusal.
    for key in EXAMPLES:
        found = tomllib.loads(right(key))
        for part in key.split("."):
            assert part in found, key
            found = found[part]
    assert "[id]" in right("lines.resume") and "efforts" in right("models.effort")
    assert all(one in right("lines.end_commands") for one in ("interrupt = ", "resume = ", "[id]"))
    assert "reason = " in right("sessions.reasons")
    for table in SHORT:                                                      # a whole table, in one line of a sentence
        assert tomllib.loads(right(table))[table.partition(".")[0]] and inline(table).startswith(f"[{table}] ")


@pytest.mark.parametrize("program, name", [
    ("madeup", "madeup"), ("Made_Up.py", "made-up-py"), ("x" * 60, "x" * 32), ("7z+", "7z"),
])
def test_the_smallest_file_is_a_whole_one(program, name):
    """Whatever the program is called, the file is taken under the name it is given."""
    # Catches: a first file that HAIDES refuses for its name.
    assert named(program) == name and parse(smallest(program), name).program == program
    with pytest.raises(DescriptionError):                                    # as every other file, it goes by its name
        parse(smallest(program), "another")
