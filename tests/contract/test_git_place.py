"""Contract of `adapters.git_place`: the repository of a folder, from the disk alone. On repositories made with the real
git the answer is the real git's own (`rev-parse`); on the made-up disk of the third host nothing is looked up that a
file of a stranger's names on another computer. No git is run by the app here at all. It holds on every host, over the
disk that `adapters/hosted` gives there."""
import asyncio                                                               # the finder's coroutine
import os                                                                    # links, a pipe

import pytest                                                                # parametrised cases

from ade.adapters import hosted                                              # the real disk, this host's name
from ade.adapters.git_place import SETTINGS_MAX, GitPlaces, Place            # under test
from ade.model.path_form import WINDOWS                                      # the third host's paths
from tests.contract import made_repos as made                                # repositories, with the real git
from tests.contract.made_repos import form                                   # a path as the app has it
from tests.usecases.third_rig import ThirdFs                                 # the third host's disk, in memory


def find(folder, fs=None, host=hosted.name()):
    """What is found from `folder`."""
    return asyncio.run(GitPlaces(fs or hosted.fs()).holding(form(folder), host))  # one look


@pytest.fixture
def one(tmp_path, monkeypatch):
    """The test's folder with its links followed, and an ordinary repository in it; no person's settings."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    base = tmp_path.resolve()                                                # as git prints paths
    return base, made.plain(base / "one")                                    # a commit, a change, a new file


def by_git(folder) -> "tuple[str, str, str]":
    """What the real git says there: the top, the git directory, the shared one."""
    said = made.git(folder, "rev-parse", "--path-format=absolute", "--show-toplevel", "--absolute-git-dir", "--git-common-dir")
    return tuple(form(path) for path in said.split("\n"))                    # one a line


def ordinary(base, one) -> "dict[str, object]":
    """The checkouts a person has, each by what it is."""
    (one / "sub" / "deep").mkdir(parents=True)                               # below a top
    made.link(one / "sub", base / "way-in")                                  # a link into it
    side = made.linked(one, base / "side")                                   # a worktree
    away = made.linked(made.bare(base / "store.git", one), base / "away")    # one of a repository with no files
    hub = base / "hub"                                                       # the same, kept in the project's folder
    hub.mkdir(), made.bare(hub / ".bare", one)                               # the repository
    made.put(hub / ".git", "gitdir: ./.bare\n")                              # named by the project's folder
    inner = made.held(made.plain(base / "outer"), one)                       # a submodule
    within = made.bare(base / "project", one)                                # a repository that holds its own worktrees
    part = base / "part"                                                     # a clone of a part, its files there
    made.git(base, "-c", "uploadpack.allowFilter=true", "clone", "-q", "--filter=blob:none", one.as_uri(), str(part))
    return {"a repository": one, "a folder below its top": one / "sub" / "deep", "through a link": base / "way-in" / "deep",
            "a worktree": side, "a worktree of a bare repository": away, "one beside a hidden bare one": made.linked(
                hub, hub / "trunk"), "a submodule": inner, "a worktree of a submodule": made.linked(inner, base / "far"),
            "a worktree in its bare repository": made.linked(within, within / "trunk"),
            "a clone of a part": part}                                       # nothing of anybody else's


def test_every_ordinary_checkout_is_found_as_git_finds_it_and_is_harmless(one):
    """The top, the git directory and the shared one are git's own answers; nothing closes, and each git directory
    names its checkout back."""
    # Catches: a form of checkout that is not found, or found elsewhere, or closed although nobody wrote in it.
    base, repo = one                                                         # the real git's work
    for what, folder in ordinary(base, repo).items():                        # each of them
        assert find(folder) == Place(*by_git(folder), mutual=True, bare=False, closes=None), what  # as git says


def test_where_git_finds_no_checkout_there_is_none(one):
    """Outside any repository, in a git directory, in a repository that has no files, in a folder that is gone, and
    where a `.git` leads nowhere: none, or one that says that it has no files."""
    # Catches: git's own folders listed as a checkout, a `.git` that is a stray file passed over for the one above.
    base, repo = one                                                         # the real git's work
    made.linked(repo, base / "side")                                         # so that there is a worktree's directory
    store, stray = made.bare(base / "store.git", repo), repo / "stray"       # no files; a folder of the checkout
    stray.mkdir(), made.put(stray / ".git", "gitdir: ../nowhere\n")          # git stops with an error
    nowhere = [base, base / "gone", repo / ".git", repo / ".git" / "refs", repo / ".git" / "worktrees" / "side",
               store, store / "refs", stray]                                 # each for its own reason
    assert [find(folder) for folder in nowhere] == [None] * len(nowhere)     # none
    for text in ("", "gitdir:../.git\n", "hello\n", "gitdir: \n", "gitdir: ../.git\0/x\n", "gitdir: " + "x/" * 5000):
        made.put(stray / ".git", text)                                       # no path, or not one git takes
        assert find(stray) is None, repr(text[:20])                          # not the checkout above
    hub = base / "hub"                                                       # a project's folder that names a bare one
    hub.mkdir(), made.bare(hub / ".bare", repo), made.put(hub / ".git", "gitdir: .bare\n")  # beside its repository
    assert find(hub).bare and find(hub / ".bare") is None                    # it says so; and git's own folder


def test_a_folder_that_only_has_the_name_is_passed_over(one):
    """A `.git` that is no git directory, and a repository with no `.git`, are ordinary folders of the checkout above."""
    # Catches: a hidden repository taken for the checkout of the files a session read; an empty `.git` for one.
    base, repo = one                                                         # the real git's work
    (repo / "empty" / ".git").mkdir(parents=True)                            # the name alone
    half = repo / "half" / ".git"                                            # all of it but what git looks at first
    (half / "objects").mkdir(parents=True), (half / "refs").mkdir()          # no `HEAD`
    inside = made.hidden(repo, made.Trap(base))                              # a git directory's files, in plain sight
    for folder in (repo / "empty", repo / "half", inside):                   # each an ordinary folder
        assert (find(folder).top, find(folder).closes) == (form(repo), None)  # of the checkout above, as it is
    made.put(half / "HEAD", "hello\n")                                       # one that names nothing
    assert find(repo / "half").top == form(made.git(repo / "half", "rev-parse", "--show-toplevel")) == form(repo)  # as git


def closing(repo, base, how) -> "tuple[object, str]":
    """An ordinary checkout changed in the one way `how`: the folder, and what is said of it."""
    git_dir, config = repo / ".git", "config"                                # its own
    if how == "a program in the settings":                                   # named in it
        made.setting(git_dir, '[filter "x"]\n\tclean = made-up\n')
        return repo, "filter.x.clean (config)"
    if how == "settings read from elsewhere":                                # not looked at
        made.setting(git_dir, "[include]\n\tpath = /made/up\n")
        return repo, "include.path (config)"
    if how == "files looked for elsewhere":                                  # not this folder
        made.setting(git_dir, f"[core]\n\tworktree = {base.as_posix()}\n")
        return repo, "core.worktree (config)"
    if how == "files looked for here, by a whole path":                      # git writes a relative one
        made.setting(git_dir, f"[core]\n\tworktree = {repo.as_posix()}\n")
        return repo, "core.worktree (config)"
    if how == "a line git refuses":                                          # nor is what follows it
        made.setting(git_dir, "[core\n", config)
        return repo, f"config, line {len((git_dir / config).read_text().splitlines())}"
    if how == "too long":                                                    # never judged by a part
        made.setting(git_dir, "# made up\n" * (SETTINGS_MAX // 10 + 1))
        return repo, "config cannot be read"
    if how == "a pipe":                                                      # nobody writes to it
        os.remove(git_dir / config), os.mkfifo(git_dir / config)
        return repo, "config cannot be read"
    if how == "objects of another repository":                               # borrowed
        made.put(git_dir / "objects" / "info" / "alternates", "/made/up\n")
        return repo, "objects/info/alternates"
    if how == "settings of the worktree":                                    # beside the repository's
        made.setting(git_dir, "[core]\n\tpager = made-up\n", "config.worktree")
        return repo, "core.pager (config.worktree)"
    if how.endswith("a link"):                                               # to what stood there: the same, to look at
        name = how.removesuffix(" is a link")                                # one of git's own names
        there = repo / name if name == ".git" else git_dir / name            # where it stands
        (git_dir / "config.worktree").touch(), made.put(git_dir / "commondir", ".\n")  # all there
        (git_dir / "objects" / "info" / "alternates").touch()                # none, but the file is
        there.rename(base / "kept"), made.link(base / "kept", there)         # moved, and named by a link
        return repo, how                                                     # said by its name
    if how == "a path that is another one for each program":                 # the same place, through this process
        git_dir.rename(base / "store")                                       # kept beside
        made.put(repo / ".git", f"gitdir: /proc/{os.getpid()}/cwd/store\n")
        return repo, how                                                     # wherever it leads
    if how == "git's own mark above":                                        # where its list of folders is parted
        return made.plain(base / f"a{os.pathsep}b" / "c"), f"the {os.pathsep} in its path"
    if how == "a repository with no .git":                                   # a second one, by the names of its files
        for name in ("HEAD", "objects", "refs"):                             # what makes a git directory
            made.put(repo / name, "made up\n")                               # in plain sight, whatever they are
        return repo, how
    if how == "a directory shared otherwise":                                # not as a worktree shares one
        other = made.plain(base / "other")
        made.put(git_dir / "commondir", f"{other.as_posix()}/.git\n")
        return repo, "commondir"
    claimed = base / "claims"                                                # a folder that says it is `repo`
    claimed.mkdir(), made.put(claimed / ".git", f"gitdir: {git_dir.as_posix()}\n")
    return claimed, "a git directory outside the folder"


LINKED = [f"{name} is a link" for name in (".git", "HEAD", "commondir", "config", "config.worktree", "objects", "refs",
                                           "objects/info", "objects/info/alternates", "index")]  # looked at, or written
SOMEWHERE = [how for how, there in (("a pipe", hasattr(os, "mkfifo")),       # what only some hosts have
                                    ("a path that is another one for each program", os.path.isdir("/proc/self/cwd"))) if there]


@pytest.mark.parametrize("how", ["a program in the settings", "settings read from elsewhere", "files looked for elsewhere",
                                 "files looked for here, by a whole path", "a line git refuses", "too long",
                                 "objects of another repository",
                                 "settings of the worktree", "git's own mark above", "a directory shared otherwise",
                                 "a repository with no .git", "a folder that claims another's", *SOMEWHERE, *LINKED])
def test_what_is_not_known_to_be_harmless_is_said(how, one, monkeypatch):
    """One thing in an ordinary checkout: it is still found, and the thing is named, with its file."""
    # Catches: each of the ways left out, so that git would be asked there; a pipe opened for ever; a link that leads the
    # app to one file and git, which stands in another folder, to another.
    base, repo = one                                                         # the real git's work
    monkeypatch.chdir(base)                                                  # where this process stands
    folder, said = closing(repo, base, how)                                  # changed
    found = find(folder)                                                     # as looked at
    assert (found.top, found.closes) == (form(folder), said)                 # found, and closed


def test_a_folder_that_claims_a_worktree_is_not_named_back(one):
    """A folder whose `.git` names the git directory of another's worktree, or shares another's: found, of that
    repository, not mutual, and closed. A worktree that was moved is so too until it is repaired; one added with relative
    paths is mutual."""
    # Catches: a stranger's folder taken for a worktree of the session's repository by its own word.
    base, repo = one                                                         # the real git's work
    side = made.linked(repo, base / "side")                                  # a real one
    inner = made.held(made.plain(base / "outer"), repo)                      # and a submodule
    claims, other = base / "claims", base / "other"                          # and two that say that they are it
    other.mkdir(), made.put(other / ".git", f"gitdir: {base.as_posix()}/outer/.git/modules/libs/one\n")  # the submodule's
    assert find(inner).mutual and find(other).common == find(inner).common   # one repository
    assert not find(other).mutual and find(other).closes == "a git directory outside the folder"  # and one checkout
    claims.mkdir(), (claims / ".git").write_bytes((side / ".git").read_bytes())  # the same word
    assert find(side).mutual and not find(claims).mutual and find(claims).common == find(side).common  # one of two
    assert find(side).closes is None and find(claims).closes == "a git directory outside the folder"  # and not asked
    shares = made.plain(base / "shares")                                     # one with a git directory of its own
    made.put(shares / ".git" / "commondir", f"{repo.as_posix()}/.git\n")     # that says whose the rest is
    assert (find(shares).common, find(shares).mutual) == (form(repo / ".git"), False)  # it says so, and nobody else
    back = repo / ".git" / "worktrees" / "side" / "gitdir"                   # what the repository says of it
    made.put(back, "../../../../side/.git\n")                                # relative, from its own place
    assert find(side).mutual                                                 # it, still
    side.rename(base / "moved")                                              # by hand
    assert not find(base / "moved").mutual and find(base / "moved").closes == "a git directory outside the folder"
    made.git(base / "moved", "worktree", "repair")                           # as git says to
    assert find(base / "moved").mutual and find(base / "moved").closes is None  # it, again


C, D = "C:/Users/made/app", "D:/work/other"                                  # two checkouts there
AWAY = ["//far/share/x", "\\\\far\\share\\x", "//./pipe/x", "\\\\.\\pipe\\x", "\\\\?\\UNC\\far\\share\\x", "/c/work", "\\work",
        "C:work", "NUL", "../a.txt:s", "x./y", "//?/C:/Users/made/app/../../../..//far/x"]  # a path of one is looked up


@pytest.mark.parametrize("text", AWAY)
def test_a_path_on_another_computer_is_never_looked_up(text):
    """The third host: a `.git`, a `commondir` and a worktree's `gitdir` that name a share, a device, a stream or a path
    of the current drive. There is no checkout, and the disk was asked about nothing but the folder's own files."""
    # Catches: a look at what a stranger's file names, which is a connection in the person's name.
    fs = ThirdFs(C)                                                          # the made-up disk; `asked` holds each look
    fs.add_file(f"{D}/.git", f"gitdir: {text}\n")                            # one that names it
    store = fs.add_checkout("C:/one")                                        # an ordinary one
    fs.add_file(f"{store}/commondir", f"{text}\n")                           # that says it shares it
    own = fs.add_worktree("C:/side", fs.add_checkout(C))                     # and a worktree
    fs.add_file(f"{own}/gitdir", f"{text}/.git\n")                           # that says it is there
    assert find(D, fs, WINDOWS) is None and find("C:/one", fs, WINDOWS) is None  # nothing to follow
    assert not find("C:/side", fs, WINDOWS).mutual                           # of the repository, and not named back
    known = ("C:/one", "C:/side", C, D)                                      # the folders that are there
    assert all(path.startswith(known) or known[0].startswith(path) for path in fs.asked), fs.asked  # and nothing else


