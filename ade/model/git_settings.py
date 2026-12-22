"""What a repository's own settings let git do, told from their text alone, and what of a person's own goes along into
somebody else's folder. Pure: nothing is read, nothing is run.

Git obeys the settings of the repository it runs in, and some of them name a program or a place elsewhere. Here the
text is read as git reads it (`parse`), and `closes` names the first setting that is not known to be harmless. The list
below says what is harmless and never what is not: a setting that it does not hold closes the folder, one that a later
git brings too, and so does a text that is not read for sure.

What is on the list neither starts a program nor opens a place elsewhere when git is asked what this app asks (`status`,
`diff`, `rev-parse`, with what `adapters.git_reader` takes away from every call: no hook, no monitor, no fetch). Some of
it names a program for another occasion, a server's or a commit's: `tests/contract/test_git_idle.py` shows for each that
it starts then, and never here.

A person's own settings hold for every repository, for one that somebody else made too, whose files say by name which
program they pass through. There `CARRIED` alone goes along (`carried`): what says which files count as changed, and in
whose folders git answers. By git's manual none of it names a program.

Sources: git 2.56.1, `config.c` (`git_parse_source`, `get_base_var`, `get_extended_base_var`, `get_value`,
`parse_value`), `ctype.c` (what a space is), `setup.c` (what is obeyed in a worktree), and its manual, git-config.
"""
from __future__ import annotations

import re                                                                    # a path from the person's home
import string                                                                # the letters and digits of a name
from dataclasses import dataclass                                            # one setting
from typing import Iterable, Mapping                                         # the settings; the list

_SPACE = frozenset(" \t\n\r")                                                # git's own spaces (`ctype.c`)
_LETTERS = frozenset(string.ascii_letters)                                   # a key begins with one
_NAME = _LETTERS | frozenset(string.digits + "-")                            # what a section and a key are made of
_ESCAPED = {"t": "\t", "b": "\b", "n": "\n", "\\": "\\", '"': '"'}           # after a `\` in a value; no other is one
_FALSE, _TRUE = frozenset({"false", "no", "off", "0", ""}), frozenset({"true", "yes", "on", "1"})  # git's two words
WHOLE = frozenset({                                                          # sections that are harmless as a whole
    "branch", "user", "submodule",                                           # names, addresses; `submodule.*.update`
                                                                             # is read by `git submodule update` alone
    "color", "advice", "gui",                                                # how git and its window look and speak
    "pull", "push", "rebase", "init",                                        # how those commands work: never run here
    "gc", "maintenance",                                                     # git's housekeeping: never run either
    "credential", "http"})                                                   # who one is for a server, and the way to
                                                                             # it: none is asked for anything
PLAIN: Mapping[str, frozenset[str]] = {                                      # section → keys, with no second name
    "core": frozenset({                                                      # how files and names are compared, kept
        "repositoryformatversion", "filemode", "logallrefupdates", "ignorecase", "precomposeunicode", "symlinks",
        "autocrlf", "eol", "safecrlf", "quotepath", "abbrev", "longpaths", "protecthfs", "protectntfs",
        "untrackedcache", "preloadindex", "sparsecheckout", "sparsecheckoutcone",  # and shown; the last two: which
        "bare", "worktree",                                                  # files are out; by its value: `_harmless`
        "hookspath", "fsmonitor",                                            # every call gives both its own value
        "sshcommand"}),                                                      # the way to a server: none is asked
    "extensions": frozenset({                                                # which format the repository has
        "worktreeconfig", "objectformat", "refstorage", "partialclone", "relativeworktrees"}),
    "index": frozenset({"sparse", "version", "skiphash"}),                   # the form of a file of the git directory
    "feature": frozenset({"manyfiles"}),                                     # one word for two of those and a cache
    "commit": frozenset({"gpgsign"}), "tag": frozenset({"gpgsign"}),         # whether one is signed: none is made
    "gpg": frozenset({"format"}),                                            # in which form; never by which program
    "diff": frozenset({"algorithm"}), "merge": frozenset({"conflictstyle"}),  # a word for how lines are set side by side
    "lfs": frozenset({"repositoryformatversion"})}                           # a number
NAMED: Mapping[str, frozenset[str]] = {                                      # section → keys, under any second name
    "remote": frozenset({                                                    # addresses, and what a fetch takes: no
        "url", "pushurl", "fetch", "push", "tagopt", "prune", "promisor", "partialclonefilter",  # fetch is run
        "gh-resolved"}),                                                     # the GitHub command line's own note
    "url": frozenset({"insteadof", "pushinsteadof"}),                        # one address written as another
    "lfs": frozenset({"access", "locksverify"})}                             # how a server is spoken to

