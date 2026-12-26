"""A CLI described by a file (`model/cli_description`): what a file may say, how a wrong one is refused, how a line is
filled. The files are made up; those of the app are checked in `tests/unit/test_shipped_clis.py`.
"""
import re                                                                    # one key changed in a file
import tomllib                                                               # a check on the made-up file itself

import pytest                                                                # the tables

from ade.model.cli_description import (BESIDE, Account, Description, DescriptionError, IdFile, Ids, Server, filled,
                                       parse)                                # under test
from ade.model.cli_models import Models                                      # two of its tables
from ade.model.cli_sessions import Sessions

WHOLE = """
name = "madeup"
label = "Made up"
program = "madeup-cli"
versions = ["1.2.3", "1.3.0"]
history = true
waits = true
marks = ["MADEUP_SESSION", "_MADEUP2"]
title = "{name} | {folder}"
sign = "M3 11V3l4 5 4-5v8"

[lines]
start = ["--session", "{id}"]
prompt = ["--session", "{id}", "--prompt={prompt}"]
resume = ["resume", "{id}"]
overview = ["all"]
interrupt = ["\\u001b", "\\u0003"]
end_commands = "/stop-all"
worktree = ["--in", "worktree"]

[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"

[id]
from = "ours"
shape = "mu_{hex:4}-{hex:6}"
told = "mu_{word:12}"

[models]
list = ["models", "--json"]
model = ["-m", "{model}"]
effort = ["--effort={effort}"]
read = "json"
at = "data.models"
id = "slug"
name = "title"
efforts = "levels.effort"
only = { shown = true, "for.whom" = "all" }

[account]
variable = "MADEUP_HOME"
login = ["login"]
status = ["login", "status"]
"""                                                                          # every key there is
SMALL = """
name = "small"
label = "Small"
program = "small"
versions = []

[lines]
start = []
"""                                                                          # the least a file can say
LISTS = """
name = "lists"
label = "Lists"
program = "lists"
versions = []
waits = true
marks = ["LISTS_SESSION"]

[lines]
overview = ["all"]

[sessions]
list = ["sessions", "--json"]
attach = ["attach", "{id}"]
start = ["start"]
prompt = ["start", "--", "{prompt}"]
stop = ["stop", "{id}"]
delete = ["delete", "{id}"]
output = ["output", "{id}"]
at = "data.sessions"
id = "key"
state = "status.is"
reason = "status.why"
name = "title"
folder = "where"
started = "begun"
updated = "changed"
process = "pid"
states = { running = "working", "needs input" = "question", true = "idle" }
reasons = { approval = "permission" }

[models]
list = ["models"]
read = "lines"
model = ["{model}"]

[account]
login = ["login"]
"""                                                                          # one that lists its sessions, with every
#                                                                              key of that table


def changed(key: str, value: "str | None", text: str = WHOLE) -> str:
    """`text` with the line of `key` (`lines.resume`; a top one: `label`) set to `value`; None: the line left out; a key
    that is not there is added to its table."""
    table, _, name = key.rpartition(".")                                     # its table, itself
    head, line = f"[{table}]\n" if table else "", "" if value is None else f"{name} = {value}\n"  # what to write
    start = text.index(head) + len(head)                                     # where its table's keys start
    end = text.find("\n[", start) + 1 or len(text)                           # and where they end
    part, found = re.subn(rf"(?m)^{re.escape(name)} = .*\n", lambda _: line, text[start:end])  # the line replaced
    assert found or value is not None, key                                   # nothing to leave out: a slip in the table
    return text[:start] + (part if found else line + part) + text[end:]      # replaced, or added


def refused(text: str, stem: str = "madeup") -> DescriptionError:
    """The error that `text` raises."""
    with pytest.raises(DescriptionError) as caught:                          # never taken in part
        parse(text, stem)
    return caught.value


