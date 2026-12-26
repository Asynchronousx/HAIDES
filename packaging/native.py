"""The app built natively, on the very system it is for: `python packaging/native.py [--out DIR] [--folder | --release |
--feed ADDRESS]`.

One path for the systems of `systems.py`; what differs is a value of the row, read by each step. In order:
1. the tools, each fetched by its pin and kept in the build's folder (`native_tools.py`): nothing is installed;
2. the program's icon from the approved set (`icon_files.py`), where the system has one;
3. the frozen backend, by the one recipe (`backend.spec`), at `<out>/dist/backend`;
4. the window's copy with its production dependencies, by the container's own step (`build_inside.app_copy`);
5. this system's third-party notices (`notices.py`), from the very packages that were frozen;
6. the app around both, by electron-builder with the shared configuration (`native_config.py`): the unpacked app and
   what a person is given at `<out>/packages`. Nothing is published. A disk image that alone could not be made is tried
   once more, from the app that is whole; without it the rest stays, is inspected, and is said to be there;
7. the inspection (`native_inspect.py`): the build is whole only when it finds nothing; then `SHA256SUMS`.

Only a `--release` names an update feed, the one its repository derives, and refuses what no release may ship: the
rules of the container's build (`build.say_product`, `build.for_release`). The window then tells a person of a newer
version and opens its page; it fetches nothing (`shell/updates.js`). `--feed http://127.0.0.1:<port>/…` names one on this
machine, for a test alone. Every other build names none, and its window never asks: a build for one person would announce
a release that may hold nothing for this system.

`--folder` stops at the unpacked app. The output is `packaging/out/native` unless `--out` names another folder: one
that is empty, or that an earlier build made. The packages the project releases today are built in their container
(`packaging/build.py`); this script changes nothing of theirs. Exit code 1 with every reason in words.
"""
from __future__ import annotations

import argparse                                                              # the command line
import json                                                                  # the builder's configuration
import subprocess                                                            # where the interpreter's packages lie
import sys                                                                   # the scripts beside this one; the exit code
from dataclasses import dataclass                                            # one build
from pathlib import Path                                                     # files

HERE = Path(__file__).resolve().parent                                       # packaging/
sys.path.insert(0, str(HERE))                                                # the scripts beside this one, by name
import build                                                                 # noqa: E402  the product's values
import build_inside                                                          # noqa: E402  the window's copy, the listing
import icon_files                                                            # noqa: E402  a program's icon
import native_inspect                                                        # noqa: E402  what the app must hold
import native_tools                                                          # noqa: E402  the tools
import notices                                                               # noqa: E402  the third-party notices
from native_config import NOTICES, REPO, Places, configuration, filled       # noqa: E402  the builder's configuration
from native_tools import BuildError, Tools, environment, ran, sha256         # noqa: E402  one command of the build
from systems import System, here                                             # noqa: E402  this system's row

MARK = ".haides-native"                                                      # in a build's folder: it is ours
ICONS = HERE / "icons"                                                       # the approved set
IMAGE = ".dmg"                                                               # a disk image: made on a volume that the
                                                                             # system must let go of again


@dataclass(frozen=True)
class Job:
    """One build: for which system, of which product, where, with what, and where its window looks for a newer one."""
    system: System                                                           # the row
    values: "dict[str, str]"                                                 # name, slug, version…
    places: Places                                                           # the folders
    tools: Tools                                                             # the programs
    feed: str = ""                                                           # a release's, a test's; none: it never looks

    @property
    def app(self) -> Path:
        """The unpacked app."""
        return self.places.packages / filled(self.system.folder, self.values)  # where the builder leaves it


def claimed(out: Path) -> Path:
    """`out` as this build's folder: made, or one an earlier build made; `BuildError` for any other that holds
    something, since folders in it are made again."""
    if out.is_dir() and any(out.iterdir()) and not (out / MARK).is_file():   # someone's
        raise BuildError(f"{out} holds files that no earlier build made: name an empty folder")  # nothing is touched
    out.mkdir(parents=True, exist_ok=True)                                   # the build's own
    (out / MARK).touch()                                                     # from now on
    return out                                                               # ready


def feed_named(system: System, values: "dict[str, str]", release: bool, test: str) -> str:
    """Where the window of this build looks for a newer version: a `release` at the place its repository derives, a
    `test` build at the address on this machine it was given, any other nowhere (""). `BuildError`, or the product's own
    error, for an address of another form and for a system whose packages are not made here."""
    if not release and not test:                                             # a build for one person
        return ""                                                            # its window never asks
    if release and test:                                                     # a release that asks this machine
        raise BuildError("--feed is for a test build only, never with --release")  # never
    if not system.feed:                                                      # the folder alone
        raise BuildError(f"no package is made for {system.name} here, so no update can be named: see packaging/build.py")
    return build.for_release({}, values)["publish"]["url"] if release else build.feed_address(test)  # each by its one rule


