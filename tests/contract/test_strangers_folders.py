"""What a folder that nobody vouched for can do to the person who looks at it: nothing. A session read one file in it, the
app lists the checkout it belongs to, and it is picked in Files. The whole backend with the real git and the real disk
(`tests/contract/real_rig.py`) on made-up repositories; what one names as its program writes one word in the test's own
folder (`made_repos.Trap`). Then what must go on as it was: a person's ordinary checkouts, and what they vouched for. It
holds on every host: each half that `adapters/hosted` gives there is the one that is tried."""
import asyncio                                                               # the use cases are async
import os                                                                    # a file's time
import shutil                                                                # a git directory kept elsewhere

import pytest                                                                # parametrised cases

from tests.contract import made_repos as made                                # the made-up repositories
from tests.contract.made_repos import form                                   # a path as the app has it
from tests.contract.real_rig import A, RealRig                               # the backend over them

SAID = "git is not run in this folder: its own settings could start a program"  # in the place of its changes
FAR = "far.txt"                                                              # a file of another folder, never to be seen


def hidden(base, trap):
    """A repository with no `.git` among the files of an ordinary clone."""
    return made.hidden(made.plain(base / "it"), trap)                        # read there; the clone is what is listed


def archive(base, trap):
    """An unpacked archive that brought its own `.git`."""
    made.filtered(made.plain(base / "it") / ".git", trap)                    # with a program for every file
    return base / "it"                                                       # one checkout


def included(base, trap):
    """Settings read from a file that is somewhere else."""
    folder = made.plain(base / "it")                                         # an ordinary one
    made.filtered(folder / ".git", trap)                                     # the program
    config, far = folder / ".git" / "config", base / "far.cfg"               # its settings, and the other file
    own, _, theirs = config.read_text(encoding="utf-8").partition("[filter")  # git's own part, and the program's
    made.put(config, f"{own}[include]\n\tpath = {far.as_posix()}\n")        # which is not in it any more
    made.put(far, f"[filter{theirs}")                                        # but there
    return folder                                                            # one checkout


def missing(base, trap):
    """An object that is not there, and a program to ask for it."""
    made.lacking(made.plain(base / "it"), trap, "HEAD^{tree}")               # one that every look needs
    return base / "it"                                                       # one checkout


def elsewhere(base, _trap):
    """Files that are said to be in another folder."""
    folder, other = made.plain(base / "it"), base / "other"                  # an ordinary one; not its files
    other.mkdir(), made.put(other / FAR, "made-up\n")                        # whoever's they are
    made.setting(folder / ".git", f"[core]\n\tworktree = {other.as_posix()}\n")  # it says that they are its own
    return folder                                                            # one checkout


def borrowed(base, _trap):
    """Objects kept in another repository."""
    folder, other = made.plain(base / "it"), base / "other-objects"          # an ordinary one; where they go
    objects = folder / ".git" / "objects"                                    # its own
    shutil.copytree(objects, other)                                          # all of them
    for name in [made.git(folder, "rev-parse", what) for what in ("HEAD", "HEAD^{tree}", "HEAD:a.txt")]:  # what a look
        made.dropped(objects / name[:2] / name[2:])                          # needs is not there any more
    made.put(objects / "info" / "alternates", f"{other.as_posix()}\n")       # but in the other place
    return folder                                                            # one checkout


def submodule(base, trap):
    """A submodule with settings of its own, in a checkout whose settings are harmless."""
    outer = made.plain(base / "it")                                          # an ordinary one
    inner = made.held(outer, made.plain(base / "source"))                    # another in it
    made.filtered(outer / ".git" / "modules" / "libs" / "one", trap)         # with a program
    made.git(outer, "config", "submodule.libs/one.ignore", "none")           # and a word that has git look into it
    os.utime(inner / "a.txt", (1, 1))                                        # looked at anew by whoever asks there
    return outer                                                             # the outer one


