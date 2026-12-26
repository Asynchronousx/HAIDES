"""What the app reads for itself against the real git: `model.git_settings.parse`, the same text, the same settings, and
refused where git refuses it; and `adapters.git_place` on the `HEAD` that makes a folder a git directory. What git obeys
and this reading missed would be asked for by nobody, so the two are compared on texts put together at random out of what
the grammar is made of (one seed, so that every run asks the same)."""
import asyncio                                                               # the finder's coroutine
import os                                                                    # git's environment
import random                                                                # the texts
import subprocess                                                            # the real git

from ade.adapters import hosted                                              # the real disk
from ade.adapters.git_place import GitPlaces                                 # under test
from ade.model.git_settings import NotUnderstood, parse                      # under test
from tests.contract import made_repos as made                                # the person's settings kept out

TEXTS = 300                                                                  # one process each
HEADS = ["[core]", "[Core]", '[remote "o"]', '[remote   "O.x"]', "[remote.O]", '[a "b\\"c"]', "[a-b.c.D]", '[x ""]', "[x.]",
         "[.x]", '[ "y"]', "[core\n]", "[a_b]", "[]", '[a "b" ]', '[a\t"b"]', '[a\r"b"]']  # the later ones: mostly refused
KEYS = ["k", "Key", "a-b", "k1", "1k", "-k", "k_b", "k.b", "é", "k\r", "k\x0b"]  # the first four are keys
MIDDLES = ["=", " = ", "\t=\t", "", " ", "=  ", " \r= "]                     # around the sign, or none
VALUES = ["v", "a b", "  a  b  ", '"a  "', '" a" b', "a;b", "a #b", '"a;b"', "a\\\nb", "a \\\n  b", "\\t\\n", "\\\\", '\\"',
          "\\q", '"open', "", '""', '"" x', "a\tb", "a\rb", '"a\r"', "é", "\\", "a\x0b", "\ufeffa", "a=b", "[core]", "x\\\r\ny"]
ENDS = ["\n", "\r\n", "", " \n", " ; c\n", "#c\r\n", "\n\n", " # c \\\n", "\t\n"]  # what a line ends in
STARTS = ["ref:", "ref:", "ref:", "ref:", "Ref:", "ref", " ref:", ""]        # what a branch's name stands after
SPACES = ["", " ", "\t", "\n", "\r", "\x0b", "\x0c", "\0", "\xa0", *[" " * 246, " " * 247] * 2]  # git's own four, and
                                                                             # others; the most it reads, and one more
BRANCHES = ["refs/heads/main", "refs/heads/main", "refs/", "refs", "Refs/heads/main", "heads/main", "/refs/heads/main"]
COMMITS = ["a1" * 20, "A1" * 20, "0" * 39, "0" * 41, "0" * 64, "g" + "0" * 39, "0" * 20 + " " + "0" * 20, "\0" + "0" * 40]


def text_of(dice: random.Random) -> str:
    """One text: a start, a section or two, a few settings in each."""
    text = dice.choice(["", "", "\ufeff", "# c\n", "; c\r\n", "\n"])         # what may stand first
    for _ in range(dice.randint(1, 2)):                                      # each section
        text += dice.choice(HEADS if dice.random() < 0.3 else HEADS[:8]) + dice.choice(["\n", " ", "", "\r\n", " # c\n"])
        for _ in range(dice.randint(0, 3)):                                  # each setting
            key = dice.choice(KEYS if dice.random() < 0.1 else KEYS[:4])     # mostly one that is
            text += dice.choice(["", " ", "\t"]) + key + dice.choice(MIDDLES if dice.random() < 0.3 else MIDDLES[:3])
            text += dice.choice(VALUES) + dice.choice(ENDS)                  # its value, its end
    return text                                                              # as a file holds it


def by_git(path) -> "list[tuple[str, str | None]] | None":
    """What the real git reads in the file; None when it refuses it."""
    ran = subprocess.run(["git", "config", "--file", str(path), "--no-includes", "--list", "-z"], capture_output=True)
    pieces = (piece.decode("utf-8", "surrogateescape").partition("\n") for piece in ran.stdout.split(b"\0")[:-1])
    return None if ran.returncode else [(name, value if sign else None) for name, sign, value in pieces]


def by_us(data: bytes) -> "list[tuple[str, str | None]] | None":
    """What `parse` reads; None when it refuses."""
    try:
        return [(one.full, one.value) for one in parse(data)]                # in order
    except NotUnderstood:                                                    # a line
        return None                                                          # refused


def spaced(found):
    """A git before 2.45 gives each space in a value as an ordinary one: compared so on every version."""
    return found and [(name, value and value.replace("\t", " ").replace("\r", " ")) for name, value in found]


def test_every_text_is_read_as_the_real_git_reads_it(tmp_path, monkeypatch):
    """`TEXTS` random texts, of which many are refused and many are not."""
    # Catches: any rule of the grammar that is ours and not git's.
    made.alone(monkeypatch, tmp_path)                                        # nobody's own settings
    dice, file, read = random.Random(20261222), tmp_path / "config", 0       # one seed
    for _ in range(TEXTS):                                                   # each text
        text = text_of(dice)                                                 # made up
        file.write_bytes(text.encode("utf-8", "surrogateescape"))            # on the disk
        git, ours = spaced(by_git(file)), spaced(by_us(file.read_bytes()))   # both readings
        assert ours == git, repr(text)                                       # alike, or refused by both
        read += bool(git)                                                    # one that says something
    assert read > TEXTS // 5                                                 # the test is about more than refusals


def head_of(dice: random.Random) -> str:
    """What a `HEAD` may say: a branch, a commit, or nearly one."""
    if dice.random() < 0.2:                                                  # a commit
        return dice.choice(["", "", "", " "]) + dice.choice(COMMITS) + dice.choice(["\n", "", "x\n"])  # or not quite
    spaces = "".join(dice.choice(SPACES) for _ in range(dice.randint(0, 2)))  # none, one kind, or two
    return dice.choice(STARTS) + spaces + dice.choice(BRANCHES) + dice.choice(["\n", "", "\r\n", "\x0b"])  # a branch


def test_a_folder_is_a_repository_by_its_head_where_it_is_one_for_git(tmp_path, monkeypatch):
    """`TEXTS` random `HEAD`s in a git directory that has all the rest."""
    # Catches: a repository that the app judges and git does not take, or the other way round: git goes on to another one.
    made.alone(monkeypatch, tmp_path)                                        # nobody's own settings
    made.git(tmp_path, "init", "-q", "one")                                  # a git directory
    folder, dice, taken = tmp_path / "one", random.Random(20261222), 0       # one seed
    alone = {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp_path)}         # this folder's, or none
    for _ in range(TEXTS):                                                   # each text
        text = head_of(dice)                                                 # made up
        (folder / ".git" / "HEAD").write_bytes(text.encode("latin-1"))       # on the disk
        by_git = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=folder, capture_output=True, env=alone).returncode == 0
        ours = asyncio.run(GitPlaces(hosted.fs()).holding(made.form(folder), hosted.name(), 1)) is not None  # both answers
        assert ours == by_git, repr(text)                                    # alike
        taken += by_git                                                      # one that it is
    assert TEXTS // 5 < taken < TEXTS - TEXTS // 5                           # the test is about both