def test_a_whole_file():
    """Every key read into its own place."""
    # Catches: two lines swapped, a key that is read and dropped.
    assert parse(WHOLE, "madeup") == Description(
        name="madeup", label="Made up", program="madeup-cli", versions=("1.2.3", "1.3.0"), start=("--session", "{id}"),
        prompt=("--session", "{id}", "--prompt={prompt}"), resume=("resume", "{id}"), overview=("all",),
        interrupt=("\x1b", "\x03"), end_commands="/stop-all", worktree=("--in", "worktree"),
        server=Server(("server", "start"), ("server", "status"), "is running"), ids=Ids("ours", "mu_{hex:4}-{hex:6}", (), "mu_{word:12}"),
        account=Account("MADEUP_HOME", ("login",), ("login", "status")), history=True, waits=True,
        models=Models(("models", "--json"), ("-m", "{model}"), ("--effort={effort}",), "json", "data.models", "slug",
                      "title", "levels.effort", (("shown", "true"), ("for.whom", "all"))),
        marks=("MADEUP_SESSION", "_MADEUP2"), title="{name} | {folder}", sign="M3 11V3l4 5 4-5v8")


def test_the_smallest_file():
    """What a CLI does not have is None, never a guess: no first prompt, nothing to resume, no server, no sign-in."""
    # Catches: a default line, that would be run on a CLI which has no such thing.
    assert parse(SMALL, "small") == Description("small", "Small", "small", (), ())
    small = parse(SMALL, "small")                                            # its parts, by name
    assert (small.prompt, small.resume, small.overview, small.server, small.account.login) == (None,) * 5
    assert small.ids.source == "none" and not small.history                  # no id, no lines above the screen
    assert small.waits is False                                              # not said is not promised
    assert small.title is None and small.name_in("OC | a name") == ""        # nothing is read in its window title
    assert small.models is None                                              # none is offered, none is asked for
    assert small.interrupt == () and small.end_commands is None              # nothing is ever typed in its terminal
    assert small.worktree == ()                                              # it makes none, so none is offered
    assert small.sign is None                                                # a letter stands for it, given by the app
    plain = parse(SMALL + '[models]\nlist = ["models"]\nread = "lines"\nmodel = ["{model}"]\n', "small")
    assert plain.models == Models(("models",), ("{model}",))                 # the least that can be said of them


def test_a_cli_that_lists_its_sessions():
    """Every key of the table in its own place; the app starts none of them by itself, so there is no line for it."""
    # Catches: two lines swapped (a delete that stops), a key of the answer that is read and dropped.
    described = parse(LISTS, "lists")
    assert described.sessions == Sessions(
        listed=("sessions", "--json"), attach=("attach", "{id}"), start=("start",), prompt=("start", "--", "{prompt}"),
        stop=("stop", "{id}"), delete=("delete", "{id}"), output=("output", "{id}"), at="data.sessions", id="key",
        state="status.is", reason="status.why", name="title", folder="where", started="begun", updated="changed",
        process="pid", states=(("running", "working"), ("needs input", "question"), ("true", "idle")),
        reasons=(("approval", "permission"),))
    assert (described.start, described.prompt, described.resume, described.server) == ((), None, None, None)
    assert described.overview == ("all",) and described.waits and described.marks == ("LISTS_SESSION",)
    assert parse(SMALL, "small").sessions is None                            # not said: its terminals are kept


def test_the_least_that_can_be_said_of_a_list():
    """Two lines and three keys; with them the file needs no `[lines]`."""
    # Catches: a table that nobody can fill, a line of no use asked for beside it.
    text = SMALL.partition("[lines]")[0] + '[sessions]\nlist = ["ls"]\nattach = ["{id}"]\n' \
        + 'id = "id"\nstate = "state"\nfolder = "folder"\n'
    assert parse(text, "small").sessions == Sessions(("ls",), ("{id}",), "id", "state", "folder")
    assert refused(SMALL.partition("[lines]")[0], "small").key == "lines"    # with neither of the two


@pytest.mark.parametrize("key, value", [
    ("title", '"{name}"'), ("history", "false"), ("lines.start", "[]"), ("lines.prompt", '["{prompt}"]'),
    ("lines.resume", '["{id}"]'), ("lines.interrupt", '["\\u001b"]'), ("lines.end_commands", '"/stop"'),
    ("lines.worktree", '["-w"]'), ("id", '{ from = "none" }'),
    ("server", '{ start = ["a"], check = ["b"], running = "c" }'),
])
def test_what_would_do_nothing_beside_a_list_is_refused(key, value):
    """The table says how a session is started, opened and named: another way would never be used."""
    # Catches: a person who changes `lines.start` for an hour and sees no difference.
    error = refused(changed(key, value, LISTS), "lists")
    assert (error.key, error.why) == (key, BESIDE), str(error)


