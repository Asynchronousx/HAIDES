"""What the first host answers today for a written path and for the key map, as one JSON value: what the golden check
compares, and what writes it.

    .venv/bin/python -m tests.usecases.linux_rig         # write tests/fixtures/linux-paths.json again

Every rule that takes a path apart or puts one together is asked about every text of `TEXTS` (ordinary paths, and the
forms another system writes or a hostile session prints), and the key map about every chord of `CHORDS`, each called
exactly as before the other systems' forms existed. The file is written again only in a change that means to change
what this host does.
"""
from __future__ import annotations

import itertools                                                             # every chord
import json                                                                  # the file
from collections import Counter                                              # the commonest answer
from dataclasses import asdict, is_dataclass                                 # an answer's fields
from functools import partial                                                # a rule with its other arguments given
from pathlib import Path                                                     # the file's place
from types import SimpleNamespace                                            # what git printed, made up
from typing import Callable                                                  # a question

from ade.adapters.fs_watch import ADDED, FsEvent                             # a file that appeared
from ade.model import (agents_place, changes, complete, keymap, paths, resumable, session, subagent, tree,  # the
                       used, worked_folders, worktrees)                      # rules
from ade.usecases import _checkout, lifecycle                                # the use cases' own

GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "linux-paths.json"  # committed
REST, DEFAULTS = "every other", "the default key map"                         # the file's own two names
ROOT, HOME, REAL = "/home/user/project", "/home/user", "/var/home/user"      # a checkout; the home, given and resolved
TEXTS = (
    ROOT, ROOT + "/", ROOT + "/src/a.py", ROOT + "//src//a.py", ROOT + "/src/../b.py", ROOT + "/./a.py",  # inside
    ROOT + "/..", ROOT + "/../project-1/made-up-a.py", ROOT + "-1/made-up-a.py",  # out; a name that starts alike
    ROOT + "/.claude/worktrees/w/a.py",                                      # another checkout, inside
    "/home/user/PROJECT", "/home/user/PROJECT/a.py", ROOT + "/SRC/A.py", "/HOME/User/project/src/a.py", "/TMP/x/a",  # case
    ROOT + "/src", ROOT + "/SRC", ROOT + "/a b.py", ROOT + "/a\x00b", ROOT + "/a\nb.py",  # a folder; a space, a NUL
    ROOT + "/\u00e9.py", ROOT + "/e\u0301.py", ROOT + "/\u00df.py", ROOT + "/\u0131.py", ROOT + "/\u212a.py",  # letters
    HOME, HOME + "/", HOME + "/notes/a.md", REAL, REAL + "/project/a.py", "/home", "/", "//", "/etc/hosts",  # the home
    HOME + "/wt/one", HOME + "/wt/one/", HOME + "/WT/one", "/srv/app",       # worktrees; a used folder
    "//etc/x", "///etc//x", "/var/./tmp//x", "/tmp/x/a.md", "/var/tmp/x/a.md", "/dev/shm/x/a.md", "/run", "/c",  # above
    "", " ", ".", "./", "..", "./src/a.py", "src/a.py", "src//a.py/", "../sibling/x.md", "a/../../x.md", "..x/y.md",
    "~", "~/", "~/x.md", "~/project/src/a.py", "~/..", "~user/x.md", "Makefile", "src", "proj", "a b/c.py",  # typed
    "src/a.py:12", "src/a.py:12:3", '"src/a.py:12",', "(src/a.py)", "`src/a.py`.", "a.py)", "two words", "a\tb",  # said
    "https://example.com/a?b=c#d", "<https://example.com/x>.", "https://", "mailto:x@example.com", "javascript:a(1)",
    "file:///etc/passwd", "file://host/share/a", "\x1b[31m", "\\\\host\\share", "\\\\host\\share\\a.txt",  # hostile
    "//host/share", "//host/share/a.txt", "\\\\?\\C:\\a\\b.txt", "\\??\\C:\\a\\b.txt", "\\\\.\\pipe\\x", "//?/C:/a",
    "C:", "C:name", "c:name.txt", "C:\\a\\b.py", "c:\\a\\b.py:12:3", "C:/a/b.py", "c:/a/b.py:12", "/c/a/b.py", "\\a\\b",
    "Update(src/a.py)", "Read(src/a.py:12:3).", "Read(src/a.py", "Read(a(b).py)", "Read(/etc/hosts)",  # a tool's line
    "Fetch(https://example.com/a)", "Read(file:///a)", "a(b)", "a(b).py", "a(b).py:12", "src(old)/notes(v2)", "main()",
    "src\\a.py", "a.txt:stream", "src/a.txt:stream", "a.txt::$DATA", ROOT + "/a.txt:stream", "CON", "con.txt",
    "src/nul", "src/aux.c", "COM1", "com\u00b9.txt", "LPT9.log", "src/a.txt.", "src./a.txt", "src/a.txt ", "src /a.txt",
)                                                                            # each asked of every rule
CHORDS = tuple(dict.fromkeys(f"{mods}{key}" for mods, key in itertools.product(  # every chord a map may name, and more
    ("", "ctrl+", "alt+", "shift+", "ctrl+alt+", "ctrl+shift+", "alt+shift+", "ctrl+alt+shift+", "shift+ctrl+",
     "meta+", "ctrl+meta+", "cmd+", "Ctrl+"),
    ("up", "down", "enter", "tab", "esc", "q", "s", "Q", "0", "+", "-", "=", "`", ",", "?", "/", " ", "", "f4", "del"))))
