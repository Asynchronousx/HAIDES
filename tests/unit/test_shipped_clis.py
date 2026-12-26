"""The files of `ade/clis/`: each parses, and each of its lines is the one that was run on the real program. The lines
are written out here a second time, so that a change of a file is a change of this table too, made after running it.
"""
import json                                                                  # what a request carries
import re                                                                    # where a drawing's lines begin
from itertools import combinations                                           # any two of the signs
from pathlib import Path                                                     # the files

import pytest                                                                # one case per CLI

from ade.adapters.claude import source as claude                             # Claude Code's own words, and its sign
from ade.model.cli_cells import cells_of                                     # a sign as it is seen
from ade.model.cli_description import filled, parse                          # what a file says
from ade.model.held.ids import named, reported                               # a CLI's own list of its sessions; its way back

FOLDER = Path(__file__).resolve().parents[2] / "ade" / "clis"                # beside the code
UUID = "01a2b3c4-0001-7000-8000-00000000000a"                                # an id of each shape, made up
SES = "ses_0123456789abcdef01234567"
RUN = {                                                                      # name → what was run, `P` for the prompt
    "agy": {"id": UUID, "start": "--server", "prompt": "--server --prompt-interactive P",
            "resume": f"--server --conversation {UUID}", "overview": "agentview --needs-you",
            "server": "server start", "check": "server status", "login": "login", "status": "login --status",
            "models": "models", "model": "--model M"},
    "codex": {"id": UUID, "start": "", "prompt": "-- P", "resume": f"resume {UUID}", "overview": "agents",
              "server": "app-server daemon start", "check": "app-server daemon version", "login": "login",
              "status": "login status", "models": "debug models", "model": "--model M"},
    "opencode": {"id": SES, "start": f"--session {SES}", "prompt": f"--session {SES} --prompt=P",
                 "resume": f"--session {SES}", "overview": None, "server": "service start", "check": "service status",
                 "login": "auth login", "status": None, "models": "models --standalone", "model": ""},
    "pi": {"id": UUID, "start": "", "prompt": "--  P", "resume": f"--session {UUID}", "overview": None, "server": None,
           "check": None, "login": "", "status": None, "models": "--list-models",
           "model": "--model M"},                                            # the blank is the prompt's
    "dcode": {"id": UUID, "start": "", "prompt": "--message=P", "resume": f"--resume={UUID}", "overview": None,
              "server": None, "check": None, "login": "", "status": None, "models": "", "model": "--model M"},
}
CHECKS = {                                                                   # name → (printed when it runs, when not)
    "agy": ("Status: running\nPID: 11\n", "Status: inactive\n"),
    "codex": ('{"status":"running","pid":11}\n', "Error: the app-server daemon is not running\n"),
    "opencode": ("http://127.0.0.1:49374\n", "stopped\n"),
}


def described(name: str):
    """The description of `name`, as the app reads it."""
    return parse((FOLDER / f"{name}.toml").read_text(encoding="utf-8"), name)  # refused: the test fails with the key


def test_these_and_no_others():
    """One file for each CLI that was run for real, and nothing else in the folder."""
    # Catches: a file added for a program nobody has run.
    assert sorted(path.name for path in FOLDER.iterdir()) == [f"{name}.toml" for name in sorted(RUN)]
    assert all(described(name).versions for name in RUN)                     # each says which versions


@pytest.mark.parametrize("name", sorted(RUN))
def test_each_line_is_the_one_that_was_run(name):
    """Every line, filled, against the words that were run; None: the program has no such line."""
    # Catches: a slip in a line that no other test runs, such as a session started outside its server.
    cli, run = described(name), RUN[name]                                    # the file, the table
    lines = {"start": cli.start, "prompt": cli.prompt, "resume": cli.resume, "overview": cli.overview,
             "server": cli.server and cli.server.start, "check": cli.server and cli.server.check, "login": cli.account.login,
             "status": cli.account.status, "models": cli.models and cli.models.listed,
             "model": cli.models and cli.models.words((), "M", None)}        # each by the table's name
    said = {what: None if line is None else " ".join(filled(line, "P", run["id"])) for what, line in lines.items()}
    assert said == {what: words for what, words in run.items() if what != "id"}


def test_those_that_open_no_session_without_their_server_say_so():
    # Catches: a server that HAIDES does not start on Windows though its CLI opens nothing without it, as `agy --server`.
    assert {name for name in RUN if (own := described(name).server) and own.needed} == {"agy", "opencode"}


def test_each_has_a_sign_of_its_own_on_the_one_grid():
    """No two alike, Claude Code's among them, which no file gives. The drawings themselves stand in one place each."""
    # Catches: a CLI added without a sign, two of ours under one, a drawing made for another grid than 14 by 14.
    signs = {name: described(name).sign for name in RUN} | {"claude": claude.SIGN}
    assert None not in signs.values() and len(set(signs.values())) == len(signs)
    for name, path in signs.items():
        at = [float(n) for one in re.findall(r"M([\d.]+)[ ,]([\d.]+)", path) for n in one]  # where each line begins
        assert at and min(at) >= 2 and 7 <= max(at) <= 12, (name, at)        # inside, and not all of it in a corner