@pytest.mark.parametrize("key, value, said", [
    ("sessions.list", '"sessions"', "is not a list of texts"), ("sessions.list", '["{id}"]', "has no meaning there"),
    ("sessions.attach", '["attach"]', "holds {id} 0 times"), ("sessions.start", '["{prompt}"]', "no meaning there"),
    ("sessions.prompt", '["start"]', "holds {prompt} 0 times"), ("sessions.stop", '["stop", "-a"]', "{id} 0 times"),
    ("sessions.delete", '["rm"]', "holds {id} 0 times"), ("sessions.output", '["logs"]', "holds {id} 0 times"),
    ("sessions.id", '"a..b"', "a key, or several"), ("sessions.at", '""', "a key, or several"),
    ("sessions.states", '"idle"', "is not a table"), ("sessions.reasons", '{ "" = "permission" }', "an empty text"),
    ("sessions.resume", '["{id}"]', "is not a key of this file"),            # to attach is to take it up
])
def test_a_wrong_value_beside_a_list_is_named(key, value, said):
    """As in every other table."""
    # Catches: a line without the session it is for, which would stop, or delete, whatever the CLI takes for it.
    error = refused(changed(key, value, LISTS), "lists")
    assert error.key == key and said in error.why, str(error)


@pytest.mark.parametrize("key, value, wrong, said", [
    ("sessions.states", '{ running = "busy" }', "running", "one of working, blocked, permission, question, auth, done"),
    ("sessions.states", '{ running = 1 }', "running", "is not one of"),
    ("sessions.reasons", '{ why = "blocked" }', "why", "is not one of permission, question, auth"),
])
def test_a_word_that_is_none_of_ours_is_named(key, value, wrong, said):
    """The CLI's word with the ones it can stand for."""
    # Catches: every session of that state left out of the list, each time it is read.
    error = refused(changed(key, value, LISTS), "lists")
    assert error.key == f"{key}.{wrong}" and said in error.why, str(error)


def test_reasons_need_the_key_that_gives_them():
    """Words for what one waits for, and nothing that says which it is."""
    # Catches: a table that is read by nobody.
    error = refused(changed("sessions.reason", None, LISTS), "lists")
    assert error.key == "sessions.reasons" and "needs `reason`" in error.why, str(error)


@pytest.mark.parametrize("key", ["list", "attach", "id", "state", "folder"])
def test_a_missing_key_of_a_list_is_named(key):
    """The five that nothing stands in for."""
    # Catches: a list without the one key that says which session is which.
    error = refused(changed(f"sessions.{key}", None, LISTS), "lists")
    assert (error.key, error.why) == (f"sessions.{key}", "is missing")


@pytest.mark.parametrize("key", ["name", "label", "program", "versions", "lines.start", "server.start", "server.check",
                                 "server.running", "id.from", "id.shape", "models.list", "models.model", "models.read",
                                 "models.id", "models.effort"])
def test_a_missing_key_is_named(key):
    """A key that is needed, left out: refused by its whole name."""
    # Catches: a file with a hole taken as it is, a message that names no line to look at.
    error = refused(changed(key, None))                                      # that line left out
    assert (error.key, error.why, str(error)) == (key, "is missing", f"{key}: is missing")


