"""A checkout in a folder kept in the cloud, as OneDrive keeps a person's Documents: what the app reads there, and that
nothing is fetched which nobody opened. The folder is made by the system's own calls (`cloud.py`), and the checks answer
for its files. On a machine that is thrown away afterwards: OneDrive itself is not there."""
import asyncio                                                               # the reader, the app
import json                                                                  # answers, as part of the report
import os                                                                    # an older file
import subprocess                                                            # git; the PC's own look
import sys                                                                   # this interpreter
import time                                                                  # how old

import pytest                                                                # one world a check

from ade.adapters.windows import files                                       # under test
from tests.windows.cloud import Cloud                                        # the folder
from tests.windows.lab_app import GIT, ROOT, shown, world                    # noqa: F401 the app; a person's folders

HOUR_S = 3600                                                                # older than what git has written since
AWAY = "later.txt: could not be read (it is kept online, and could not be fetched)"  # what a person reads
LOOK = """import sys
from tests.windows import real_places
real_places.place = lambda number: sys.argv[1]
real_places.test_a_folder_of_the_persons_own_is_read_as_any_other("Documents")"""  # as if it were their Documents


@pytest.fixture
def kept(world, tmp_path):                                                   # noqa: F811 the app's own fixture
    """`world` with its checkout in such a folder: `a.txt` changed and `here.txt` new, both here; `sub/b.py` committed,
    its text off the disk since; `later.txt` and `sub/more.txt` new and never fetched."""
    root = tmp_path / "home" / "Kept"                                        # what a person has in the cloud
    root.mkdir()                                                             # empty
    cloud = Cloud(root)                                                      # answered for by this process
    with cloud.connected():                                                  # until the check has ended
        app, sub = cloud.folder("app"), cloud.folder("app/sub")              # the checkout, and a folder in it
        (app / "a.txt").write_text("one\ntwo\n", "utf-8"), (sub / "b.py").write_text("x = 1\n", "utf-8")
        for path in (app / "a.txt", sub / "b.py"):                           # git reads a file again that is as new as
            os.utime(path, (time.time() - HOUR_S,) * 2)                      # its own list: these are older
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "made up")):  # one commit
            subprocess.run([*GIT, *args], cwd=app, check=True, capture_output=True)
        (app / "a.txt").write_text("one\nTWO\n", "utf-8"), (app / "here.txt").write_text("here\n", "utf-8")  # changes
        cloud.freed("app/sub/b.py")                                          # the system needed the room
        cloud.file("app/later.txt", "1\n2\n"), cloud.file("app/sub/more.txt", "3\n")  # by name only
        cloud.fetched.clear()                                                # from here on
        yield {**world, "app": app}, cloud                                   # used


def test_nothing_is_fetched_before_a_file_is_read(kept):
    # Catches: a listing, a look at a path or the question itself that brings a file down from the cloud; a file there
    # that cannot be read, or is fetched twice; or a folder refused for its mark, which this process sees: it keeps the
    # folder. The app does not see it (`cloud.py`), and is asked below.
    world, cloud = kept                                                      # noqa: F811 the folders
    app, reader = world["app"].as_posix(), files.WinFsReader()               # as the app writes it; under test
    run = lambda call, *given: asyncio.run(getattr(reader, call)(*given))    # noqa: E731 one loop a call
    for call, *given in (("list_dir", app, app), ("list_dir", f"{app}/sub", app), ("list_folders", app),
                         ("folders_holding", app, "more.txt", 9), ("resolve", f"{app}/later.txt"),
                         ("away", f"{app}/later.txt"), ("away", f"{app}/here.txt"), ("away", f"{app}/sub/b.py")):
        answer = run(call, *given)                                           # asked
        print(f"{call} {[str(one).replace(app, '…') for one in given]}: {str(answer).replace(app, '…')}; fetched "
              f"{cloud.fetched}")                                            # part of the answer
        assert cloud.fetched == [], call                                     # by its name alone
    assert [run("away", f"{app}/{name}") for name in ("later.txt", "here.txt", "sub/b.py")] == [True, False, True]
    assert run("read_text", f"{app}/later.txt", 99) == ("1\n2\n", False)     # a person opens it
    assert run("read_text", f"{app}/later.txt", 99)[0] == "1\n2\n" and len(cloud.fetched) == 1  # fetched once
    assert run("away", f"{app}/later.txt") is False                          # it is here from now on
    assert run("read_bytes", f"{app}/sub/b.py", 3) == (b"x =", True) and len(cloud.fetched) == 2  # its start alone