def test_a_link_in_a_git_directory_is_never_followed():
    """The third host: the settings are a link to another computer's file. The folder is closed, and the disk was asked
    only what the name itself is."""
    # Catches: a file of a git directory opened by its name, through whatever link it is.
    fs = ThirdFs("C:/one")                                                   # the made-up disk; `asked` holds each look
    config = f"{fs.add_checkout('C:/one')}/config"                           # an ordinary one
    del fs.files[fs._abs(config)]                                            # but for its settings
    fs.add_link(config, "//far/share/config")                                # which are out there
    assert find("C:/one", fs, WINDOWS).closes == "config is a link"          # not taken for none
    assert fs.asked.count(config) == 1                                       # looked at, and left


@pytest.mark.parametrize("name, said", [(".git/HEAD", None), (".git/config", "config cannot be read")])
def test_nothing_is_fetched_for_a_look_nobody_asked_for(name, said):
    """The third host, a repository in a folder that a cloud service keeps: a file of its git directory whose text is not
    on the disk is not read. Without its `HEAD` it is no checkout; without its settings it is a closed one."""
    # Catches: a session's list of folders that fetches files one by one, or waits for a network that is not there.
    fs = ThirdFs(C)                                                          # the made-up disk
    fs.add_checkout("C:/one")                                                # an ordinary one
    fs.elsewhere.add(fs._abs(f"C:/one/{name}"))                              # but for this file
    found = find("C:/one", fs, WINDOWS)                                      # as the app looks by itself
    assert (found and found.closes, fs.fetched) == (said, [])                # said, and nothing came
    side = fs.add_worktree("C:/side", fs.add_checkout("C:/two"), "side")     # a worktree beside another
    fs.elsewhere.add(fs._abs("C:/side/.git"))                                # the file that says whose
    assert find("C:/side", fs, WINDOWS) is None and fs.fetched == [], side   # the same


