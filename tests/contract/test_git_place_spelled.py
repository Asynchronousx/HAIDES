"""One folder, whatever it is called: through a link above it (a home that is one, the second host's `/var`), in other
letters where the disk minds no case, by a short name where the system gives one. What `adapters.git_place` finds is one
place, spelled as the disk has it and as git says it: a person's own checkout stays open and is known for theirs, a
stranger's stays closed. Over the real git, on this host's disk or a stand-in of that kind (`tests/contract/second_disk`)."""
import asyncio                                                               # the finder's coroutine
import ctypes                                                                # the third host's short names
import os                                                                    # its links

import pytest                                                                # parametrised cases

from ade.adapters import hosted                                              # this host's name
from ade.adapters.git_place import GitPlaces                                 # under test
from ade.adapters.git_reader import GitReader                                # never asked here
from ade.usecases._asked import Asked                                        # who decides
from tests.contract import made_repos as made                                # repositories, with the real git
from tests.contract.made_repos import form                                   # a path as the app has it
from tests.contract.real_rig import A, RealRig                               # the whole backend
from tests.contract.second_disk import disk, otherwise                       # a disk that minds no case; other letters
from tests.contract.test_git_place import by_git, ordinary                   # git's own answer; a person's checkouts

NAME = "Caf\u00e9 One"                                                       # a letter with an accent, and a blank


def short(path) -> str:
    """The short name the third host gives a path besides its own (`RUNNER~1`)."""
    room = ctypes.create_unicode_buffer(1024)                                # what it is written in
    assert ctypes.windll.kernel32.GetShortPathNameW(str(path), room, 1024)   # there is one, or the name itself
    return room.value                                                        # as the system says it


def ways(base) -> "dict[str, object]":
    """How else a path under `base` may be written on this host: its name, and what turns a path."""
    made.link(base, base.parent / "way in")                                  # a home that is a link, for one
    known = {"through a link": lambda path: str(path).replace(str(base), str(base.parent / "way in"), 1),
             "in other letters": otherwise}                                  # on a disk that minds no case
    if str(base).startswith("/private/"):                                    # the second host: `/var` is a link there
        known["from the system's own link"] = lambda path: str(path).removeprefix("/private")
    if os.name == "nt":                                                      # the third
        known["by its short name"] = short                                   # what its own variables are written with
    return known                                                             # each a way there


@pytest.fixture
def base(tmp_path, monkeypatch):
    """A folder with an accent and a blank in its name, its links followed; no person's settings."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    folder = tmp_path.resolve() / "Home" / NAME                              # as the disk has it
    folder.mkdir(parents=True)                                               # made
    return folder                                                            # every repository is in it


def test_an_ordinary_checkout_is_the_same_place_however_it_is_asked_for(base):
    """Each kind of checkout, asked for each way: the place that git itself names, and nothing closes it."""
    # Catches: a checkout taken for another one beside itself, a path that git, which asks the disk, says otherwise, a
    # folder of git's own taken for one of the checkout.
    there, checkouts = GitPlaces(disk(base.parent)), ordinary(base, made.plain(base / "one"))  # nine of them
    for how, turned in ways(base).items():                                   # each way
        for what, folder in checkouts.items():                               # to each
            found = asyncio.run(there.holding(form(turned(folder)), hosted.name()))  # as somebody asks
            assert (found.top, found.git_dir, found.common) == by_git(folder), (how, what)  # as git says
            assert found.mutual and found.closes is None, (how, what)        # a person's own
            if os.path.isdir(turned(folder)):                                # git can stand there on this host
                assert by_git(turned(folder)) == by_git(folder), (how, what)  # and says the disk's own spelling too
        inside = form(turned(base / "one" / ".git" / "refs"))                # a folder of git's own
        assert asyncio.run(there.holding(inside, hosted.name())) is None, how  # holds no files of a checkout


def test_what_git_wrote_of_a_path_in_another_way_leads_there_all_the_same(base):
    """A worktree and a submodule whose files name the folders another way than the disk, as when somebody added them by
    it: each is still named back, harmless, and the worktree is one of the session's repository."""
    # Catches: a person's own worktree closed, or judged as a stranger's, because of a home that is a link or a letter.
    fs, repo = disk(base.parent), made.plain(base / "one")                   # the disk; the session's repository
    side, inner = made.linked(repo, base / "side"), made.held(made.plain(base / "outer"), repo)  # two forms
    asked = Asked(GitReader(), GitPlaces(fs))                                # git is not asked
    asked.use_host(hosted.name)                                              # whose paths these are
    for how, turned in ways(base).items():                                   # each way
        way = lambda path: form(turned(path))                                # as git writes it
        own = repo / ".git" / "worktrees" / "side"                           # the worktree's git directory
        made.put(side / ".git", f"gitdir: {way(own)}\n"), made.put(own / "gitdir", f"{way(side)}/.git\n")  # both
        module = base / "outer" / ".git" / "modules" / "libs" / "one"        # the submodule's
        back = "../../../../Libs/ONE" if how == "in other letters" else "../../../../libs/one"  # from there
        made.git(module, "config", "--file", "config", "core.worktree", back)  # a relative one, as git writes it
        made.put(inner / ".git", f"gitdir: {way(module)}\n")                 # an old git wrote a whole one here
        for home in (form(repo), way(repo)):                                 # where the session is listed
            answer = asyncio.run(asked.may(form(side), home))                # as Files asks
            assert answer.ours and answer.place.closes is None, how          # one of its own
        answer = asyncio.run(asked.may(way(inner), form(repo)))              # another repository
        assert answer.place.mutual and answer.closed is None and not answer.ours, how  # harmless, and not its own


