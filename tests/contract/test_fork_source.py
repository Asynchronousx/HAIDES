"""Contract of `adapters.claude.fork_source`: a job file's `forkParentSessionId` and its `worktreePath`, read from a
scratch config folder made by the test (never Claude Code's own); every other case gives None or «names none», never an
exception; an id of another shape and a link open nothing (proved with a file such an id or link would reach, and every
touch of the disk kept)."""
import json                                                                  # the files' content
import os                                                                    # a pipe; a link
from pathlib import Path                                                     # the scratch folder; what is touched

import pytest                                                                # parametrised cases

from ade.adapters.claude.fork_source import FIELD, JOB_BYTES, WORKTREE, ForkSource  # under test
from ade.adapters.env import Env                                             # the config folder's one reader
from ade.model.fork import JobFile                                           # what a file read whole says

SHORT = "0000a0f1"                                                           # a made-up short id
PARENT = "00000000-0000-4000-8000-0000000000aa"                              # a made-up parent's `sessionId`


def source(tmp_path: Path) -> ForkSource:
    """The source over a scratch config folder `tmp_path/cfg`."""
    return ForkSource(Env({"CLAUDE_CONFIG_DIR": str(tmp_path / "cfg")}))     # nothing else in the environment


def put(path: Path, content: "bytes | object") -> Path:
    """A file at `path` (its folders made): bytes as given, anything else as JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folders
    path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())  # as given
    return path                                                              # for the case


def job(tmp_path: Path, content: "bytes | object", short: str = SHORT) -> Path:
    """`cfg/jobs/<short>/state.json` with `content`."""
    return put(tmp_path / "cfg" / "jobs" / short / "state.json", content)    # where Claude Code keeps it


DOORS = ("stat", "lstat", "read_bytes", "is_symlink", "open", "exists", "is_file", "iterdir")  # the disk's doors
READS = ("stat", "read_bytes", "open")                                       # those that follow a link or read


@pytest.fixture
def touched(monkeypatch) -> "list[tuple[str, str]]":
    """Every (method, path) by which a `Path` touches the disk, in order; the case clears it after its setting up."""
    seen: "list[tuple[str, str]]" = []                                       # what was touched, and how
    for name in DOORS:                                                       # each door
        real = getattr(Path, name)                                           # the method itself
        def spy(self, *args, _real=real, _name=name, **kwargs):              # one per method
            seen.append((_name, str(self)))                                  # kept
            return _real(self, *args, **kwargs)                              # then done as asked
        monkeypatch.setattr(Path, name, spy)                                 # every Path, for the case
    return seen                                                              # read by the case


def test_the_parent_a_fork_names_is_read(tmp_path):
    # Catches: the field misnamed, or a fork's parent never found.
    job(tmp_path, {"name": "General ⑂", FIELD: PARENT, "forkSessionId": "made-up"})  # as 2.1.346 writes it
    assert source(tmp_path).parent(SHORT) == JobFile(PARENT)                 # the parent


def test_only_the_one_file_is_touched(tmp_path, touched):
    # Catches: a folder listed, another file read, or the job file read through a link.
    path = job(tmp_path, {FIELD: PARENT})                                    # the job file
    touched.clear()                                                          # the setting up does not count
    assert source(tmp_path).parent(SHORT) == JobFile(PARENT)                 # read
    assert {p for _, p in touched} == {str(path.parent), str(path)}          # its folder asked, the file read
    assert {p for m, p in touched if m in READS} == {str(path)}              # only the file followed and read


@pytest.mark.parametrize("content", [{"name": "made-up"}, {FIELD: 42}, {FIELD: None}, {FIELD: ""}, {FIELD: [PARENT]}],
                         ids=["no field", "a number", "null", "empty", "a list"])
def test_an_object_with_no_string_field_names_no_parent(tmp_path, content):
    # Catches: a background session that is no fork taken for one, or a value of another type taken for an id.
    job(tmp_path, content)                                                   # read whole, no parent
    assert source(tmp_path).parent(SHORT) == JobFile(None)                   # names none


@pytest.mark.parametrize("content", [b"{\"forkParentSessionId\": ", b"\xff\xfe\x00junk", [PARENT], "a string", 7,
                                     b"[" * 100000 + b"]" * 100000],
                         ids=["cut", "not text", "a list", "a string", "a number", "nested too deep"])
def test_content_that_is_not_a_json_object_gives_none(tmp_path, content):
    # Catches: a half-written file or a changed shape raising into the list's read.
    job(tmp_path, content)                                                   # misshapen
    assert source(tmp_path).parent(SHORT) is None                            # nothing said, no exception


def test_no_config_folder_no_jobs_and_no_file_give_none(tmp_path):
    # Catches: a missing file taken for an error (most background sessions are no fork, a file may come late).
    assert source(tmp_path).parent(SHORT) is None                            # no config folder at all
    (tmp_path / "cfg" / "jobs" / SHORT).mkdir(parents=True)                  # the job's folder, empty
    assert source(tmp_path).parent(SHORT) is None                            # no state.json yet


def test_the_size_bound(tmp_path):
    # Catches: a huge file read whole on the poll's path, or the bound off by one.
    text = json.dumps({FIELD: PARENT}).encode()                              # the field
    job(tmp_path, text + b" " * (JOB_BYTES - len(text)))                     # exactly the bound
    assert source(tmp_path).parent(SHORT) == JobFile(PARENT)                 # read
    job(tmp_path, text + b" " * (JOB_BYTES - len(text) + 1))                 # one byte over
    assert source(tmp_path).parent(SHORT) is None                            # not read


def test_a_folder_or_a_pipe_named_state_json_is_never_opened(tmp_path):
    # Catches: a read that blocks the thread for ever on a pipe, or a folder read as a file.
    (tmp_path / "cfg" / "jobs" / SHORT / "state.json").mkdir(parents=True)   # a folder
    assert source(tmp_path).parent(SHORT) is None                            # not regular
    fifo = tmp_path / "cfg" / "jobs" / "0000a0f2" / "state.json"             # another job
    fifo.parent.mkdir(parents=True)                                          # its folder
    os.mkfifo(fifo)                                                          # a pipe nobody writes to
    assert source(tmp_path).parent("0000a0f2") is None                       # not opened: no block


def test_a_disk_that_refuses_gives_none(tmp_path, monkeypatch):
    # Catches: a permission error raising into the list's read.
    job(tmp_path, {FIELD: PARENT})                                           # there
    def refused(self):                                                       # the system says no
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(Path, "read_bytes", refused)                         # every read refused
    assert source(tmp_path).parent(SHORT) is None                            # nothing said


@pytest.mark.parametrize("short, reached", [
    ("", "cfg/jobs/state.json"), ("..", "cfg/state.json"), ("ABCDEF01", "cfg/jobs/ABCDEF01/state.json"),
    ("../0000a0f1", "cfg/0000a0f1/state.json"), ("0000a0f1/x", "cfg/jobs/0000a0f1/x/state.json"),
    ("0000a0f1\n", "cfg/jobs/0000a0f1\n/state.json"), ("abc", "cfg/jobs/abc/state.json"),
    ("0" * 33, f"cfg/jobs/{'0' * 33}/state.json"), ("ABSOLUTE", "elsewhere/state.json")],
    ids=["nothing", "dot-dot", "upper case", "up then a short id", "a slash", "a line end", "three digits",
         "33 digits", "an absolute path"])
def test_an_id_of_another_shape_opens_nothing(tmp_path, touched, short, reached):
    # Catches: an id from the list used as a path, reaching a file outside `jobs/<short id>/`.
    put(tmp_path / reached, {FIELD: PARENT})                                 # the file such an id would reach
    asked = str(tmp_path / "elsewhere") if short == "ABSOLUTE" else short    # `jobs / "/…"` would leave the folder
    touched.clear()                                                          # the setting up does not count
    assert source(tmp_path).parent(asked) is None and touched == []          # nothing touched at all


def test_a_link_for_the_folder_or_the_file_is_never_followed(tmp_path, touched):
    # Catches: a link planted under `jobs/` making the app read a file elsewhere.
    real = put(tmp_path / "elsewhere" / "state.json", {FIELD: PARENT})       # a real job file elsewhere
    (tmp_path / "cfg" / "jobs").mkdir(parents=True)                          # the jobs folder
    os.symlink(real.parent, tmp_path / "cfg" / "jobs" / SHORT)               # the job's folder is a link
    os.makedirs(tmp_path / "cfg" / "jobs" / "0000a0f2")                      # another job, a real folder
    os.symlink(real, tmp_path / "cfg" / "jobs" / "0000a0f2" / "state.json")  # whose file is a link
    touched.clear()                                                          # the setting up does not count
    assert source(tmp_path).parent(SHORT) is None and source(tmp_path).parent("0000a0f2") is None
    assert [p for m, p in touched if m in READS] == []                       # nothing followed, nothing read
    assert str(real) not in {p for _, p in touched}                          # the file elsewhere never touched


def test_the_worktree_a_session_moved_into_is_read(tmp_path):
    # Catches: the field misnamed, or a value of another kind given as a folder.
    job(tmp_path, {"cwd": "/p/books", WORKTREE: "/p/books/.claude/worktrees/note"})  # as 2.1.356 writes it
    job(tmp_path, {"cwd": "/p/books", FIELD: PARENT}, "0000a0f2")            # one that never moved
    job(tmp_path, {WORKTREE: ["/p"]}, "0000a0f3")                            # a changed shape
    job(tmp_path, b"{", "0000a0f4")                                          # half written
    said = [source(tmp_path).worktree(short) for short in (SHORT, "0000a0f2", "0000a0f3", "0000a0f4", "0000a0f5", "..")]
    assert said == ["/p/books/.claude/worktrees/note"] + [None] * 5          # the one folder named


def test_what_a_session_is_woken_with(tmp_path):
    # Catches: a row at rest read as the conversation before a `/clear`; one word of a half-written file believed; the
    # person's scratch files, or a worktree, not seen before a row is taken away.
    talk = "0000000a-0000-4000-8000-000000000001"                            # the conversation it is in now
    whole = {"resumeSessionId": talk, "linkScanPath": f"/p/projects/-p/{talk}.jsonl", "respawnFlags": ["--model", "x"]}
    job(tmp_path, whole)                                                     # as 2.1.358 writes it
    job(tmp_path, whole | {"linkScanPath": f"/p/projects/-p/{PARENT}.jsonl"}, "0000a0f2")  # the two words differ
    job(tmp_path, {"resumeSessionId": talk, WORKTREE: "/p/tree"}, "0000a0f3")  # one word alone
    asked = source(tmp_path)
    assert [asked.resumes(one) for one in (SHORT, "0000a0f2", "0000a0f3", "0000a0f9")] == [talk, None, None, None]
    assert asked.kept(SHORT) == (["--model", "x"], False, False)             # no scratch folder at all
    scratch = tmp_path / "cfg" / "jobs" / SHORT / "tmp"
    scratch.mkdir()
    assert asked.kept(SHORT)[1] is False                                     # an empty one
    (scratch / "note").write_text("made-up")
    assert asked.kept(SHORT)[1] is True and asked.kept("0000a0f3") == (None, False, True)
    assert asked.kept("0000a0f9") is None                                    # no file: nothing is known