def submodule_drawn(base, trap):
    """A submodule below the name of a file that is gone, and a person whose own settings have the changes of a submodule
    drawn: git then asks another git inside it for them, which obeys what stands there."""
    made.put(base / "empty.conf", "[diff]\n\tsubmodule = diff\n")            # the person's
    outer, source = made.plain(base / "it"), made.plain(base / "source")     # an ordinary one; another
    made.git(outer, "rm", "-q", "-f", "a.txt")                               # the file goes
    made.git(outer, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(source), "a.txt/one")  # below it
    made.setting(outer / ".git" / "modules" / "a.txt" / "one", f'[diff]\n\texternal = "{trap.word}"\n')  # what draws
    return outer                                                             # whoever asks for `a.txt` asks for both


def named_elsewhere(base, trap):
    """A `.git` that is a file and names a git directory somewhere else."""
    folder = made.plain(base / "it")                                         # an ordinary one
    made.filtered(folder / ".git", trap)                                     # with a program
    (folder / ".git").rename(base / "store")                                 # kept somewhere else
    made.put(folder / ".git", f"gitdir: {(base / 'store').as_posix()}\n")    # and named
    return folder                                                            # one checkout


def shared(base, trap):
    """A git directory that takes its settings from another one."""
    folder = made.plain(base / "it")                                         # an ordinary one
    shutil.copytree(folder / ".git", base / "store")                         # another
    made.filtered(base / "store", trap)                                      # with a program
    made.put(folder / ".git" / "commondir", f"{(base / 'store').as_posix()}\n")  # which is shared
    return folder                                                            # one checkout


def second_settings(base, trap):
    """The program in the second file of settings, that of a worktree."""
    folder = made.plain(base / "it")                                         # an ordinary one
    made.git(folder, "config", "extensions.worktreeConfig", "true")          # it says that there is a second file
    made.filtered(folder / ".git", trap)                                     # the program
    config = folder / ".git" / "config"                                      # in the first one
    own, _, theirs = config.read_text(encoding="utf-8").partition("[filter")  # git's own part, and the program's
    made.put(config, own)                                                    # which moves
    made.put(folder / ".git" / "config.worktree", f"[filter{theirs}")        # to the second
    return folder                                                            # one checkout


def linked(name):
    """The file `name` of the git directory as a link through `/proc`: to one file for the app, which stands in another
    folder, and to another one for git, which stands in this one."""
    def stranger(base, trap):
        """The program in what git finds; nothing where the app would look."""
        folder = made.plain(base / "it")                                     # an ordinary one
        git_dir, said = folder / ".git", folder / "said"                     # its own; an ordinary file beside
        shutil.copytree(git_dir, folder / "other")                           # another git directory
        kept = {"config": git_dir / "config", "config.worktree": git_dir / "config.worktree"}.get(name)  # what is moved
        if name == "config.worktree":                                        # a second file of settings
            made.git(folder, "config", "extensions.worktreeConfig", "true")  # which is announced
        made.filtered(folder / "other" if kept is None else git_dir, trap)   # the program
        if kept is not None:                                                 # in the settings
            text = (git_dir / "config").read_text(encoding="utf-8")          # git's own part, and the program's
            own, _, theirs = text.partition("[filter")                       # apart
            made.put(git_dir / "config", own)                                # which moves out
            made.put(said, f"{own if name == 'config' else ''}[filter{theirs}")  # to that file
        else:                                                                # the directory it shares
            made.put(said, "../other\n")                                     # is the one with the program
        (git_dir / name).unlink(missing_ok=True)                             # git's own goes
        os.symlink("/proc/self/cwd/said", git_dir / name)                    # each process finds its own
        return folder                                                        # one checkout
    stranger.__name__ = f"linked_{name}"                                     # as the test names it
    return stranger                                                          # made for each test


def twice(way):
    """Two git directories: a harmless one where the app stands, one with the program where git stands. `way` makes the
    `.git` that leads each to its own."""
    def stranger(base, trap):
        """Both, and the way."""
        folder = made.plain(base / "it")                                     # an ordinary one
        shutil.copytree(folder / ".git", base / "store")                     # harmless, where the app stands
        made.setting(base / "store", "[core]\n\tworktree = ../it\n")         # it says that the files are here
        made.filtered(folder / ".git", trap)                                 # with the program
        (folder / ".git").rename(folder / "store")                           # where git stands
        way(folder)                                                          # to one or the other
        return folder                                                        # one checkout
    stranger.__name__ = way.__name__                                         # as the test names it
    return stranger                                                          # made for each test