CARRIED = (                                                                  # of a person's own, whole names:
    "core.excludesfile", "core.autocrlf", "core.eol", "core.symlinks",       # what is never shown; how lines end; links
    "core.checkstat", "core.trustctime",                                     # what tells that a file was touched
    "core.precomposeunicode", "core.longpaths",                              # which names a system can hold
    "safe.directory")                                                        # which folders of another account's
_FROM_HOME = re.compile(r"\A(:\(optional\))?~(?=/|\Z)")                      # `~/x`; a later git takes a word before it


class NotUnderstood(ValueError):
    """A text that git refuses, or that may be read in more than one way: the number of its line."""

    def __init__(self, line: int):
        """The message says the line."""
        super().__init__(f"line {line}")                                     # for the note
        self.line = line                                                     # counted from one


@dataclass(frozen=True)
class Setting:
    """One setting as git names it: `remote.origin.url` is of section `remote`, second name `origin`, key `url`."""
    section: str                                                             # in small letters
    name: str | None                                                         # as written; None: there is none
    key: str                                                                 # in small letters
    value: str | None                                                        # None: no `=`, which git takes for «true»

    @property
    def full(self) -> str:
        """Its whole name."""
        return ".".join(part for part in (self.section, self.name, self.key) if part is not None)  # `core.bare`


class _Text:
    """The text one character at a time. Past its end stands a line's end, as often as it is asked."""

    def __init__(self, text: str):
        """Before the first character."""
        self._text, self._at = text, 0                                       # nothing taken yet

    def take(self) -> str:
        """The next character."""
        self._at += 1                                                        # one more
        return self._text[self._at - 1:self._at] or "\n"                     # or a line's end

    @property
    def ended(self) -> bool:
        """True once a character past the end was taken."""
        return self._at > len(self._text)                                    # nothing left

    def wrong(self) -> NotUnderstood:
        """The error of the line that holds the last character taken."""
        return NotUnderstood(self._text.count("\n", 0, self._at - 1) + 1)    # the line's ends before it, and one


def parse(data: bytes) -> tuple[Setting, ...]:
    """The settings a file holds, in order, each time one is given. `NotUnderstood` for what git refuses, for a
    setting that belongs to no section, and for a NUL anywhere (git would read a name or a value up to it)."""
    whole = data.decode("utf-8", "surrogateescape").replace("\r\n", "\n")    # a line's end is one character
    if "\0" in whole:                                                        # cut there by one reader, not by another
        raise NotUnderstood(whole.count("\n", 0, whole.index("\0")) + 1)     # its line
    text, found = _Text(whole.removeprefix("\ufeff")), []                    # an editor's mark at the start is skipped
    stem, comment = None, False                                              # the section now; inside a comment
    while True:                                                              # up to the end
        one = text.take()                                                    # the next character
        if text.ended:                                                       # nothing left
            return tuple(found)                                              # as read
        if one == "\n":                                                      # a line's end
            comment = False                                                  # ends a comment
        elif comment or one in _SPACE:                                       # nothing to read
            continue                                                         # the next one
        elif one in "#;":                                                    # a comment
            comment = True                                                   # to the line's end
        elif one == "[":                                                     # a section, or another one
            stem = _section(text)                                            # what follows belongs to it
        elif one in _LETTERS and stem is not None:                           # a setting, on the section's own line too
            found.append(_setting(text, stem, one))                          # kept
        else:                                                                # neither
            raise text.wrong()                                               # as git says


def _section(text: _Text) -> str:
    """What the brackets hold, after the first: `[remote "Origin"]` as `remote.Origin`, `[Remote.Origin]` (the old way
    to write it) as `remote.origin`."""
    name = ""                                                                # in small letters
    while (one := text.take()) != "]":                                       # up to its end
        if one in _SPACE:                                                    # a second name follows
            return f"{name}.{_quoted(text, one)}"                            # its case kept
        if one not in _NAME and one != ".":                                  # no letter of a name
            raise text.wrong()                                               # as git says
        name += one.lower()                                                  # compared so
    if not name:                                                             # `[]`
        raise text.wrong()                                                   # as git says
    return name                                                              # with the dot of an old second name


def _quoted(text: _Text, one: str) -> str:
    """The second name between its quotes, and the bracket after it; `one` is the space before them."""
    while one in _SPACE:                                                     # any number
        if one == "\n":                                                      # not on the next line
            raise text.wrong()                                               # as git says
        one = text.take()                                                    # the next one
    if one != '"':                                                           # nothing else may stand there
        raise text.wrong()                                                   # as git says
    name = ""                                                                # as written
    while (one := text.take()) != '"':                                       # up to its end
        if one == "\\":                                                      # the next one as it is
            one = text.take()                                                # a quote, a backslash, any letter
        if one == "\n":                                                      # not closed on its line
            raise text.wrong()                                               # as git says
        name += one                                                          # one more
    if text.take() != "]":                                                   # nothing between the quote and the bracket
        raise text.wrong()                                                   # as git says
    return name                                                              # empty when nothing stood there


