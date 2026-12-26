"""The app built and used as a person's, on a machine of the lab: `python tests/native/lab_packaged.py [--folder]
[--packages | --release] [--closing | --added | --met | --begins]`, from the repository's root. It builds with
`packaging/native.py`, puts a made-up Claude Code and a checkout in the account's home, and tells the story of this system
(`story_windows.py`, `story_macos.py`). What it says, its pictures and the build's own words are in `out/`; the built app
is not, but for `--packages`, which puts what a person is given there, and `--release`, which does the same with the
packages of a release (`tools/ci_native.sh`). `--folder` uses the unpacked app and makes no installer (the third host's
alone). Three parts can be told alone, in the unpacked app: `--closing`, what the app asks before it ends work; `--added`,
the number on the app's icon, a session in a window of its own, one that leads; `--met`, on the third host, what people met on their
own computers, and `--begins`, a start that still asks as the app closes. An app that nobody is given is built to look for a newer version on this machine, which announces one; a
person's is built without, and a release's asks where the project publishes.

It writes in the account's own folders and takes its keyboard, its mouse and its screen: it runs on a machine that is
thrown away afterwards and refuses any other. Exit code 0 when every step went."""
from __future__ import annotations

import argparse                                                              # the command line
import json                                                                  # the product's file
import os                                                                    # whether this is such a machine; which system
import re                                                                    # the sums of Node's runner
import shutil                                                                # the packages, brought back
import subprocess                                                            # the build
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files

ROOT = Path(__file__).resolve().parents[2]                                   # the repository's root
sys.path[0] = str(ROOT)                                                      # `ade` and `tests`, in the place of this folder
from ade.adapters import hosted                                              # noqa: E402  the app's folders here
from tests.native import announced, world                                    # noqa: E402  a newer version; the person's things
from tests.native.said import NotSo, Story                                   # noqa: E402  what a run says
from tests.unit.native_scripts import systems                                # noqa: E402  the build's table

OUT, BUILT = ROOT / "out", ROOT / "packaging" / "out" / "native"             # what is brought back; what is built
BUILD_S = 780.0                                                              # the build, at most: a little under the lab's


def built(story: Story, folder_only: bool, given: bool, feed: "announced.Feed | None", release: bool) -> bool:
    """The app, built as a person who has this repository builds it, as a `release`, or with the test's `feed`; its words
    in `out/build.txt`. Packages that nobody is `given` are packed quickly: the same files, a larger installer, six
    minutes less of a paid machine."""
    env = os.environ if given else {**os.environ, "ELECTRON_BUILDER_COMPRESSION_LEVEL": "1"}  # the builder's own name
    with story.step("the app is built on this machine"):                     # nothing else can be said without it
        how = ["--folder"] if folder_only else ["--feed", feed.address] if feed else []  # which kind of build
        how += ["--release"] if release else []                              # the packages of a tag
        words = [sys.executable, str(ROOT / "packaging" / "native.py"), *how]  # one script
        with open(OUT / "build.txt", "wb") as said:                          # no pipe that a grandchild could hold open
            code = subprocess.run(words, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT,
                                  timeout=BUILD_S).returncode                # as long as it takes
        lines = (OUT / "build.txt").read_text(encoding="utf-8", errors="replace").splitlines()  # what it said
        if code:                                                             # not whole
            raise NotSo("\n".join(lines[-25:]))                              # its reasons
        story.fact("the build says", lines[-1])                              # «whole»
        return True                                                          # there is an app
    return False                                                             # said above


def kept(packages: Path, folder: Path, feed: str) -> None:
    """What a person is given, its sums, and the file named `feed`, for which the installed copies ask, in `folder`, which
    is brought back; not the unpacked app, nor what the builder wrote for itself."""
    folder.mkdir(parents=True, exist_ok=True)                                # one place
    sums = (packages / "SHA256SUMS").read_text(encoding="utf-8")             # a line for each package
    for name in ("SHA256SUMS", *(line.split("  ", 1)[1] for line in sums.splitlines()), feed):  # by their names
        if (packages / name).is_file():                                      # an app that asks no feed has no file of one
            shutil.copy2(packages / name, folder / name)                     # as it is


def apart(story: Story) -> None:
    """The commands `haides` that the lab put on this machine with the checkout, out of the way: a person has the app
    alone, and in its Shell the word is the app's."""
    moved = []                                                               # where they were
    while (found := shutil.which("haides")) and len(moved) < 9:              # each folder of the PATH may have one
        os.replace(found, f"{found}.lab")                                    # under another name
        moved.append(found)                                                  # said
    story.fact("the checkout's own command, put aside", moved)               # by its place


def units_checked(story: Story) -> None:
    """The window's own unit checks (`shell/test/unit/`), by this machine's Node: they read paths as this system writes
    them."""
    with story.step("the window's unit checks pass on this system"):         # Electron is not in them
        words = [shutil.which("node"), "--test", "--test-reporter=tap", "test/unit/*.test.js"]  # as `npm test`
        with open(OUT / "units.txt", "wb") as said:                          # whole
            code = subprocess.run(words, cwd=ROOT / "shell", stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT,
                                  timeout=300).returncode                    # half a minute
        lines = (OUT / "units.txt").read_text(encoding="utf-8", errors="replace").splitlines()  # what it said
        story.fact("the window's unit checks", [line for line in lines if re.match(r"# (tests|pass|fail) ", line)])  # its sums
        if code:                                                             # one of them
            raise NotSo("\n".join(line for line in lines if line.startswith("not ok")))  # by name