@pytest.mark.parametrize("key, value, said", [
    ("name", '"Made up"', "small letters"), ("name", '"../madeup"', "small letters"), ("name", "7", "small letters"),
    ("label", '""', "is not a name"), ("label", '"two\\nlines"', "is not a name"),
    ("label", f'"{"x" * 41}"', "is not a name"),                             # longer than a row has room for
    ("label", '"turned \\u202e round"', "is not a name"),                    # the text after it would read backwards
    ("program", '"/usr/bin/madeup"', "never a path"), ("program", '"madeup --yes"', "never a path"),
    ("program", '"--help"', "never a path"), ("program", '["madeup"]', "never a path"),
    ("versions", '"1.2.3"', "is not a list of texts"), ("history", '"yes"', "is neither true nor false"),
    ("waits", '"always"', "is neither true nor false"), ("history", "1", "is neither true nor false"),
    ("marks", '["A=B"]', "variables' names"),
    ("sign", '"◆"', "SVG path data alone"), ("sign", '""', "SVG path data alone"),  # a character is no drawing
    ("sign", '"<svg><path d=\'M4 12h16\'/></svg>"', "SVG path data alone"),  # nor is a whole picture
    ("sign", '"M4 12h16\\" onload=\\"x"', "SVG path data alone"), ("sign", '["M4 12h16"]', "SVG path data alone"),
    ("sign", f'"M4 12{"h1" * 498}"', "1000 characters at most"),             # one more than that
    ("place", '"1"', "a whole number"), ("place", "0", "a whole number"), ("place", "true", "a whole number"),
    ("lines.start", '"--session {id}"', "is not a list of texts"),           # one text: a line for a shell
    ("lines.start", '["--session", 3]', "is not a list of texts"),
    ("lines.start", '["{id}", ""]', "holds an empty text"),
    ("lines.start", '["{id}", "a\\u0000b"]', "a control character"),
    ("lines.start", '["{id}", "a\\u001bb"]', "a control character"),
    ("lines.start", '["--new"]', "holds {id} 0 times"), ("lines.start", '["{id}", "{id}"]', "holds {id} 2 times"),
    ("lines.start", '["{id}", "{prompt}"]', "holds {prompt}, which has no meaning there"),
    ("lines.prompt", '["{id}"]', "holds {prompt} 0 times"),
    ("lines.prompt", '["{id}", "{promt}"]', "holds {prompt} 0 times"),       # a slip in a place's name
    ("lines.resume", '["{id}", "{folder}"]', "holds {folder}, which has no meaning there"),
    ("lines.overview", '["{id}"]', "holds {id}, which has no meaning there"),
    ("lines.interrupt", '"\\u001b"', "is not a list of 1 to 4 control keys"),  # one text
    ("lines.interrupt", '[]', "control keys"), ("lines.interrupt", '["\\u001b", 3]', "control keys"),
    ("lines.interrupt", '["\\u001b\\u001b"]', "control keys"),               # two at once: another key to some
    ("lines.interrupt", f'[{", ".join(['"\\u001b"'] * 5)}]', "control keys"),
    ("lines.interrupt", '["y"]', "control keys"), ("lines.interrupt", '["1"]', "control keys"),  # each can say «yes»
    ("lines.interrupt", '["\\r"]', "Enter is none"), ("lines.interrupt", '["\\n"]', "Enter is none"),
    ("lines.interrupt", '["\\t"]', "control keys"), ("lines.interrupt", '["\\u001b[A"]', "control keys"),
    ("lines.end_commands", '"stop it all"', "a command of the CLI"),         # words for its model
    ("lines.end_commands", '"/stop\\r"', "a command of the CLI"), ("lines.end_commands", '["/stop"]', "a command of"),
    ("server.check", '["{id}"]', "has no meaning there"), ("server.running", '""', "holds an empty text"),
    ("server.running", "true", "is not a text"), ("id.from", '"guess"', "one of ours, report, list, none"),
    ("id.shape", '"madeup"', "at least one {hex:n}"), ("id.shape", '"--{hex:8}"', "at least one {hex:n}"),
    ("id.shape", '"a b{hex:8}"', "at least one {hex:n}"), ("id.shape", '"{hex:0}"', "at least one {hex:n}"),
    ("id.shape", '"mu_{word:8}"', "at least one {hex:n}"),                   # one of ours is made of digits
    ("id.told", '"mu"', "{hex:n} or {word:n}"), ("title", '"a title"', "is not a form as"),
    ("title", '"{folder} | {name}"', "is not a form as"), ("title", '"{name}{folder}"', "is not a form as"),
    ("account.variable", '"MADEUP HOME"', "a variable's name"), ("account.login", '"login"', "is not a list of texts"),
    ("models.list", '"models"', "is not a list of texts"), ("models.model", '["-m"]', "holds {model} 0 times"),
    ("models.effort", '["{model}"]', "holds {effort} 0 times"),
    ("models.read", '"xml"', "one of lines, json"), ("models.id", '"a..b"', "a key, or several"),
    ("models.at", '"a b"', "a key, or several"), ("models.only", '"shown"', "is not a table"),
    ("models.only", '{ shown = 1 }', "is not a text"), ("models.only", '{ "a b" = "x" }', "a table of keys"),
])
def test_a_wrong_value_is_named(key, value, said):
    """A value of another type or form: refused by the key's whole name, with what it should be."""
    # Catches: a path or a shell's text run as a program, a place that is never filled or filled twice, a name that a
    # row would draw with control characters in it.
    text = changed(key, value)                                               # that one value
    tomllib.loads(text)                                                      # it is TOML: another refusal is meant
    error = refused(text)
    assert error.key == key and said in error.why, str(error)