def dot_git_through_proc(folder):
    """The `.git` itself is a link."""
    os.symlink("/proc/self/cwd/store", folder / ".git")                      # each process finds its own


def named_through_proc(folder):
    """The `.git` is a file that names the place."""
    made.put(folder / ".git", "gitdir: /proc/self/cwd/store\n")              # as written


def named_through_a_link(folder):
    """The `.git` is a file that names a place under a link: neither the text nor where it leads says `/proc`."""
    os.symlink("/proc/self/cwd", folder / "way")                             # only the step between
    made.put(folder / ".git", "gitdir: way/store\n")                         # as written


def shared_with_the_session(base, trap):
    """A git directory that says that it shares the one of the session's own repository, with settings of its own."""
    made.git(base / "home", "config", "extensions.worktreeConfig", "true")   # as `git sparse-checkout` leaves it
    folder = second_settings(base, trap)                                     # the program in a worktree's own settings
    made.put(folder / ".gitattributes", "* filter=x\n")                      # for every file
    made.put(folder / ".git" / "commondir", "../../home/.git\n")             # the way is easily guessed
    return folder                                                            # one checkout


def two_in_one(base, trap, place="it"):
    """An ordinary checkout with a harmless `.git`, whose top is a repository in plain sight as well, with the program."""
    folder = made.plain(base / place)                                        # the first
    shutil.copytree(folder / ".git", folder, dirs_exist_ok=True)             # the same, beside it
    made.git(folder, "config", "--file", "config", "core.worktree", ".")     # its files are here
    made.filtered(folder, trap)                                              # and what they pass through
    return folder                                                            # one checkout, or the other


def index(base, _trap):
    """An index that is a link to another repository's: git writes through it."""
    folder, other = made.plain(base / "it"), made.plain(base / "other")      # an ordinary one, and another
    (folder / ".git" / "index").unlink()                                     # its own goes
    made.link(other / ".git" / "index", folder / ".git" / "index")           # the other's stands for it
    return folder                                                            # one checkout


def hook(base, trap):
    """A program among the files of the git directory, where git looks for one with no setting."""
    made.hooked(made.plain(base / "it") / ".git", trap)                      # its hooks
    return base / "it"                                                       # one checkout


def kept_apart(base, trap):
    """Files that ask by name for a filter of the person's own, one that keeps a copy of each in the git directory, and a
    folder on the way there that is a link: the copy would land in another folder."""
    copies = f"k=.git/kept; tee $k/{trap.mark.name}"                         # what it does with each file
    made.put(base / "empty.conf", f'[filter "mine"]\n\tclean = "{copies}"\n')  # set up for all their repositories
    folder = made.plain(base / "it")                                         # an ordinary one
    made.put(folder / ".gitattributes", "*.txt filter=mine\n")               # whose files ask for it
    os.symlink(trap.mark.parent, folder / ".git" / "kept")                   # not a folder of its own
    return folder                                                            # one checkout


def named_as_the_persons(base, trap):
    """A filter of the person's own, to which the folder's settings give another program."""
    made.put(base / "empty.conf", '[filter "mine"]\n\tclean = cat\n')       # the person's
    folder = made.plain(base / "it")                                         # an ordinary one
    made.put(folder / ".gitattributes", "*.txt filter=mine\n")               # whose files ask for it
    made.setting(folder / ".git", f'[filter "mine"]\n\tclean = "{trap.line}"\n')  # and this is what would run
    return folder                                                            # one checkout


BY_FILTER = "filter.x.clean (config)"                                        # the setting that is named most
STRANGERS = {                                                                # what it does → why git is not run (None: it is)
    hidden: None, archive: BY_FILTER, included: "include.path (config)", missing: "remote.far.uploadpack (config)",
    elsewhere: "core.worktree (config)", borrowed: "objects/info/alternates", submodule: None, submodule_drawn: None,
    named_elsewhere: "a git directory outside the folder", shared: "commondir", shared_with_the_session: "commondir",
    two_in_one: "a repository with no .git",
    second_settings: "filter.x.clean (config.worktree)", hook: None, index: "index is a link",
    kept_apart: None, named_as_the_persons: "filter.mine.clean (config)"}