def prepared(out: Path, release: bool = False, test: str = "") -> Job:
    """The row of this system, the product's values, its feed, every tool fetched; `BuildError` for a system without a
    row."""
    try:                                                                     # sys.platform, the processor
        system = here()                                                      # the one row that is asked for
    except LookupError as error:                                             # not one of them
        raise BuildError(str(error)) from error                              # in its words
    values = build.say_product(release)                                      # as the container's build says them
    feed, places = feed_named(system, values, release, test), Places(claimed(out))  # refused before anything is made
    version = build.product_module().electron_version(REPO / "shell" / "package.json")  # the window's exact pin
    sums = json.loads((HERE / "electron-checksums.json").read_text(encoding="utf-8"))  # one a zip
    name = f"electron-v{version}-{system.electron}.zip"                      # this system's
    if name not in sums:                                                     # another version than the pinned ones
        raise BuildError(f"{name} has no checksum in packaging/electron-checksums.json")  # never fetched without
    print(f"native: {values['name']} {values['version']} for {system.name}, in {out}", flush=True)  # said
    print(f"native: a newer version is looked for at {feed or 'no address: its window never asks'}", flush=True)  # said
    return Job(system, values, places, native_tools.tools(system, version, sums[name], out), feed)  # all of it


def icon(job: Job) -> "Path | None":
    """The icon file of this system's kind, from the approved set; None where a program has none."""
    if not job.system.icon:                                                  # the window's picture serves
        return None                                                          # nothing to make
    file = job.places.work / f"icon.{job.system.icon}"                       # `{work}/icon.…` in the row
    if job.system.icon == "ico":                                             # written here
        return icon_files.program_icon(ICONS, file)                          # every size in one file
    folder = icon_files.iconset(ICONS, job.places.work / "icon.iconset")     # the names its maker wants
    ran(["iconutil", "--convert", job.system.icon, "--output", file, folder], job.places.work)  # the system's own
    return file                                                              # one file


def freeze(job: Job, picture: "Path | None") -> str:
    """The frozen backend at `<out>/dist/backend`; the modules in its program's archive, one a line."""
    own = ["--", picture] if job.system.own_name else []                     # the program shows whose it is
    ran([job.tools.python, "-I", "-B", "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
         "--distpath", job.places.dist, "--workpath", job.places.work / "pyinstaller", HERE / "backend.spec", *own],
        job.places.work, environment(job.places.out))                        # its cache in the build's folder
    program = job.places.dist / "backend" / (filled(job.system.backend, job.values) + job.system.ending)  # made
    return build_inside.archive_listing(program, job.tools.python)           # by the freezer's own viewer


def window_copy(job: Job) -> None:
    """The window's folder without its tests, with its production dependencies, from which the app is packed."""
    env = native_tools.with_node(job.tools.npm, job.places.out)              # the pinned Node, the build's cache
    if build_inside.app_copy(REPO / "shell", job.places.work / "app", job.tools.npm, env):  # the container's own step
        raise BuildError("the window's dependencies could not be installed")  # npm said why