@pytest.mark.parametrize("key", ["resum", "lines.resum", "server.stop", "id.list", "account.log_out", "sign_line"])
def test_an_unknown_key_is_named(key):
    """A slip in a key's name is said, never passed over: the person would wait for a line that is never run."""
    # Catches: `resum = […]` read as «this CLI cannot resume».
    error = refused(changed(key, '["x"]'))                                   # one key too many
    assert (error.key, error.why) == (key, "is not a key of this file")


def test_a_sign_is_the_text_of_its_path_and_none_is_an_answer():
    """The drawing as the file has it; a file without one is read all the same."""
    # Catches: a file refused for want of a drawing, a drawing changed on its way.
    assert parse(SMALL.replace("versions = []", 'versions = []\nsign = "M4 12h6"'), "small").sign == "M4 12h6"
    assert parse(SMALL, "small").sign is None                                # a letter stands for it then


def test_a_table_that_is_no_table():
    """`server = "…"` in place of the table."""
    # Catches: an exception of the reader's own, that names no key.
    assert refused(SMALL.replace("versions = []", 'versions = []\nserver = "on"'), "small").key == "server"


@pytest.mark.parametrize("text", ["name = ", "= 3", "name = 'a'\nname = 'b'", "\x00", "a = " + "[" * 5000])
def test_a_file_that_is_no_toml(text):
    """Refused as a whole, no key to name."""
    # Catches: a broken file that stops the start of the app, a deeply nested one that ends it.
    error = refused(text)
    assert error.key == "" and str(error).startswith("not TOML: ")


def test_the_name_is_the_files_own():
    """A description under another file's name is refused: two files could claim one name."""
    # Catches: a copy of a file, renamed and not edited, that takes the place of the first.
    error = refused(WHOLE, "other")
    assert error.key == "name" and "the file is other.toml" in error.why


def test_a_resume_line_needs_an_id():
    """A line with `{id}` in a file that never says where an id comes from."""
    # Catches: a session offered for resuming, that no line could ever name.
    error = refused(SMALL + 'resume = ["{id}"]\n', "small")
    assert error.key == "lines.resume" and "[id]" in error.why


def test_what_ends_the_commands_goes_with_what_ends_a_turn():
    """It is typed once the turn has ended, in a new terminal of the session: both have to be there."""
    # Catches: a command that the file promises and nobody ever types.
    for key in ("interrupt", "resume"):
        error = refused(changed(f"lines.{key}", None))
        assert (error.key, error.why) == ("lines.end_commands", "needs `interrupt` and `resume` beside it")


def test_a_listed_id_needs_its_line_and_its_shape():
    """`from = "list"`: the line that prints the sessions, and the shape to know an id by."""
    # Catches: every word of a listing taken for an id.
    text = SMALL + '\n[id]\nfrom = "list"\n'                                 # neither
    assert refused(text, "small").key == "id.shape"
    assert refused(text + 'shape = "{hex:8}"\n', "small").key == "id.list"
    assert parse(text + 'shape = "{hex:8}"\nlist = ["ls"]\n', "small").ids == Ids("list", "{hex:8}", ("ls",))