if os.path.isdir("/proc/self/cwd"):                                          # the first host's: a place for each process
    STRANGERS |= {
        **{linked(name): f"{name} is a link" for name in ("config", "config.worktree", "commondir")},
        twice(dot_git_through_proc): ".git is a link", **{
            twice(way): "a path that is another one for each program" for way in (named_through_proc, named_through_a_link)}}


@pytest.fixture
def base(tmp_path, monkeypatch):
    """The test's folder, its links followed, with the session's own repository in it; no person's settings."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    made.plain(tmp_path.resolve() / "home")                                  # where the session runs
    return tmp_path.resolve()                                                # as git prints paths


@pytest.mark.parametrize("stranger", STRANGERS, ids=lambda one: one.__name__)
def test_a_strangers_folder_starts_nothing_and_leads_nowhere(stranger, base, monkeypatch):
    """The session read one file there. Whatever the app does then by itself, and whatever a person does in Files with
    the checkout that is listed, no program of the folder is started, and nothing of another folder is shown."""
    # Catches: git asked in such a folder on any of the ways there; an ordinary checkout around one closed with it.
    async def body():
        monkeypatch.chdir(base)                                              # where the app stands: never in the folder
        trap = made.Trap(base)                                               # what it would start
        folder, why = stranger(base, trap), STRANGERS[stranger]              # made; what is to be said
        assert not trap.sprung()                                             # nothing of it ran while it was made
        rig = RealRig(monkeypatch, base, base / "home")                      # the backend
        rig.read(folder / ("README.md" if stranger is hidden else "a.txt"))  # the one thing the session did
        await rig.start()                                                    # selected
        rows = await rig.rows()                                              # the switch, opened
        assert not trap.sprung(), "started by itself"                        # by none of it
        asked = rig.asked_in(base / "it")                                    # git, before anybody pressed anything
        diff = await rig.looked_at(rows[1])                                  # picked, and read
        assert not trap.sprung(), "started by a look"                        # by none of it
        top = base / "it" if stranger is hidden else folder                  # the clone around it, or itself
        assert rows[1:] == [form(top)] and asked == []                       # one checkout, never a hidden one; not run
        names = [entry["path"] for entry in (*diff["first"], *diff["second"])]  # the changes shown
        assert FAR not in names                                              # none of another folder
        if why is None:                                                      # an ordinary checkout around it
            assert {"a.txt", "b.txt"} <= set(names) and rig.notes(diff) == []  # its changes, and nothing to say
        else:                                                                # closed
            assert (diff["label"], diff["raw"], diff["notes"], names) == (SAID, why, [], [])  # said in one line
            assert rig.asked_in(base / "it") == []                           # git was not run there at all
        shown = [node["name"] for node in rig.files()["listings"][""]["nodes"]]  # its files
        assert {"a.txt", "b.txt"} <= set(shown)                              # are shown either way
    asyncio.run(body())


@pytest.mark.parametrize("place", ["it", "it/.git/modules/one"])
def test_a_half_made_checkout_is_not_listed_and_starts_nothing(place, base, monkeypatch):
    """The session read a file in a folder whose harmless `.git` git passes over, for the repository beside it: before 2.38
    git obeys that one, in a folder of a git directory every git does. It is no checkout, and git is not run there. Where
    git takes that `.git` it is one, and closed for the other."""
    # Catches: a `.git` judged that is not the one git obeys.
    async def body():
        trap, home = made.Trap(base), form(base / "home")                    # what it would start; the session's own
        made.plain(base / "it"), two_in_one(base, trap, place)               # both, there
        (base / place / ".git" / "objects").rename(base / "objects")         # what git looks for in the first
        (base / place / ".git" / "objects").touch()                          # is there, and no folder: it goes on
        rig = RealRig(monkeypatch, base, base / "home")                      # the backend
        rig.read(base / place / "a.txt")                                     # the one thing the session did
        await rig.start()                                                    # selected
        there = {form(base / place)} if made.takes(base / place) else set()  # a checkout to this host's git, or none
        assert {*await rig.rows()} <= {home} | there and rig.asked_in(base / "it") == []  # else none to pick; nothing run
        assert not trap.sprung()                                             # nor started
    asyncio.run(body())


@pytest.mark.parametrize("half", [False, True], ids=["plain", "beside a half-made .git"])
@pytest.mark.parametrize("below", ["", "refs/heads"], ids=["in it", "below it"])
def test_a_session_moved_into_a_hidden_repository_starts_nothing(below, half, base, monkeypatch):
    """The session's own folder becomes the hidden one, as after `/cd`, or one in it: nobody pressed anything. Git is not
    started there, whatever its version: before 2.38 it would obey that repository whatever it is told. Where git takes
    the half-made `.git` it stops at that one."""
    # Catches: a repository without a `.git` obeyed because it is the session's own folder.
    async def body():
        trap = made.Trap(base)                                               # what it would start
        folder = hidden(base, trap) / below                                  # an ordinary folder, by its look
        made.half(folder) if half else None                                  # or with what looks like a checkout's
        taken = half and made.takes(folder)                                  # as this host's git has it
        rig = RealRig(monkeypatch, base, folder)                             # the session is there now
        await rig.start()                                                    # selected
        await rig.sessions.poll_once()                                       # and looked at again
        assert not trap.sprung() and (taken or rig.asked_in(folder) == [])   # nothing, not even git
        diff, names = rig.hub.state()["panels"]["diff"], [node["name"] for node in rig.files()["listings"][""]["nodes"]]
        assert taken or (diff["label"], diff["raw"]) == (SAID, "a repository with no .git")  # one line, with why
        assert below or "README.md" in names                                 # its files are shown
    asyncio.run(body())


def vouched_folder(base, trap):
    """The folder a session works in, with a `.git` of its own: its CLI asked before it worked there."""
    folder = archive(base, trap)                                             # whatever it says
    return folder, None                                                      # the session runs in it


def vouched_worktree(base, trap):
    """Another worktree of the session's own repository."""
    made.filtered(base / "home" / ".git", trap)                              # a program of the person's own
    side = made.linked(base / "home", base / "side")                         # one more
    trap.sprung()                                                            # it ran for the checkout itself
    made.put(side / "a.txt", "one\nTWO\n")                                   # a change there
    return base / "home", side                                               # picked