def _setting(text: _Text, stem: str, first: str) -> Setting:
    """One setting of the section `stem`, whose key begins with `first`."""
    key = first.lower()                                                      # compared so
    while (one := text.take()) in _NAME:                                     # the rest of the key
        key += one.lower()                                                   # one more
    while one in " \t":                                                      # before the `=`
        one = text.take()                                                    # the next one
    if one not in "=\n":                                                     # neither a value nor none
        raise text.wrong()                                                   # as git says
    section, dot, name = stem.partition(".")                                 # at the first dot
    return Setting(section, name if dot else None, key, _value(text) if one == "=" else None)  # with its value


def _value(text: _Text) -> str:
    """What stands after the `=`, up to the line's end or a comment: quotes taken off, `\\` read, a line that ends in
    one going on on the next, spaces dropped at both ends unless they are quoted."""
    out: list[str] = []                                                      # one character each
    end, quoted, comment = None, False, False                                # where the spaces at the end begin
    while True:                                                              # up to the line's end
        one = text.take()                                                    # the next one
        if one == "\n":                                                      # its end
            if quoted:                                                       # a quote left open
                raise text.wrong()                                           # as git says
            return "".join(out[:end])                                        # without the spaces at the end
        if comment:                                                          # nothing to read
            continue                                                         # up to the end
        if one in _SPACE and not quoted:                                     # kept only between two others
            end = len(out) if out and end is None else end                   # perhaps the end
            out += one if out else ""                                        # none at the start
        elif one in ";#" and not quoted:                                     # a comment
            comment = True                                                   # to the line's end
        else:                                                                # a part of the value
            end = None                                                       # what stood before it is not the end
            if one == '"':                                                   # a quote opens or closes
                quoted = not quoted                                          # never part of it
            elif one != "\\":                                                # as it is
                out.append(one)                                              # one more
            elif (one := text.take()) in _ESCAPED:                           # a named one
                out.append(_ESCAPED[one])                                    # as it is read
            elif one != "\n":                                                # a line that goes on is no letter
                raise text.wrong()                                           # as git says


def said(settings: Iterable[Setting], section: str, key: str) -> Setting | None:
    """The setting `section.key`, with no second name, that counts: the last one; None when it is not given."""
    given = [one for one in settings if (one.section, one.name, one.key) == (section, None, key)]  # each time
    return given[-1] if given else None                                      # the last one wins


def flag(one: Setting | None) -> bool | None:
    """Whether a setting says yes: False when it is not given; None for a word that git takes for neither."""
    if one is None or one.value is None:                                     # not given, or given without a value
        return one is not None                                               # which is a yes
    word = one.value.lower()                                                 # in any case
    return word in _TRUE if word in _TRUE | _FALSE else None                 # yes, no, neither


def _harmless(one: Setting, obeyed: bool, home: str | None) -> bool:
    """Whether the list holds this one, and says yes to its value where a value counts."""
    if (one.section, one.name) == ("core", None) and one.key in ("bare", "worktree"):  # where the files are
        return not obeyed or (flag(one) is False if one.key == "bare" else home is not None and one.value == home)
    if (one.section, one.name, one.key) == ("extensions", None, "refstorage"):  # where the branches are kept
        return one.value in ("files", "reftable")                            # a later git takes an address too
    return one.section in WHOLE or one.key in (PLAIN if one.name is None else NAMED).get(one.section, ())  # the list


def closes(settings: Iterable[Setting], obeyed: bool, home: str | None) -> str | None:
    """The first setting that is not known to be harmless, by its whole name; None when each one is. `obeyed`: whether
    git takes from these where the checkout is (`core.bare`, `core.worktree`), which it does not in a linked worktree
    without settings of its own; `home`: the one text of `core.worktree` that is known to lead from the git directory to
    the checkout that was found, None when there is none."""
    return next((one.full for one in settings if not _harmless(one, obeyed, home)), None)  # the first


def carried(said: bytes, home: str, config: str | None) -> tuple[str, ...]:
    """The options that hand git what `CARRIED` holds of a person's own settings, in git's order, in which the last one
    counts: from `said`, what `git config --null --get-regexp` prints outside any repository. A path from the home is
    made whole, since git is not told there where that is. First stands the ignore file that git takes when none is
    named (`config`: what `$XDG_CONFIG_HOME` says, if anything)."""
    given = [f"core.excludesfile={config or home + '/.config'}/git/ignore"]  # where it is, whether it is there or not
    for record in said.decode("utf-8", "surrogateescape").split("\0"):       # `key`, or `key`, a line's end, `value`
        key, valued, value = record.partition("\n")                          # the first one parts them
        if key in CARRIED:                                                   # nothing else, whatever was printed
            given.append(f"{key}={_FROM_HOME.sub(lambda way: (way[1] or '') + home, value)}" if valued else key)
    return tuple(part for one in given for part in ("-c", one))              # each an option of its own