def test_at_the_smallest_size_each_is_told_from_the_others():
    """Twelve cells a side, as beside the names of the accounts: of any two of them a third of the cells differ."""
    # Catches: a sign drawn so that in cells it is another one's: braces that become a ring, an arch.
    small = {name: [int(row, 16) for row in cells_of(sign).split(" ")[-1].split(",")]
             for name, sign in ({name: described(name).sign for name in RUN} | {"claude": claude.SIGN}).items()}
    for one, other in combinations(small, 2):
        apart = sum((a ^ b).bit_count() for a, b in zip(small[one], small[other], strict=True))
        assert len(small[one]) == 12 and apart >= 48, (one, other, apart)


def test_what_ends_a_turn_is_what_was_pressed():
    """The keys that ended a turn of the real programs, each press by itself, and the one command that ended what a
    turn cut short had left running."""
    # Catches: a stop that says «stopped» of a session that goes on; two presses made one, which one of them ignores.
    ends = {name: (described(name).interrupt, described(name).end_commands) for name in RUN}
    escape = "\x1b"
    assert ends == {"agy": ((escape,), None), "codex": ((escape,), "/stop"), "opencode": ((escape, escape), None),
                    "pi": ((escape,), None), "dcode": ((escape,), None)}


def test_which_of_them_keep_their_sessions_themselves():
    """Pi and Deep Agents Code have none: a session of theirs ends with its window, and the window says so."""
    # Catches: sessions said to stay that end when the app does.
    assert {name for name in RUN if described(name).server} == set(CHECKS) == set(RUN) - {"pi", "dcode"}


@pytest.mark.parametrize("name", sorted(CHECKS))
def test_the_check_tells_a_running_server_from_a_stopped_one(name):
    """The text looked for stands in what the program prints while its server runs, and in nothing it prints without."""
    # Catches: a stopped server taken for one that runs (two of the three exit 0 both times), and sessions said to stay
    # that end with their window.
    running, stopped = CHECKS[name]                                          # as printed by the real programs
    text = described(name).server.running
    assert text in running and text not in stopped


def test_the_models_in_what_each_one_prints():
    """The form of both answers as the real programs gave them, with other names: those for people, in their order."""
    # Catches: a key of the answer that is called something else there, a model offered that its CLI hides.
    codex = """{"models": [
      {"slug": "m-1", "display_name": "M-1", "visibility": "list", "default_reasoning_level": "medium", "priority": 1,
       "supported_reasoning_levels": [{"effort": "low", "description": "x"}, {"effort": "high", "description": "y"}]},
      {"slug": "m-0", "display_name": "m-0", "visibility": "hide", "supported_reasoning_levels": []},
      {"slug": "m-2", "display_name": "M-2", "visibility": "list", "supported_reasoning_levels": []}]}"""
    agy = "m-one-high\tM One (High)\nm-one-low\tM One (Low)\n"
    said = {"codex": [("m-1", "M-1"), ("m-2", "M-2")],
            "agy": [("m-one-high", "M One (High)"), ("m-one-low", "M One (Low)")]}
    for name, printed in (("codex", codex), ("agy", agy)):
        assert [(one.id, one.name) for one in described(name).models.read(printed)] == said[name]
    assert all(described(name).models.effort is None for name in said)       # neither is asked for an effort


def test_a_model_is_given_and_told_as_it_was_run():
    """Two that print them for people, and the line that makes a session with one, in a folder with a quote."""
    # Catches: a word of a sentence offered as a model; a request that is no JSON, which makes a session with no model.
    pi, opencode = described("pi").models, described("opencode").models
    table = ("provider  model    context  max-out  thinking  images\n"
             "own       m/one    128K     16.4K    yes       no\n"
             "own       m-two    32K      4K       no        no\n")
    assert [(one.id, one.name, len(one.efforts), one.group) for one in pi.read(table)] == [
        ("own/m/one", "m/one", 7, "own"), ("own/m-two", "m-two", 0, "own")]
    assert pi.read("No models available. Use /login to log into a provider.\n") == ()
    one, = opencode.read("own/m/one\n")
    said = {"id": SES, "location": {"directory": '/w/a "b" c'}, "model": {"providerID": "own", "id": "m/one"}}
    for effort in ("", "high"):
        *line, body = opencode.first(one, SES, '/w/a "b" c', effort)
        assert line == ["api", "post", "/api/session", "--data"]
        assert json.loads(body) == {**said, "model": said["model"] | ({"variant": effort} if effort else {})}
    assert opencode.set_by.line("/w/a b&c")[-1] == "/api/config?location[directory]=%2Fw%2Fa%20b%26c"
    answer = [{"info": {"model": {"providerID": "x", "model": "far"}}}, {"info": {}},
              {"info": {"model": {"providerID": "own", "model": "m/one", "variant": "high"}}}]  # the last wins
    near = opencode.set_by.read(json.dumps(answer))
    assert (near.id, near.group, near.efforts) == ("own/m/one", "own", ("high",))
    assert opencode.set_by.read(json.dumps([{"info": {}}])) is None
    near = pi.set_by.read('{"defaultProvider": "own", "defaultModel": "m-two"}', "settings.json")
    assert near.id == "own/m-two" and pi.set_by.read("", "settings.json") is None