def test_a_list_that_is_one_answer_says_where_an_id_and_its_title_stand():
    """`id` and `name` together, `at` only beside them, and for no other way to an id."""
    # Catches: a list in JSON taken for lines, in which no id is ever found, and nobody is told why.
    text = SMALL + '\n[id]\nfrom = "list"\nshape = "{hex:4}"\nlist = ["ls"]\n'
    ids = parse(text + 'at = "all.of"\nid = "key"\nname = "said.now"\n', "small").ids
    assert (ids.at, ids.key, ids.name) == ("all.of", "key", "said.now")
    assert ids.titles('{"all": {"of": [{"key": "00aa", "said": {"now": "One  two"}}, {"key": "00bb"}, {"key": "--last"},'
                      ' 7]}}') == {"00aa": "One  two", "00bb": ""}
    assert ids.titles("00aa  One") == ids.titles("") == ids.titles('{"all": 3}') == {}
    assert refused(text + 'id = "key"\n', "small").key == "id.name"
    assert refused(text + 'at = "all"\n', "small").key == "id.at"
    assert refused(SMALL + '\n[id]\nfrom = "report"\nid = "key"\nname = "said"\n', "small").key == "id.id"


def test_the_systems_it_runs_on():
    """All of them, unless the file names some."""
    # Catches: a slip in a system's name that hides the CLI everywhere.
    assert parse(SMALL, "small").systems == ("linux", "macos", "windows")
    assert parse('systems = ["macos"]\n' + SMALL, "small").systems == ("macos",)
    for wrong in ('["win32"]', "[]", '"linux"', "[1]"):
        assert refused(f"systems = {wrong}\n" + SMALL, "small").key == "systems"


KEEPS = SMALL + """
[id]
from = "report"
[id.file]
path = "index/sessions.jsonl"
id = "id"
name = "thread_name"
[account]
folder = ".small"
"""


def test_a_file_of_the_clis_own_beside_what_it_tells():
    """Read whole; the account's folder is the one its variable names, or else the usual one in the person's home."""
    # Catches: a second account whose sessions are looked for among those of the first.
    small = parse(KEEPS, "small")
    assert small.ids == Ids("report", file=IdFile("index/sessions.jsonl", "id", "thread_name"))
    assert small.account.place({"SMALL_HOME": "/other"}, "/home/one") == "/home/one/.small"
    both = parse(KEEPS + 'variable = "SMALL_HOME"\n', "small").account
    assert both.place({"SMALL_HOME": "/other"}, "/home/one") == "/other"
    assert both.place({"SMALL_HOME": ""}, "/home/one") == both.place({}, "/home/one") == "/home/one/.small"
    assert Account("SMALL_HOME").place({}, "/home/one") is None and Account().place({}, "/home/one") is None


@pytest.mark.parametrize("old, new, key, said", [
    ("index/sessions.jsonl", "/etc/sessions.jsonl", "id.file.path", "below the account's folder"),
    ("index/sessions.jsonl", "../sessions.jsonl", "id.file.path", "below"),
    ("index/sessions.jsonl", "a/../b.jsonl", "id.file.path", "below"),
    ("index/sessions.jsonl", "C:/b.jsonl", "id.file.path", "below"),
    ("index/sessions.jsonl", "a\\\\b.jsonl", "id.file.path", "below"),
    ("index/sessions.jsonl", "auth.json", "id.file.path", "`….jsonl`"),      # where a CLI may keep who is signed in
    ("index/sessions.jsonl", ".jsonl", "id.file.path", "`….jsonl`"),
    ('"thread_name"', '"a.b"', "id.file.name", "one key"),
    ('name = "thread_name"\n', "", "id.file.name", "is missing"),
    ('name = "thread_name"\n', 'name = "n"\nat = "x"\n', "id.file.at", "is not a key of this file"),
    ('from = "report"', 'from = "none"', "id.file", "is not a key of this file"),
    ('from = "report"', 'from = "report"\nfolders = "--home"', "id.folders", "is not a list of texts"),
    ('from = "report"', 'from = "ours"\nshape = "{hex:8}"', "id.file", "is not a key of this file"),
    (".small", "/home/one/.small", "account.folder", "below the person's home"),
    (".small", "..", "account.folder", "below the person's home"), (".small", "a/...", "account.folder", "below"),
    ('folder = ".small"\n', "", "account.folder", "is missing: the file that [id.file] names"),
])
def test_a_file_lies_below_the_accounts_folder_and_nowhere_else(old, new, key, said):
    """No way out of it, nothing but a file of lines, each key given; and only beside what the program tells."""
    # Catches: a description that has the app read somebody's login, or a file anywhere on the computer.
    assert KEEPS.count(old) == 1
    error = refused(KEEPS.replace(old, new), "small")
    assert error.key == key and said in error.why, str(error)


