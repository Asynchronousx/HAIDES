"""A person who set up a program for everything that git lets one set a program up for, in the settings that hold for all
their repositories, and a folder whose files ask for as much of it as files can. Each program writes one word in a file
of its own in the test's folder (`made_repos.Trap`), so that a test sees which of them was started.
"""
import os                                                                    # a file's time
from pathlib import Path                                                     # the made-up folders

from tests.contract import made_repos as made                                # the made-up repositories

TWO, END, SELF = "{}; cat", "{} #", "!{} #"                                  # what comes in goes on; what git adds to the
                                                                             # line is a comment; the same, with git's mark
TALKS = "{}; printf '0016git-filter-server\\n000eversion=2\\n00000000'; cat > /dev/null"  # it answers git, and says that it
                                                                             # can do nothing (git's manual, gitattributes)
PROGRAMS = {                                                                 # by git's manual, git-config: each setting
    "filter.x.clean": TWO, "filter.x.smudge": TWO, "filter.y.process": TALKS,  # that holds a program → its form
    "diff.external": END, "diff.x.command": END, "diff.x.textconv": END, "interactive.diffFilter": TWO,  # what draws
    "merge.x.driver": END, "mergetool.x.cmd": END, "difftool.x.cmd": END, "guitool.x.cmd": END,  # what puts together
    "core.pager": TWO, "pager.status": TWO, "pager.diff": TWO, "core.editor": END, "sequence.editor": END,  # what shows
    "core.fsmonitor": END, "hook.x.command": END, "gc.recentObjectsHook": END,  # what is asked, or told
    "core.sshCommand": END, "core.askPass": END, "core.gitProxy": END, "credential.helper": SELF,  # ways to a server
    "remote.origin.uploadpack": END, "remote.origin.receivepack": END, "core.alternateRefsCommand": END,
    "uploadpack.packObjectsHook": END, "submodule.libs/one.update": SELF, "imap.tunnel": END,
    "gpg.program": END, "gpg.ssh.program": END, "gpg.x509.program": END, "gpg.ssh.defaultKeyCommand": END,  # who signs
    "trailer.x.command": END, "trailer.x.cmd": END, "tar.x.command": TWO, "man.x.cmd": END, "browser.x.cmd": END,
    "alias.status": SELF, "alias.diff": SELF, "alias.rev-parse": SELF}       # another name for a command
TARGETS = ("trace2.normalTarget", "trace2.perfTarget", "trace2.eventTarget")  # a file that git writes at each run
CHOSEN = {                                                                   # and what has more of it started
    "hook.x.event": "post-index-change", "diff.tool": "x", "merge.tool": "x", "log.showSignature": "true",
    "commit.gpgSign": "true", "diff.submodule": "diff", "diff.ignoreSubmodules": "none",
    "status.submoduleSummary": "true", "submodule.recurse": "true", "core.untrackedCache": "true"}
HOOKS, MORE = "core.hooksPath", "filter.z.clean"                             # files of a folder; in a file read from here


class Person:
    """Whoever set all of it up. `started` says what ran since it was last asked."""

    def __init__(self, base: Path, file: Path):
        """The settings written in `file`, by git itself; the programs' words go below `base`."""
        marks, hooks, more = base / "marks", base / "hooks", base / "more.conf"  # each a place of its own
        marks.mkdir()                                                        # nothing in it yet
        self._traps = {key: made.Trap(marks, key.replace("/", "-")) for key in (*PROGRAMS, *TARGETS, HOOKS, MORE)}
        for name in ("post-index-change", "reference-transaction"):          # what a look may meet
            self._traps[HOOKS].script(hooks / name)                          # as files
        made.git(base, "config", "--file", str(more), MORE, TWO.format(self._traps[MORE].word))  # in another file
        given = {**CHOSEN, HOOKS: hooks.as_posix(), "include.path": more.as_posix(),  # which is named here
                 **{key: self._traps[key].mark.as_posix() for key in TARGETS},  # a file each
                 **{key: form.format(self._traps[key].word) for key, form in PROGRAMS.items()}}  # a program each
        for key, value in given.items():                                     # one after the other
            made.git(base, "config", "--file", str(file), key, value)        # as git writes it
        self.started()                                                       # whatever that started

    def started(self) -> "set[str]":
        """The settings whose program ran, or whose file was written."""
        return {key for key, trap in self._traps.items() if trap.sprung()}   # each set again


def asking(folder: Path) -> Path:
    """An ordinary repository whose files ask for the person's programs by name, with a submodule that has a change of its
    own and asks too. Every file is to be read again."""
    source = made.plain(folder.parent / "source")                            # what the submodule is made from
    made.put(source / ".gitattributes", "* filter=x diff=x\n")               # each of its files asks
    made.git(source, "add", "-A"), made.git(source, "commit", "-q", "-m", "made-up")  # as everybody gets it
    made.held(made.plain(folder), source)                                    # in an ordinary one
    made.put(folder / "libs" / "one" / "a.txt", "changed\n")                 # its change
    asks = {"a.txt": "x", "c.txt": "x", "d.txt": "y", "e.txt": "z"}          # which program each file asks for
    made.put(folder / "d.txt", "same\n"), made.put(folder / "e.txt", "same\n")  # two more
    made.put(folder / ".gitattributes", "".join(f"{file} filter={x} diff={x} merge={x}\n" for file, x in asks.items()))
    made.git(folder, "add", "d.txt", "e.txt", ".gitattributes"), made.git(folder, "commit", "-q", "-m", "made-up")
    for file in ("c.txt", "d.txt", "e.txt"):                                 # what did not change
        os.utime(folder / file, (1, 1))                                      # another time than git noted
    return folder                                                            # its top