def test_which_of_them_say_each_time_that_they_wait():
    """As measured with a question that has choices: two said that they wait, one said that its turn had ended.
    Pi says it of its own dialogs, but not of a question that an extension draws itself; Deep Agents Code of its agent's
    questions, but not of its own first-run screens."""
    # Catches: a file's name typed into a menu of answers, where a digit answers.
    assert [name for name in sorted(RUN) if described(name).waits] == ["agy", "opencode"]


@pytest.mark.parametrize("name", sorted(RUN))
def test_a_session_of_its_own_is_told_by_its_first_mark(name):
    """The variable that tells «the app runs inside one of its sessions» is the CLI's own, with a session in its name, or
    the one that says nothing else (`DEEPAGENTS_CODE=1`)."""
    # Catches: `NO_COLOR` or `PAGER` put first: a setting of the person's own would then be taken from each start.
    first = described(name).marks[0]                                         # it alone decides
    assert first.endswith(("_SESSION_ID", "_CONVERSATION_ID")) or first == "DEEPAGENTS_CODE", first
    assert described(name).account.variable not in described(name).marks     # a person sets that one


def test_deep_agents_code_lists_its_sessions_in_one_answer():
    """`dcode threads list --json` as it printed it, other words in it: one with a name, one that has none yet. And the
    model that its settings name; not offered where its makers do not support it."""
    # Catches: a key of the answer that is called something else there, and no session of it ever opened again.
    dcode = described("dcode")
    one = {"thread_id": UUID, "agent_name": "agent", "updated_at": "2026-12-25T12:04:18.944502+00:00",
           "latest_checkpoint_id": UUID[:-1] + "b", "created_at": "2026-12-25T12:04:18.566958+00:00", "git_branch": None,
           "cwd": "/home/one/shop", "thread_name": "Mend the bill", "message_count": 2}
    other = {**one, "thread_id": UUID[:-1] + "c", "thread_name": None}
    printed = json.dumps({"schema_version": 1, "command": "threads list", "data": [one, other]})
    assert dcode.ids.titles(printed) == {UUID: "Mend the bill", UUID[:-1] + "c": ""}
    assert dcode.ids.titles('{"schema_version": 1, "command": "threads list", "data": []}') == {}
    near = dcode.models.set_by.read('[models]\nrecent = "own:m-2"\ndefault = "own:m-1"\n', "config.toml")
    assert near.id == "own:m-1" and dcode.models.set_by.read('[models]\nrecent = "own:m-2"\n', "config.toml") is None
    assert {name: described(name).systems for name in RUN if len(described(name).systems) < 3} == {
        "dcode": ("linux", "macos")}


def test_pi_tells_its_session_by_the_line_with_the_folders_of_its_account():
    """Each line as Pi reported it: on the usual account, on a second one, and with a folder of its own for sessions."""
    # Catches: a session on a second account that nobody can open again.
    pi = described("pi")
    for before in ((), ("--agent-dir", "/home/one/pi two"), ("--session-dir", "/home/one/kept"),
                   ("--agent-dir", "/home/one/pi-three", "--session-dir", "/home/one/kept")):
        assert reported(pi, ("pi", *before, "--session", UUID)) == UUID, before
    assert reported(pi, ("pi", "--session", UUID, "-t", "read,grep")) is None  # with an option the app would leave out


def test_a_prompt_for_pi_is_never_a_file():
    """A blank stands before it, in the same argument."""
    # Catches: a first prompt «@README.md explain this», for which Pi ends: «File not found».
    assert filled(described("pi").prompt, "@README.md explain this") == ("--", " @README.md explain this")


def test_the_file_that_one_of_them_keeps_of_its_sessions():
    """Codex's, with a line as it writes them; its folder in the person's home. No file of anybody's login is named."""
    # Catches: a key of the line that is called something else there; an app that opens where somebody's login lies.
    codex = described("codex")
    line = f'{{"id":"{UUID}","thread_name":"Mend the bill","updated_at":"2026-12-22T07:55:40.148417744Z"}}\n'
    assert named(codex.ids, line) == {UUID: "Mend the bill"}
    assert codex.account.place({}, "/home/one") == "/home/one/.codex"
    files = {name: described(name).ids.file.path for name in RUN if described(name).ids.file}
    assert files == {"codex": "session_index.jsonl"}
    assert not any(word in path.lower() for path in files.values() for word in ("auth", "credential", "token", "login"))


@pytest.mark.parametrize("name", sorted(RUN))
def test_an_id_of_the_shape_it_uses_is_taken(name):
    """The shape of an id the real program gave, with other digits; the id of another CLI is not."""
    # Catches: a shape that refuses every real id, so that no session could be taken up again.
    ids = described(name).ids
    assert ids.fits(RUN[name]["id"]) and not ids.fits("--last")              # its own, never an option
    assert not ids.fits(SES if RUN[name]["id"] == UUID else UUID)            # the other shape