def halves_asked(story: Story, *checks: str) -> None:
    """The desktop's halves against this system, by their own checks: no other run takes these, they open windows."""
    with story.step("the desktop's halves, asked of this system"):           # an address, a file, a folder, the fonts
        words = [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", *checks]  # by their names
        with open(OUT / "desktop.txt", "wb") as said:                        # no pipe that a window they open could hold
            code = subprocess.run(words, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT,
                                  timeout=400).returncode                    # one after the other
        story.fact("the halves", (OUT / "desktop.txt").read_text(encoding="utf-8", errors="replace")[-3000:])  # its end
        if code:                                                             # one of them
            raise NotSo("see out/desktop.txt")                               # in its own words


def third(story: Story, made: world.World, folder_only: bool, part: str) -> None:
    """The third host's story: the unpacked app, or the installed one and its installer."""
    from tests.native import story_windows                                   # it loads on that system alone
    product = json.loads((ROOT / "product.json").read_text(encoding="utf-8"))  # the names
    if folder_only or part:                                                  # as it was built
        place = story_windows.Place.of(BUILT / "packages" / "win-unpacked", product["name"], product["slug"])  # there
        story_windows.run(story, place, made, OUT / "pictures", part)        # used
    else:                                                                    # as a person is given it
        story_windows.run_installed(story, BUILT / "packages", product, made, OUT / "pictures")  # installed, used, removed
        halves_asked(story, "tests/windows/lab_desktop.py")                  # last: they leave windows


def second(story: Story, made: world.World, _folder_only: bool, part: str) -> None:
    """The second host's story: what the system says of itself, the app from its image, the halves of its desktop."""
    from tests.native import facts_macos, story_macos                        # they load on that system alone
    product = json.loads((ROOT / "product.json").read_text(encoding="utf-8"))  # the names
    if part:                                                                 # the one there is, in the bundle as it was built
        return story_macos.run_short(story, next((BUILT / "packages").glob("*/*.app")), product, made, OUT / "pictures", part)
    with story.step("this system says what the halves rely on"):             # its manuals, its lists
        facts_macos.looked_up(story, OUT / "facts")                          # asked
    story_macos.run(story, BUILT / "packages", product, made, OUT / "pictures")  # installed, used
    halves_asked(story, "tests/macos/real_fonts.py", "tests/macos/lab_desktop.py")  # last: they leave windows


def main(argv: "list[str]") -> int:
    """Build, use, say."""
    if os.environ.get("GITHUB_ACTIONS") != "true":                           # somebody's own machine
        print("lab_packaged: only on a machine of the lab: it takes the screen and the account's own folders", file=sys.stderr)
        return 2                                                             # nothing was done
    words = argparse.ArgumentParser(description="The app built and used on a machine of the lab.")  # six flags
    words.add_argument("--folder", action="store_true", help="use the unpacked app: no installer is made")  # quicker
    words.add_argument("--packages", action="store_true", help="bring back what a person is given")  # once, at the end
    words.add_argument("--release", action="store_true", help="bring back the packages of a release")  # a tag's
    one = words.add_mutually_exclusive_group()                               # a part by itself: quickest
    one.add_argument("--closing", dest="part", action="store_const", const="closing", default="",
                     help="only what the app asks before it ends work")      # on either system
    one.add_argument("--added", dest="part", action="store_const", const="added",
                     help="only the number on the app's icon and a session's own window")  # on either system
    if sys.platform == "win32":                                              # no such part elsewhere
        one.add_argument("--met", dest="part", action="store_const", const="met", help="only what people met on theirs")
        one.add_argument("--begins", dest="part", action="store_const", const="begins",
                         help="only a start that still asks as the app closes")
    given, story = words.parse_args(argv), Story(OUT)                        # as asked; nothing said yet
    bare, back = given.folder or bool(given.part), given.packages or given.release  # no package is made; they are brought back
    if given.release and (bare or given.packages):                           # two kinds of build at once
        words.error("--release goes alone")                                  # said, and nothing was done
    units_checked(story)                                                     # quick, and nothing is built for them
    feed = None if bare or back else announced.Feed(systems.here().feed)     # answers from now on
    if not built(story, bare, back, feed, given.release):                    # no app
        return 1                                                             # said
    if back:                                                                 # to be kept, whatever comes after
        kept(BUILT / "packages", OUT / "packages", systems.here().feed)      # before the story: it may be cut off
    apart(story)                                                             # the app is alone on a person's machine
    made = world.prepared(Path.home(), hosted.env().app_dirs().config, feed, given.release)  # the person's things
    with story.step("the story is told to its end"):                         # what goes wrong between two steps is said as well
        {"win32": third, "darwin": second}[sys.platform](story, made, given.folder, given.part)  # this system's
    if (log := hosted.env().app_dirs().data / "haides.log").is_file():       # what it ran, how long each took
        shutil.copyfile(log, OUT / "haides.log")
    print((OUT / "SUMMARY.txt").read_text(encoding="utf-8"), flush=True)     # all of it once more
    return 0 if story.whole else 1                                           # every step went


if __name__ == "__main__":                                                   # run by its path
    sys.exit(main(sys.argv[1:]))                                             # its code