def test_the_third_host_finds_its_own(tmp_path):
    """There too: a checkout, a worktree on another drive, a submodule, whatever the case and the slashes git wrote."""
    # Catches: a drive's root, or a `\\`, that ends the search; `;` not the mark of that host's lists.
    fs = ThirdFs(C)                                                          # the made-up disk
    common = fs.add_checkout(C, "[core]\n\tbare = false\n\tsymlinks = false\n\tignorecase = true\n")  # as git writes
    fs.add_worktree(D, common, "other"), fs.add_dir(f"{D}/src")              # one of it, on another drive
    fs.add_file(f"{common}/worktrees/other/gitdir", "d:/work/OTHER/.git\n")  # spelled another way
    assert find(f"{D}/src", fs, WINDOWS) == Place(D, f"{common}/worktrees/other", common, True, False, None)
    inner = fs.add_checkout(f"{C}/libs/one", "[core]\n\tworktree = ../../../../libs/one\n", "../../.git/modules/libs/one")
    assert find(f"{C}/libs/one", fs, WINDOWS) == Place(f"{C}/libs/one", f"{C}/.git/modules/libs/one",
                                                       f"{C}/.git/modules/libs/one", True, False, None), inner
    fs.add_checkout("C:/a;b/c"), fs.add_checkout("C:/a:b/c")                 # the mark, and one that is none there
    assert find("C:/a;b/c", fs, WINDOWS).closes == "the ; in its path"       # said