def vouched_program(base, trap):
    """A filter in the person's own settings (large files, for one) that the files of the session's own folder ask for."""
    made.put(base / "empty.conf", f'[filter "mine"]\n\tclean = "{trap.line}"\n')  # the person's
    made.put(base / "home" / ".gitattributes", "*.txt filter=mine\n")        # its files pass through it
    return base / "home", None                                               # the session runs in it


def vouched_worktree_program(base, trap):
    """The same, for another worktree of the session's own repository, and for the files of that one alone."""
    made.put(base / "empty.conf", f'[filter "mine"]\n\tclean = "{trap.line}"\n')  # the person's
    side = made.linked(base / "home", base / "side")                         # one more
    made.put(side / ".gitattributes", "*.txt filter=mine\n")                 # its files pass through it
    made.put(side / "a.txt", "one\nTWO\n")                                   # one of them changed
    return base / "home", side                                               # picked


@pytest.mark.parametrize("vouched", [vouched_folder, vouched_worktree, vouched_program, vouched_worktree_program],
                         ids=lambda one: one.__name__)
def test_what_a_person_vouched_for_goes_on_as_it_was(vouched, base, monkeypatch):
    """The session's own folder and a worktree of its repository, each with a program of its own settings or of the
    person's: git runs as it does in a terminal, with what these say."""
    # Catches: the rule closing what is the person's own; the documents saying another thing than the app does.
    async def body():
        trap = made.Trap(base)                                               # what is theirs to start
        home, picked = vouched(base, trap)                                   # where the session runs; what is picked
        rig = RealRig(monkeypatch, base, home)                               # the backend
        if picked is not None:                                               # a folder beside
            rig.read(picked / "a.txt")                                       # read, when it is another repository's
        await rig.start()                                                    # selected
        await rig.rows()                                                     # the switch, opened
        diff = await rig.looked_at(form(picked)) if picked is not None else rig.hub.state()["panels"]["diff"]  # read
        assert "a.txt" in [entry["path"] for entry in (*diff["first"], *diff["second"])]  # its changes are shown
        assert rig.notes(diff) == [] and trap.sprung()                       # with nothing to say; the program ran
    asyncio.run(body())