# Filling a line

def test_what_is_said_of_the_models_goes_together():
    """An effort can be given only where the answer names some, and a list for people has no keys."""
    # Catches: a choice of efforts with nothing to choose from, a key of a JSON answer that is read by nobody.
    error = refused(changed("models.efforts", None))
    assert error.key == "models.effort" and "needs `efforts`" in error.why, str(error)
    for key in ("at", "id", "name", "efforts", "only"):                      # each alone, beside a list of lines
        text = SMALL + f'[models]\nlist = ["models"]\nread = "lines"\nmodel = ["{{model}}"]\n{key} = "x"\n'
        assert refused(text, "small").key == f"models.{key}"


def test_a_prompt_is_one_argument_whatever_it_holds():
    """Blanks, quotes, line feeds, `$()`, a dash first, the other place's name: one argument, as typed."""
    # Catches: a prompt split at its blanks, run by a shell, or changed on the way.
    prompt = "-x {id} {prompt} \"it's\" $(touch /tmp/x) `y`\n; second line"
    line = parse(WHOLE, "madeup").prompt                                     # `--session {id} --prompt={prompt}`
    assert filled(line, prompt=prompt, id="mu_1") == ("--session", "mu_1", "--prompt=" + prompt)


def test_other_braces_stay():
    """An argument with braces that are no place is passed as it is written."""
    # Catches: a setting in JSON on a line, broken by the filling.
    assert filled(("-c", '{"a": 1}', "{x}", "{}"), prompt="p", id="i") == ("-c", '{"a": 1}', "{x}", "{}")


@pytest.mark.parametrize("given", [{"prompt": "a\0b"}, {"id": "a\0b"}])
def test_a_nul_is_refused(given):
    """No argument can carry one: refused before anything starts."""
    # Catches: an error of the system in the middle of a start, or a prompt cut short.
    with pytest.raises(ValueError):
        filled(("{prompt}", "{id}"), **given)


# Ids

def test_an_id_of_ours_is_made_of_the_digits_given():
    """Each digit used once, in order; the result fits its own shape."""
    # Catches: the same digits in both groups, that would make ids alike.
    ids = Ids("ours", "mu_{hex:4}-{hex:6}")
    assert ids.digits == 10 and ids.made("0123456789") == "mu_0123-456789"
    assert ids.fits(ids.made("0123456789"))                                  # what is made can be resumed


@pytest.mark.parametrize("shape, text, fits", [
    ("ses_{hex:4}", "ses_00ff", True), ("ses_{hex:4}", "ses_00FF", False), ("ses_{hex:4}", "ses_00ff0", False),
    ("ses_{hex:4}", "ses_00ff\n", False), ("ses_{hex:4}", "xses_00ff", False), ("a.b{hex:1}", "axb1", False),
    (None, "0b8c-x_y.z", True), (None, "--yes", False), (None, "-", False), (None, "", False), (None, "a b", False),
    (None, "a/../b", False), (None, "a" * 128, True), (None, "a" * 129, False), (None, "à", False),
])
def test_what_can_be_an_id(shape, text, fits):
    """An id a program says of itself is a claim: without the shape, or a plain word, it never stands in a line."""
    # Catches: an option (`--yolo`), a path or a second line taken from a terminal's output into a command line.
    assert Ids("report", shape).fits(text) is fits


def test_the_ids_a_cli_makes_itself_have_a_shape_of_their_own():
    """Both can be resumed, and nothing else; ours is still made of the first."""
    # Catches: a session the person went on to inside its terminal, refused for not being one of ours.
    ids = Ids("ours", "s_{hex:4}", (), "s_{word:6}")
    assert [ids.fits(one) for one in ("s_00ff", "s_d6QMab", "s_00FF", "s_d6QMa-", "s_d6QMabc")] == [
        True, True, False, False, False]
    assert ids.made("0a1b") == "s_0a1b" and ids.digits == 4