def unmarked(folder, fs=None, host=hosted.name()) -> bool:
    """Whether git may come to a repository with no `.git` from `folder`."""
    return asyncio.run(GitPlaces(fs or hosted.fs()).unmarked(form(folder), host))  # one look


def test_the_third_host_is_looked_through_up_to_its_drives_root():
    """From a folder of no repository each one above it is looked at; the drive's root is the last of them."""
    # Catches: a look that goes on over a drive's root, which there is a place in whatever folder the app stands.
    fs = ThirdFs(C)                                                          # it takes whole paths only
    fs.add_dir("D:/none/deeper")                                             # no `.git` on the way up
    assert find("D:/none/deeper", fs, WINDOWS) is None and not unmarked("D:/none/deeper", fs, WINDOWS)  # nothing found
    for name in ("HEAD", "objects", "refs"):                                 # what makes a git directory
        fs.add_file(f"D:/{name}")                                            # in the root itself
    assert unmarked("D:/none/deeper", fs, WINDOWS)                           # seen from below


def refused(folder) -> bool:
    """Whether the real git, told to take none without a `.git`, stops there for that reason."""
    said = made.tried(folder, "-c", "safe.bareRepository=explicit", "rev-parse", "--git-dir")  # as the app's reader says
    return said.returncode != 0 and "safe.bareRepository" in said.stderr     # by its words