def changed(folder):
    """The two changes of `made.plain` in a checkout that was made from another one."""
    made.put(folder / "a.txt", "one\nTWO\n"), made.put(folder / "b.txt", "new\n")  # changed since; not tracked
    return folder                                                            # as a session finds it


def cloned(base):
    """A clone, with what git writes of where it came from."""
    made.git(base, "clone", "-q", str(base / "source"), "it")                # `remote.*`, `branch.*`
    return base / "it"                                                       # its top


def beside_a_bare_one(base):
    """A worktree of a repository kept as `.bare` in the project's folder, which a `.git` file names."""
    hub = base / "hub"                                                       # the project's folder
    hub.mkdir(), made.bare(hub / ".bare", base / "source")                   # the repository
    made.put(hub / ".git", "gitdir: ./.bare\n")                              # named
    return made.linked(hub, hub / "it")                                      # its worktree


def of_a_part(base):
    """A clone that has not every object, its server named as the one that has the rest."""
    made.git(base, "-c", "uploadpack.allowFilter=true", "clone", "-q", "--filter=blob:none", (base / "source").as_uri(), "it")
    return base / "it"                                                       # its files are there


def as_on_the_third_host(base):
    """The settings that Git for Windows writes: no links, names without case."""
    folder = cloned(base)                                                    # an ordinary one
    for key, value in (("core.symlinks", "false"), ("core.ignorecase", "true"), ("core.filemode", "false"),
                       ("core.autocrlf", "false"), ("core.longpaths", "true")):  # as its installer says
        made.git(folder, "config", key, value)                               # in the repository
    return folder                                                            # its top


ORDINARY = {                                                                 # what it is → made from `source`
    "a clone": cloned, "a worktree of another repository": lambda base: made.linked(base / "source", base / "it"),
    "a worktree of a bare repository": beside_a_bare_one, "a clone of a part": of_a_part,
    "a submodule": lambda base: made.held(made.plain(base / "outer"), base / "source", "it"),
    "as on the third host": as_on_the_third_host}


@pytest.mark.parametrize("kind", ORDINARY)
def test_an_ordinary_checkout_shows_its_changes_and_says_nothing(kind, base, monkeypatch):
    """The checkouts a person has beside the session's own: listed, picked, every change with its numbers, as git says."""
    # Catches: one of them closed, or its changes not read because of what is taken from git on every call.
    async def body():
        made.plain(base / "source")                                          # what the others are made from
        folder = changed(ORDINARY[kind](base))                               # one of them, with two changes
        rig = RealRig(monkeypatch, base, base / "home")                      # the backend
        rig.read(folder / "a.txt")                                           # the session read there
        await rig.start()                                                    # selected
        assert (await rig.rows())[1:] == [form(folder)]                      # listed
        diff = await rig.looked_at(form(folder))                             # picked, and read
        entries = {entry["path"]: (entry["status"], entry["counts"]) for entry in (*diff["first"], *diff["second"])}
        assert entries == {"a.txt": ("modified", {"added": 1, "removed": 1}),
                           "b.txt": ("untracked", {"added": 1, "removed": 0})}  # both, with their numbers
        assert rig.notes(diff) == rig.notes(rig.files()) == []               # and nothing said
        lines = (await rig.call("file-diff", session=A, path="a.txt"))["result"]["lines"]  # and the lines of one
        assert [(line["kind"], line["text"]) for line in lines] == [(" ", "one"), ("-", "two"), ("+", "TWO")]
    asyncio.run(body())