def test_the_titles_of_a_listing():
    """Each id that stands in a column of its own, with the last column of its line; the first line of an id counts."""
    # Catches: a session taken for another because a longer id, or a title, holds its digits.
    ids = Ids("list", "{hex:4}-{hex:2}", ("ls",))
    printed = ("Saved: 3\n\nID       SIZE    STATUS  TITLE\n00aa-11  1.0 KB  idle    About 00aa-11 and more\n"
               "ffff-22\tx\nbbbb-333  no\nz00aa-44  no\n00AA-66  no\n  cccc-55  \n00aa-11  again\n00aa-77  00aa-88  two")
    assert ids.titles(printed) == {"00aa-11": "About 00aa-11 and more", "ffff-22": "x", "cccc-55": ""}
    assert ids.titles("") == {} and Ids("report").titles("abc  a title") == {}  # an empty listing; no shape to look for


@pytest.mark.parametrize("form, title, name", [
    ("{name} | {folder}", "\u2839 Fix the bill | shop", "Fix the bill"),     # its sign turns while it works
    ("{name} | {folder}", "[ ! ] Action Required | Fix the bill | shop", "Fix the bill"),
    ("{name} | {folder}", "Fix the bill | shop", "Fix the bill"), ("{name} | {folder}", "shop", ""),
    ("{name} | {folder}", "- a dash is a sign too | shop", "a dash is a sign too"), ("{name} | {folder}", "", ""),
    ("OC | {name}", "OC | Fix | the bill", "Fix | the bill"), ("OC | {name}", "OpenCode", ""),
    ("{name}", "whole", "whole"), ("{name}", "(not) a sign", "(not) a sign"),
    ("P - {name} - {folder}", "P - shop", ""), ("P - {name} - {folder}", "P - Fix - the bill - shop", "Fix - the bill"),
])
def test_a_name_in_a_window_title(form, title, name):
    """The part the form names, without what a CLI puts before it; a title of another form holds no name."""
    # Catches: a row called by its folder, by the CLI, or by a notice, or whose name turns ten times a second.
    assert parse(changed("title", f'"{form}"'), "madeup").name_in(title) == name


@pytest.mark.parametrize("title, name", [
    ("P - shop - old", ""), ("P - Mend it - shop - old", "Mend it"), ("P - a - b - shop - old", "a - b"),
    ("P - another", ""), ("P", "")])
def test_a_folder_that_holds_the_signs_of_the_form(title, name):
    """The folder's own name, where it is known, is no part of the session's."""
    # Catches: every session of a folder «shop - old» called «shop».
    assert parse(changed("title", '"P - {name} - {folder}"'), "madeup").name_in(title, "shop - old") == name


INSTALL = '\n[install]\npage = "https://madeup.example/a/install#mac"\nunix = "curl -fsSL https://madeup.example/i.sh | sh"\n'


def test_how_a_person_gets_it():
    """The page, and the line of each system that has one; a file without the table says nothing."""
    # Catches: a line given to a system it is not for.
    by = parse(WHOLE + INSTALL, "madeup").install
    assert (by.page, by.for_system("linux"), by.for_system("macos"), by.for_system("windows")) == (
        "https://madeup.example/a/install#mac", *["curl -fsSL https://madeup.example/i.sh | sh"] * 2, None)
    assert parse(WHOLE, "madeup").install is None


@pytest.mark.parametrize("old, new, key", [
    ("https://", "http://", "install.page"), ("https://", "https://user:word@", "install.page"),  # not safe to open
    ("install#mac", "install?for=you", "install.page"), ("page = ", "pages = ", "install.page"),
    ("| sh", "| sh\\nrm x", "install.unix"), ("curl ", "c\u0443rl ", "install.unix"), ("curl", "curl " + "x" * 300, "install.unix"),
    ("unix = ", "linux = ", "install.linux"),
])
def test_a_line_that_a_person_could_misread_is_refused(old, new, key):
    # Catches: a second command behind a line's end, a letter of another alphabet, a page that hides where it leads.
    with pytest.raises(DescriptionError) as caught:
        parse(WHOLE + INSTALL.replace(old, new, 1), "madeup")
    assert caught.value.key == key