def notices_text(job: Job) -> None:
    """This package's third-party notices, from the packages the backend was frozen with; refused as the repository's
    own file is (`notices.check`)."""
    asked = [str(job.tools.python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"]  # it knows
    site = Path(subprocess.run(asked, capture_output=True, text=True, check=True).stdout.strip())  # its packages
    pins, file, place = HERE / job.system.requirements, job.places.work / NOTICES, job.system.texts_said  # this row's
    text = notices.render(notices.sources.gather(site, pins, place), pins.name)  # the same text for the same packages
    file.write_bytes(text.encode("utf-8"))                                   # as the repository's, line by line
    wrong = notices.check(site, pins, file, place)                           # a part without a licence, …
    if wrong:                                                                # said, each
        raise BuildError("the third-party notices: " + "; ".join(wrong))     # no package without them


def builder(job: Job, line: "list[str | Path]", names: "list[str]") -> "list[str]":
    """The builder, once. Of `names`, the disk image when it alone could not be made: the builder makes it last, from the
    app that is whole and once every other package is. `BuildError` for any other failure."""
    folder = job.places.packages                                             # where each lies
    try:                                                                     # it starts Node by name
        ran(line, job.places.work, native_tools.with_node(job.tools.npm, job.places.out))  # to its end
    except BuildError:                                                       # it said why
        image = [name for name in names if name.endswith(IMAGE)]             # none, but on one system
        rest = [folder / name for name in names if name not in image]        # what was made before it
        if not image or not all(path.is_file() and path.stat().st_size for path in rest):  # something else failed
            raise                                                            # the build stops here
        (folder / image[0]).unlink(missing_ok=True)                          # what is left of it is no image
        return image                                                         # it alone
    return []                                                                # everything


def packed(job: Job, folder_only: bool) -> "list[str]":
    """The app, unpacked, and unless `folder_only` what a person is given of it, by the builder; without the files that
    the row says it writes beside them for nobody. A disk image that alone failed is tried once more, from the app that is
    whole (a virus scanner may have held the new volume); its name when it is not there all the same."""
    config = job.places.work / "builder-config.json"                         # written for each build
    asked = configuration(job.system, job.values, job.tools.electron, job.places, job.feed)  # what all share, the row's
    config.write_text(json.dumps(asked, indent=2), encoding="utf-8")         # read by the builder
    flags = [flag for flag in job.system.flags if flag != "--dir"] + ["--dir"] if folder_only else job.system.flags
    line = [*job.tools.builder, "--projectDir", job.places.work / "app", "--config", config, *flags, "--publish", "never"]
    names = [] if folder_only else given(job)                                # what is to be there at the end
    for name in names:                                                       # an earlier build's, of the same version
        (job.places.packages / name).unlink(missing_ok=True)                 # never taken for this one's
    missing = builder(job, line, names)                                      # all of it, or the image failed
    if missing:                                                              # once more, the app as it is
        print(f"native: {missing[0]} failed: once more, from the app that is whole", flush=True)  # said
        missing = builder(job, [*line, "--prepackaged", job.app], names)     # neither packed nor signed again
    for name in job.system.unwanted:                                         # by its name, and nothing else
        (job.places.packages / filled(name, job.values)).unlink(missing_ok=True)  # the inspection reads what is left
    return missing                                                           # none, or the image


def checked(job: Job, listing: str, names: "list[str]") -> "list[str]":
    """Every difference between what was built and what must be there; `names` are the files a person is given."""
    frozen = native_inspect.files_under(job.places.dist / "backend")         # what the freezer made
    backend = job.app / job.system.resources / "backend"                     # its copy in the app
    private, count = native_inspect.private_wrong([job.app])                 # every byte of the app
    print(f"native: {count} files and zip members of the app read for this machine's marks", flush=True)  # said
    return [*native_inspect.backend_wrong(backend, job.system, job.values, frozen, listing),
            *native_inspect.resources_wrong(job.app, job.system, job.places, job.feed),
            *native_inspect.window_wrong(job.app, job.system, job.places),
            *native_inspect.fuses_wrong(job.app, job.system, job.values),    # Electron's own switches
            *native_inspect.packages_wrong(job.places.packages, names, job.system.feed if job.feed else "",
                                           job.values["version"]), *private]  # one list


def given(job: Job) -> "list[str]":
    """The files a person is given of this build, by their names."""
    return [filled(name, job.values) for name in job.system.packages]        # the row's


def built(out: Path, folder_only: bool, release: bool = False, test: str = "") -> "tuple[Job, list[str], list[str]]":
    """The whole build in `out`: what was built, every difference the inspection found in what is there, and the disk
    image's name when it could not be made."""
    job = prepared(out, release, test)                                       # the row, the tools
    job.places.work.mkdir(parents=True, exist_ok=True)                       # what is made on the way
    listing = freeze(job, icon(job))                                         # the backend
    window_copy(job)                                                         # the window
    notices_text(job)                                                        # whose work is in it
    missing = packed(job, folder_only)                                       # both in one app
    names = [] if folder_only else [name for name in given(job) if name not in missing]  # what there is of it
    sums = "".join(f"{sha256(path)}  {path.name}\n" for name in names if (path := job.places.packages / name).is_file())
    beside = job.places.packages / "SHA256SUMS"                              # empty for a folder alone
    beside.write_text(sums, encoding="utf-8", newline="\n")                  # the same bytes on every system: read on another
    print(sums, end="", flush=True)                                          # said
    return job, checked(job, listing, names), missing                        # judged


def main(argv: "list[str]") -> int:
    """Build and inspect; exit code 1 when it cannot be done or anything differs."""
    parser = argparse.ArgumentParser(description="The app built natively, for the system this runs on.")  # its help
    parser.add_argument("--out", type=Path, default=HERE / "out" / "native", help="the build's own folder")
    kind = parser.add_mutually_exclusive_group()                             # one of them, or a build for one person
    kind.add_argument("--folder", action="store_true", help="the unpacked app alone")
    kind.add_argument("--release", action="store_true", help="a release: no placeholder, and its update feed named")
    kind.add_argument("--feed", default="", metavar="ADDRESS", help="a test's update feed, http://127.0.0.1:<port>/…")
    args = parser.parse_args(argv)                                           # parsed
    try:                                                                     # each step says what it does
        job, wrong, missing = built(args.out.resolve(), args.folder, args.release, args.feed)  # all of it
    except (BuildError, build.product_module().ProductError) as error:       # one step could not
        print(f"native: FAILED: {error}", file=sys.stderr)                   # in words
        return 1                                                             # not built
    for line in wrong:                                                       # every difference
        print(f"native: DIFFERS: {line}")                                    # named
    print(f"native: {'FAILED' if wrong else 'whole'}: {job.app}")            # the verdict, and where it is
    if missing:                                                              # what is there is no less whole
        print(f"native: no {missing[0]}: twice the system did not let go of the volume it is made on, as when a virus "
              f"scanner reads it. The app is there all the same (open '{job.app}' starts it), and so is every other "
              f"package in {job.places.packages}. With --folder no image is made.")  # one line
    return 1 if wrong or missing else 0                                      # gating: a release has its image


if __name__ == "__main__":                                                   # on the system it builds for
    sys.exit(main(sys.argv[1:]))                                             # its exit code