TREES = tuple(worktrees.Worktree(f, b, "1a2b3c4d5e") for f, b in (           # what git lists of a repository
    (ROOT, "main"), (HOME + "/wt/one", "one"), (HOME + "/WT/one", None)))   # two names that differ only in case
ENTRIES = tuple(changes.FileEntry(p, changes.Status.MODIFIED) for p in ("src/a.py", "SRC/A.py", "b.py", "new/"))
USED = tuple(used.UsedFolder(p, session.shown_path(p, (HOME, REAL)), n, n) for p, n in (  # folders sessions ran in
    (ROOT, 3), (REAL + "/projects/api", 2), ("/srv/app", 1), (HOME, 1)))


def plain(value: object) -> object:
    """An answer as JSON holds it: a data class by its fields, a set in order."""
    if is_dataclass(value) and not isinstance(value, type):                  # a rule's own shape
        return {name: plain(held) for name, held in asdict(value).items()}   # by its fields
    if isinstance(value, dict):                                              # a page's shape
        return {str(name): plain(held) for name, held in value.items()}      # by its names
    if isinstance(value, (set, frozenset)):                                  # no order of its own
        return sorted(plain(held) for held in value)                         # in order
    return [plain(held) for held in value] if isinstance(value, (list, tuple)) else value  # one by one, or as it is


def rows_told(state: "dict | None") -> object:
    """The switch's rows, each as the page tells them apart, with the head's words; None when nothing is drawn."""
    return state and [state["head"], *([r["folder"], r["shown"], r["own"], r["picked"]] for r in state["rows"])]


def groups_told(text: str) -> object:
    """The Diff tab's two groups and the paths git did not report, by name, with `text` touched beside one more file."""
    groups = changes.split_groups(ENTRIES, {text, ROOT + "/src/a.py"}, ROOT)  # the rule
    return [[e.path for e in groups.first], list(groups.listed), [e.path for e in groups.second]]  # names alone


def told(question: "Callable[[str], object]", text: str) -> object:
    """What a rule answers for a text, a refusal by its kind and its words."""
    try:
        return plain(question(text))                                         # its answer
    except (ValueError, LookupError) as error:                               # refused
        return f"{type(error).__name__}: {error}"                            # why


def _of_paths() -> "dict[str, Callable[[str], object]]":
    """The rules of `model/paths`, each with its other arguments given."""
    out: "dict[str, Callable[[str], object]]" = {                            # question → what it asks of one text
        "clean_clicked": paths.clean_clicked, "nested_path": paths.nested_path, "folder_name": paths.folder_name,
        "outside_path": lambda text: paths.outside_path(ROOT, text, HOME),   # as the screen wrote it
    }
    for root in (ROOT, ROOT + "/", "/", "/home/user/PROJECT", "", "relative", "C:/a", "//host/share"):  # each root
        out[f"is_inside {root}"] = partial(paths.is_inside, root)            # under it, or not
        out[f"relative_to_root {root}"] = partial(paths.relative_to_root, root)  # what is left of it
    return out                                                               # by name


def _of_folders() -> "dict[str, Callable[[str], object]]":
    """The rules about a session's folders: how one reads, the worktrees, the folders worked in, past conversations."""
    homes = (HOME, REAL)                                                     # both spellings
    return {
        "shown_path": lambda text: session.shown_path(text, homes),          # `~/…` under either home
        "shown_path, a home of its own": lambda text: session.shown_path(ROOT + "/a", (text,)),  # the text as the home
        "accepted": lambda text: worktrees.accepted(TREES, text, ROOT),      # a picked worktree
        "own_first": lambda text: worktrees.own_first(TREES, text),          # the session's own on top
        "worktrees_state": lambda text: rows_told(worktrees.worktrees_state(TREES, ROOT, text, homes, "~/project")),
        "switch_state": lambda text: rows_told(worktrees.switch_state(TREES, ROOT, text, homes, "~/project", (text,))),
        "candidates": lambda text: worked_folders.candidates((text,), (HOME + "/.claude/projects",)),
        "candidates, two": lambda text: worked_folders.candidates((ROOT + "/src/a.py", text), (text,)),  # ignored too
        "keep": lambda text: worked_folders.keep((text, "/srv/x", text), ROOT, (HOME + "/wt/one",)),  # each once
        "same_folder": lambda text: resumable.same_folder(text, (ROOT, REAL + "/project"), homes),  # a past one's
        "works_elsewhere": lambda text: subagent.works_elsewhere(({"cwd": text},), ROOT),  # another checkout
        "AgentsPlace": lambda text: agents_place.AgentsPlace(text),          # the view's folder
        "from_saved": lambda text: agents_place.from_saved({"folder": text, "model": None, "effort": None}),
        "split_groups": groups_told,                                         # a touched path's group
        "apply_event": lambda text: tree.apply_event({"", "src"}, ROOT, FsEvent(ADDED, text)),  # a folder read again
        "folder_path": lifecycle.folder_path,                                # a start's folder
        "written": lambda text: _checkout.written(text, "src/", REAL + "/project"),  # the root as the folder has it
        "respelled": lambda text: _checkout.respelled((text,), HOME, REAL),  # moved onto the resolved root
    }