def test_a_repository_with_no_git_is_seen_on_the_way_up(one):
    """A folder that holds a git directory's files in plain sight, and any folder below it, whatever these files say: git
    from 2.38 on refuses each. No checkout is taken for one, nor a folder outside any, whatever its files are named."""
    # Catches: one that an older git would obey, because a `HEAD`, a link or a stray `.git` looks odd to the app; a person's
    # own checkout closed for a file named as one of git's.
    base, repo = one                                                         # the real git's work
    places = ordinary(base, repo)                                            # the checkouts a person has
    hidden = made.hidden(places["a clone of a part"], made.Trap(base))       # in one of them
    shares = places["a clone of a part"] / "shares"                          # one that has the rest elsewhere
    shares.mkdir(), made.put(shares / "HEAD", "ref: refs/heads/main\n")      # a name of its own
    made.put(shares / "commondir", f"{repo.as_posix()}/.git\n")              # and whose it is
    linked = made.bare(base / "linked", repo)                                # one whose `HEAD` is a link
    (linked / "HEAD").rename(linked / "refs" / "there"), os.symlink("refs/there", linked / "HEAD")  # which git follows
    stray = made.bare(base / "stray", repo)                                  # and one with a `.git` that leads nowhere
    os.symlink("nowhere", stray / ".git"), os.symlink("nowhere", hidden / "refs" / ".git")  # so that git goes on
    for folder in (hidden, hidden / "refs", shares, linked, stray, base / "store.git", base / "hub" / ".bare" / "objects"):
        assert unmarked(folder), folder                                      # seen
        assert refused(folder) or made.version() < (2, 38), folder           # and git knows it as one
    for name in ("sub/HEAD", "sub/refs", "sub/deep/objects", "sub/deep/refs", "sub/deep/commondir"):  # some of the names,
        made.put(repo / name, "mine\n")                                      # in folders of a checkout: a person's files
    for name in ("HEAD", "objects", "refs"):                                 # all of them, beside a `.git`,
        made.put(places["a worktree"] / name, "mine\n")                      # which git takes first
    outside = [base, base / "gone", repo / "sub"]                            # nothing there; nothing at all; those
    for what, folder in (*places.items(), *((str(folder), folder) for folder in outside)):  # each of them
        assert not unmarked(folder), what                                    # asked as ever
        assert not folder.exists() or not refused(folder), what              # as git does


@pytest.mark.parametrize("shut", [False, True], ids=["a file", "a folder nobody may enter"])
def test_a_git_that_git_passes_over_is_no_checkout(shut, one):
    """A `.git` whose `objects` git cannot go into: git looks further, for a git directory's files beside it, then in the
    folder above. So does the app."""
    # Catches: such a one taken for a checkout's, so that an older git is run for the repository behind it.
    base, repo = one                                                         # the real git's work
    behind = made.bare(base / "behind", repo)                                # git's files in plain sight
    for folder in (behind, behind / "sub"):                                  # beside it, and above it
        made.half(folder, shut)                                              # one more
        passed = not made.takes(folder)                                      # git's own word
        assert passed or hosted.name() == WINDOWS or os.geteuid() == 0       # where git does not ask; for whom none is shut
        assert (find(folder) is None, unmarked(folder)) == (passed, passed)  # the same