def test_the_look_at_the_persons_own_folders_says_what_it_sees_and_fetches_nothing(kept):
    # Catches: the check for a person's own PC wrong about such a folder, or one that brings their files down. It runs
    # as a program of its own, as there: one that keeps the folder, as this process does, sees more of it.
    world, cloud = kept                                                      # noqa: F811 the folders
    ran = subprocess.run([sys.executable, "-c", LOOK, str(world["app"])], cwd=ROOT, capture_output=True, text=True)
    print(ran.stdout, ran.stderr)                                            # part of the answer
    assert ran.returncode == 0 and "Documents: kept in the cloud, " in ran.stdout  # as it is
    assert "1 of 3 files are in the cloud alone" in ran.stdout and cloud.fetched == []  # and stays


async def used(world, cloud) -> None:                                        # noqa: F811 the folders
    """The app over that checkout: everything it does by itself, then what a person opens."""
    async with shown(world) as page:                                         # its page
        answer = await page.do("start", folder=str(world["app"]), prompt="say hello")  # their first session
        assert answer["ok"], (answer, page.seen())                           # started
        await page.until("the session drawn", lambda: b"claude: hello" in page.term.screen)  # attached by itself
        await page.do("tab", tab="diff")                                     # its checkout
        listed = lambda: {one["path"]: one for name in ("first", "second") for one in  # noqa: E731
                          (page.state["panels"]["diff"] or {}).get(name, [])}  # each file of the Diff tab
        await page.until("the changes listed", lambda: "later.txt" in listed())  # by name
        print("diff:", json.dumps(listed()))                                 # part of the answer
        assert sorted(listed()) == ["a.txt", "here.txt", "later.txt", "sub/more.txt"]  # `sub/b.py` has none
        assert [listed()[name]["counts"] for name in ("here.txt", "later.txt")] == [{"added": 1, "removed": 0}, None]
        key = page.state["rows"][0]["key"]                                   # the session
        print("files:", await page.do("ls", session=key, path="sub"))        # a folder opened in Files
        for text in ("later.txt", "sub/more.txt", "more.txt", "sub/b.py"):   # each path the pointer passes over
            print("hover:", text, await page.do("link", text=text))          # what a click would do
        (world["app"] / "new.txt").write_text("new\n", "utf-8")              # the session writes one
        await page.until("a new file seen", lambda: "new.txt" in listed())   # by itself
        await asyncio.sleep(3)                                               # the watcher, and the list's own readings
        assert cloud.fetched == []                                           # nobody opened anything
        await page.do("open-file", path="later.txt")                         # a click
        text = await page.do("file", session=key, path="later.txt")          # what the pane asks for
        print("opened:", text, cloud.fetched)                                # part of the answer
        assert text["ok"] and [one[:2] for one in cloud.fetched] == [("app/later.txt", "python.exe")]  # that one, once
        await page.until("its lines counted", lambda: listed()["later.txt"]["counts"] == {"added": 2, "removed": 0})
        print("a diff:", await page.do("file-diff", session=key, path="sub/more.txt"))  # another one, unfolded
        assert [one[0] for one in cloud.fetched] == ["app/later.txt", "app/sub/more.txt"]  # and no other


def test_the_app_fetches_what_a_person_opens_and_nothing_else(kept):
    # Catches: a person's files brought down one after the other because the app looks at the checkout by itself; or a
    # checkout there that is not shown as any other.
    asyncio.run(used(*kept))                                                 # step by step


def test_a_file_that_cannot_be_fetched_is_said_in_words(kept):
    # Catches: «invalid argument» for a person without a network, whose files are there by name.
    world, cloud = kept                                                      # noqa: F811 the folders
    async def asked(name: str) -> dict:
        """The file opened in the app."""
        async with shown(world) as page:                                     # its page
            assert (await page.do("start", folder=str(world["app"]), prompt="say hello"))["ok"]  # a session there
            await page.until("its row", lambda: page.state["rows"])          # listed
            cloud.gone()                                                     # who keeps the folder does not run now
            return await page.do("file", session=page.state["rows"][0]["key"], path=name)  # its answer
    answer = asyncio.run(asked("later.txt"))                                 # one that is away
    print(answer)                                                            # part of the answer
    with pytest.raises(OSError) as plain:                                    # as the system says it by itself
        (world["app"] / "later.txt").read_bytes()                            # without the app
    print("without the app:", repr(plain.value))                             # part of the answer
    assert not answer["ok"] and AWAY in json.dumps(answer, ensure_ascii=False)  # the app's words