def typed_told(text: str) -> object:
    """A typed text as read, by the eight names the rules after it use."""
    typed = complete.read_typed(text, HOME)                                  # the rule
    return [typed.text, typed.kind, typed.path, typed.directory, typed.prefix, typed.written, typed.full, typed.home]


def _of_field() -> "dict[str, Callable[[str], object]]":
    """The rules of the folder field: what is typed, what is listed, what each key writes."""
    names = ("project", "Projects", "src", ".config", "a b")                 # what the directory at hand holds

    def answer(text: str) -> object:
        """The whole answer for a typed text, its directory listed when the rule asks for it."""
        typed = complete.read_typed(text, HOME)                              # read
        listed = names if complete.to_list(typed, USED) is not None else None  # listed only when asked
        return complete.answer(typed, USED, listed, None, 8)                 # what the page writes
    return {
        "read_typed": typed_told,                                            # read
        "to_list": lambda text: complete.to_list(complete.read_typed(text, HOME), USED),  # the folder listed
        "absolute": lambda text: complete.absolute(text, HOME), "typed_directory": complete.typed_directory,
        "typed_parts": lambda text: complete.typed_parts(text, HOME), "answer": answer,  # its parts; the whole
    }


def _of_keys() -> "dict[str, Callable[[str], object]]":
    """The key map's rules: a chord bound to a plain command, to a window's one and to the reserved one."""
    known = ("stop", "unfold", "zoom-in")                                    # a small table of commands
    return {
        "a plain command": lambda chord: keymap.validate({"ctrl+q": "unfold", chord: "stop"}, known),
        "a window command": lambda chord: keymap.validate({"ctrl+q": "unfold", chord: "zoom-in"}, known),
        "the reserved command": lambda chord: keymap.validate({chord: "unfold"}, known),  # its one chord
        "window_chords": lambda chord: keymap.window_chords({chord: "zoom-in", "n": "stop"}),  # kept from the session
    }


def answers() -> "dict[str, dict[str, object]]":
    """Every question's answer for every text or chord, and the default key map in its own order."""
    out = {name: {text: told(question, text) for text in TEXTS}              # each text
           for name, question in {**_of_paths(), **_of_folders(), **_of_field()}.items()}  # each path rule
    out |= {f"keymap, {name}": {chord: told(question, chord) for chord in CHORDS} for name, question in _of_keys().items()}
    table = {"pairs": [list(pair) for pair in keymap.DEFAULT_KEYS.items()],  # in order: the first chord is the one drawn
             "window_chords": keymap.window_chords(keymap.DEFAULT_KEYS),     # kept from the session
             "reserved_chord": keymap.reserved_chord(keymap.DEFAULT_KEYS),   # back to the list
             "window_commands": sorted(keymap.WINDOW_COMMANDS), "local_actions": sorted(keymap.LOCAL_ACTIONS)}
    ran = SimpleNamespace(code=0, stdout=f"{ROOT}\n{ROOT}/.git\nsrc/\n".encode())  # as git prints a repository
    table["located"] = _checkout._located_lines(ran)                         # read back
    return out | {DEFAULTS: table}                                           # one file


def shorter(held: "dict[str, object]") -> "dict[str, object]":
    """A question's answers with the commonest one said once, under `REST`."""
    said = {text: json.dumps(answer) for text, answer in held.items()}       # comparable
    most = Counter(said.values()).most_common(1)[0][0]                       # the commonest one
    return {REST: json.loads(most), **{text: held[text] for text, one in said.items() if one != most}}  # and the others


def kept() -> "dict[str, dict[str, object]]":
    """The file read back: every question's answer for every text or chord, whole."""
    file = json.loads(GOLDEN.read_text(encoding="utf-8"))                    # as committed
    asked = {name: CHORDS if name.startswith("keymap, ") else TEXTS for name in file if name != DEFAULTS}  # its texts
    return {name: {text: file[name].get(text, file[name][REST]) for text in texts} for name, texts in asked.items()} | {
        DEFAULTS: file[DEFAULTS]}                                            # the default map as it is


def main() -> None:
    """Write the file from the tree as it is, one question a line."""
    now = json.loads(json.dumps(answers()))                                  # as JSON holds it
    lines = ",\n".join(f"{json.dumps(name)}: {json.dumps(held if name == DEFAULTS else shorter(held))}"
                       for name, held in now.items())                        # plain characters only
    GOLDEN.write_text("{\n%s\n}\n" % lines, encoding="utf-8")                # one line each
    print(f"wrote {len(now)} questions, {sum(map(len, now.values()))} answers into {GOLDEN.name}")  # how many


if __name__ == "__main__":                                                   # run as a module
    main()                                                                   # writes the file