def test_a_strangers_folder_is_closed_however_it_is_asked_for(base):
    """A program in the settings, and a folder that says it is the session's worktree, asked for each way."""
    # Catches: a stranger's folder opened by another spelling, or taken for the session's own by one.
    fs, repo, trap = disk(base.parent), made.plain(base / "one"), made.Trap(base)  # the session's repository
    side, other = made.linked(repo, base / "side"), made.plain(base / "other")  # a real worktree; a stranger's folder
    made.filtered(other / ".git", trap)                                      # with a program
    claims = base / "claims"                                                 # and one that says it is the worktree
    claims.mkdir()                                                           # with a `.git` that is a file
    asked = Asked(GitReader(), GitPlaces(fs))                                # git is not asked
    asked.use_host(hosted.name)                                              # whose paths these are
    for how, turned in ways(base).items():                                   # each way
        answer = asyncio.run(asked.may(form(turned(other)), form(repo)))     # as Files asks
        assert (answer.ours, answer.closed) == (False, "filter.x.clean (config)"), how  # as ever
        made.put(claims / ".git", f"gitdir: {form(turned(repo / '.git' / 'worktrees' / 'side'))}\n")  # by its word
        answer = asyncio.run(asked.may(form(turned(claims)), form(repo)))    # as Files asks
        assert (answer.ours, answer.closed) == (False, "a git directory outside the folder"), how  # nobody's
        assert asyncio.run(asked.may(form(side), form(repo))).ours, how      # the real one is


def test_a_checkout_read_by_another_name_is_listed_once(base, monkeypatch):
    """The session reads files of its own checkout and of another one by other names. The switch of Files has its own
    checkout, and the other one once, as git says them; picked, it shows its changes."""
    # Catches: the session's own checkout offered a second time, one checkout twice, or closed for its spelling.
    async def body():
        home, other = made.plain(base / "home"), made.plain(base / "other")  # both ordinary
        rig = RealRig(monkeypatch, base, home, disk(base.parent))            # the backend
        others = [turned(folder / "a.txt") for turned in ways(base).values() for folder in (home, other)]  # each way
        rig.read(home / "a.txt", other / "a.txt", *others)                   # what the session read
        await rig.start()                                                    # selected
        assert await rig.rows() == [form(home), form(other)]                 # two, whatever they were called
        diff = await rig.looked_at(form(other))                              # picked, and read
        names = [entry["path"] for entry in (*diff["first"], *diff["second"])]  # its changes
        assert sorted(names) == ["a.txt", "b.txt"] and diff["notes"] == []   # are shown
        assert (await rig.call("file-diff", session=A, path="a.txt"))["ok"]  # and the lines of one
    asyncio.run(body())
