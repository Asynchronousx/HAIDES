"""The packaging build's one entry point, run on the host by any Python 3.11+:
`python packaging/build.py <step> [--app <folder>] [--release]`.

Every step runs inside the build image, `podman run --rm`; nothing is installed on the host. A container sees the
worktree read-only at `/src` and `packaging/out/` at `/out` (its one writable mount, ignored by git), both with
`--security-opt label=disable` (never a relabel of the person's files), and no variable of the host (podman's
proxy pass-through is off; each value given is written here). The steps:
- `lock`: the two lockfiles, written into `packaging/` (`requirements.txt` with one hash per wheel,
  `package-lock.json`), from the image's `base` stage. Run when a pin changes; `all` never runs it.
- `image`: the build image `localhost/ade-build:jammy` from `packaging/Containerfile`.
- `backend`: the frozen backend, `packaging/out/dist/backend` (its executable `ade`), and beside it its listing, its
  manifest and its glibc floor; a second run compares its file list with the first.
- `standin`: a stand-in app under `packaging/out/standin` (package.json, main.js, and a test/ file that must not be
  packaged), with no author, homepage or address of its own.
- `packages`: the AppImage, the deb and the rpm of the app folder (`--app`, default `shell/`), with `SHA256SUMS`.
  The app folder is copied under /out (its `test/` and `node_modules/` left out) and, only when its `package.json`
  declares `dependencies`, they are installed there from its lockfile (`npm ci --omit=dev --ignore-scripts`, inside
  the container): `electron-updater` ships inside the app.
- `all`: `image`, `backend`, `packages`.
`product.json` names the product, `pyproject.toml` holds the version, the description and the licence: read here
(`tools/product.py`), injected into the packages, written nowhere else. Every placeholder is printed;
`--release` refuses them, and with them what else a release may not ship (`standing`: an app id under
`dev.placeholder.`, an angle-bracket placeholder in NOTICE or the README, a NOTICE copyright line that is not
product.json's), before anything is built. `repository` is empty or exactly `https://github.com/OWNER/NAME`
(`tools/product.py`): any other form is refused by every build.

Only a `--release` build names an update feed: the builder's `generic` provider on the base the repository derives,
`…/releases/latest/download` (an empty repository is a placeholder, so no release ships without its feed). It is
then built one run a target, each package's resources holding `app-update.yml`; after the inspection, the AppImage
run's feed file is copied to `packaging/out/packages/latest-linux.yml`, the name the feed is asked by, once every file
it names is one `SHA256SUMS` lists (one file serves the three: a system package's check reads the version alone, and
only the AppImage downloads). Every other build names no feed (`publish: null`: no feed file, no request).

Options for TEST builds only, each refused together with `--release`; a test build writes to
`packaging/out/update/<version>-<feed|nofeed>[-<product file's stem>]/`, never to `packaging/out/packages/`:
- `--feed http://127.0.0.1:<port>/…`: an update feed on the loopback, in no other form (no test build can ask a real
  server); with a feed the targets are built one run a target, so that none carries another's `package-type`;
- `--version x.y.z` in place of `pyproject.toml`'s; `--targets appimage,deb,rpm` (any of them);
- `--product <file inside the repository>`: a copy of `product.json` given to that build (a smoke's own release page).
"""
from __future__ import annotations

import argparse                                                              # the command line
import dataclasses                                                           # a test build's options
import functools                                                             # one load of tools/product.py
import importlib.util                                                        # tools/product.py, by its path
import json                                                                  # the configuration written for the builder
import re                                                                    # a test feed's one accepted form
import subprocess                                                            # podman
import sys                                                                   # the exit code
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
HERE, OUT = REPO / "packaging", REPO / "packaging" / "out"                   # this folder; the one writable mount
IMAGE, BASE_IMAGE = "localhost/ade-build:jammy", "localhost/ade-build:jammy-base"  # names of this build's own
INSIDE = ["python3", "-I", "/src/packaging/build_inside.py"]                 # the in-image half
CACHES = {"HOME": "/tmp/home", "XDG_CACHE_HOME": "/out/cache",               # Electron's zip under /out/cache/electron
          "ELECTRON_BUILDER_CACHE": "/out/cache/electron-builder", "npm_config_cache": "/out/cache/npm",
          "npm_config_update_notifier": "false"}                             # npm asks the registry nothing more
TARGETS = ("appimage", "deb", "rpm")                                         # in the order a feed build runs them
FEED = re.compile(r"^http://127\.0\.0\.1:([0-9]{1,5})/[^\s@#?]*$")           # a test feed: the loopback, a port, a path
FEED_FILE, APPIMAGE_FEED_FILE = "latest-linux.yml", "latest-linux-appimage.yml"  # the name asked; the AppImage run's
FEED_URL = re.compile(r"^\s*(?:-\s+)?url:(.*)$")                             # a file the feed names: `  - url: <name>`
PLAIN_NAME = re.compile(r"[A-Za-z0-9._-]+")                                  # an uploaded asset's name, nothing else
VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")                             # a test version: x.y.z
# The stand-in main.js: it starts, says so, and quits
STANDIN_MAIN = ('// A stand-in app for the packaging build (packaging/build.py standin): it starts and quits.\n'
                'const { app } = require("electron");\n'
                'app.whenReady().then(() => { console.log("stand-in ready"); app.quit(); });\n')


@functools.cache
def product_module():
    """`tools/product.py`, loaded once from its file (`tools/` is no package; one load, one `ProductError`)."""
    # Where tools/product.py is, as a module spec
    spec = importlib.util.spec_from_file_location("tools_product", REPO / "tools" / "product.py")
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    sys.modules[spec.name] = loaded                                          # registered while it runs
    spec.loader.exec_module(loaded)                                          # its functions defined
    return loaded                                                            # the readers


def podman_run(image: str, argv: list[str], *, network: bool = True, env: dict[str, str] | None = None,
               app: Path | None = None) -> int:
    """`argv` in a throwaway container of `image`: the worktree read-only at /src, packaging/out at /out, `app`
    (when given) read-only at /app; each variable of `env` given by value; no network when `network` is False."""
    OUT.mkdir(parents=True, exist_ok=True)                                   # the one writable mount
    line = ["podman", "run", "--rm", "--http-proxy=false", "--security-opt", "label=disable",  # no relabel
            "-v", f"{REPO}:/src:ro", "-v", f"{OUT}:/out"]                    # the two mounts
    line += ["-v", f"{app}:/app:ro"] if app is not None else []              # the app folder, read-only
    line += [] if network else ["--network=none"]                            # a step that needs no download
    for name, value in (env or {}).items():                                  # each by its value, never the host's
        line += ["-e", f"{name}={value}"]                                    # `NAME=value`
    return subprocess.run([*line, image, *argv], check=False).returncode     # its exit code


def build_image(target: str | None, tag: str) -> int:
    """`podman build` of packaging/Containerfile (up to `target` when given), tagged `tag`."""
    # podman build, no proxy variable passed, the base pulled only when missing, tagged
    line = ["podman", "build", "--http-proxy=false", "--pull=missing", "-f", str(HERE / "Containerfile"), "-t", tag]
    line += ["--target", target] if target else []                           # the `base` stage alone, for `lock`
    return subprocess.run([*line, str(HERE)], check=False).returncode        # context: packaging/ (out/ ignored)


def step_lock() -> int:
    """The two lockfiles from the `base` stage, then copied into packaging/ (the only step that writes there)."""
    code = build_image("base", BASE_IMAGE) or podman_run(BASE_IMAGE, [*INSIDE, "lock"], env=CACHES)  # in the image
    if code:                                                                 # it failed: nothing copied
        return code                                                          # its code
    for name in ("requirements.txt", "package-lock.json"):                   # each lockfile
        (HERE / name).write_bytes((OUT / "lock" / name).read_bytes())        # into the tracked folder
        print(f"build: packaging/{name} written")                            # said
    return 0                                                                 # done


@dataclasses.dataclass(frozen=True)
class TestBuild:
    """A test build's options: none of them may reach a release."""
    feed: str | None = None                                                  # `http://127.0.0.1:<port>/…`, or no feed
    version: str | None = None                                               # in place of pyproject.toml's
    targets: tuple[str, ...] = TARGETS                                       # the packages built
    product: Path | None = None                                              # a copy of product.json, in the repository

    def folder(self, version: str) -> str:
        """`<version>-<feed|nofeed>[-<product file's stem>]`: under packaging/out/update/, never packages/."""
        return f"{version}-{'feed' if self.feed else 'nofeed'}" + (f"-{self.product.stem}" if self.product else "")


def feed_address(text: str) -> str:
    """A test feed's address, only as `http://127.0.0.1:<port>/…` (a port 1 to 65535); `ProductError` otherwise."""
    match = FEED.match(text)                                                 # the one form
    if match is None or not 1 <= int(match.group(1)) <= 65535:               # another host, scheme, or no port
        raise product_module().ProductError(f"a test feed is accepted only as http://127.0.0.1:<port>/…: {text!r}")
    return text                                                              # as given


def test_build(args) -> TestBuild | None:
    """The test-only options of the command line, checked; None when none is given; `ProductError` for a value of
    another form, and for any of them given with `--release`."""
    given = [name for name in ("feed", "version", "targets", "product") if getattr(args, name) is not None]
    if not given:                                                            # a normal build
        return None                                                          # nothing of a test
    error = product_module().ProductError                                    # the build's refusal
    if args.release:                                                         # never in a release
        raise error(f"--{', --'.join(given)} {'is' if len(given) == 1 else 'are'} for test builds only, never with --release")
    if args.version is not None and not VERSION.match(args.version):         # not x.y.z
        raise error(f"a test version is x.y.z: {args.version!r}")            # said
    targets = tuple(args.targets.split(",")) if args.targets is not None else TARGETS  # as asked
    if not targets or any(t not in TARGETS for t in targets) or len(set(targets)) != len(targets):
        raise error(f"--targets takes {', '.join(TARGETS)}, each once: {args.targets!r}")  # said
    product = (REPO / args.product).resolve() if args.product is not None else None  # inside the repository
    if product is not None and (REPO not in product.parents or not product.is_file()):  # /src mounts the repository
        raise error(f"--product names a file inside the repository: {args.product}")  # said
    return TestBuild(feed=feed_address(args.feed) if args.feed is not None else None, version=args.version,
                     targets=tuple(t for t in TARGETS if t in targets), product=product)  # in the build's order


def say_product(release: bool, file: Path | None = None) -> dict[str, str]:
    """The product's fields (from `file`, `product.json` by default), the version, the description and the licence,
    every placeholder printed; with `release`, refused together with what else a release may not ship (`standing`:
    the app id, the angle-bracket placeholders, NOTICE's copyright line); a `repository` of another form than
    `https://github.com/OWNER/NAME` refused by every build (`ProductError` naming the form)."""
    product = product_module()                                               # the readers
    fields = product.read_product(file or REPO / "product.json")             # refused with a field missing
    for name in product.placeholders(fields):                                # each placeholder given
        print(f"build: placeholder in product.json: {name} = {fields[name]!r}")  # named, its value shown
    if release:                                                              # a release may not use them
        standing = product.standing(REPO)                                    # what else it may not ship
        for line in standing:                                                # each one
            print(f"build: a release may not ship this: {line}")             # named
        product.refuse_placeholders(fields, standing)                        # refused by name, all at once
    product.repository_addresses(fields["repository"])                       # its one form, or refused by every build
    pyproject = REPO / "pyproject.toml"                                   # the version, the description, the licence
    return {**fields, "version": product.read_version(pyproject), "description": product.read_description(pyproject),
            "licence": product.read_licence(pyproject)}                      # the licence's id, for the metadata


def builder_config(app: Path, values: dict[str, str], system: str = "linux-x64") -> dict:
    """The builder's configuration: packaging/electron-builder.json, with the product's values, the version, the
    shell's Electron version and that zip's pinned checksum injected; `system` is the zip's own word for the system
    and its processor (`native.py` builds for others)."""
    product = product_module()                                               # the readers
    config = json.loads((HERE / "electron-builder.json").read_text(encoding="utf-8"))  # the fixed part
    electron = product.electron_version(app / "package.json")                # the shell's exact pin
    zip_name = f"electron-v{electron}-{system}.zip"                          # the one archive used
    sums = json.loads((HERE / "electron-checksums.json").read_text(encoding="utf-8"))  # pinned checksums
    if zip_name not in sums:                                                 # a version with no pinned checksum
        # Refused: an Electron version this build pins no checksum for
        raise product.ProductError(f"{zip_name} has no checksum in packaging/electron-checksums.json")
    author, address = product.maintainer_parts(values["maintainer"])         # the deb and the rpm need both
    config["appId"], config["electronVersion"] = values["appId"], electron   # the package's id; no node_modules read
    config["electronDownload"] = {"checksums": {zip_name: sums[zip_name]}}   # checked offline, no SHASUMS fetched
    # The values the builder injects into the app package.json: name = slug, productName, version, homepage, author,
    # and the licence the deb's control field and the rpm's License tag state
    config["extraMetadata"] = {"name": values["slug"], "productName": values["name"], "version": values["version"],
                               "description": values["description"],         # pyproject.toml's
                               "license": values["licence"],                 # pyproject.toml's id
                               "homepage": values["homepage"], "author": {"name": author, "email": address},
                               "desktopName": f"{values['slug']}.desktop"}   # Electron's app_id and WM_CLASS
    # The executable named by the slug; the maintainer the deb and the rpm name; the desktop entry named by desktopName,
    # its window class the slug (the dock groups the window under its entry), filed under Development
    config["linux"] = {**config["linux"], "executableName": values["slug"], "maintainer": values["maintainer"],
                       "synopsis": values["description"],                    # the deb's first line, the rpm's Summary
                       "syncDesktopName": True, "category": "Development",   # the entry's file name; the menu's place
                       "desktop": {"entry": {"StartupWMClass": values["slug"]}}}  # its window class
    return config                                                            # written to /out/work


def for_test(config: dict, test: TestBuild, output: str) -> dict:
    """A test build's configuration: its own output folder, its targets, its feed (a `generic` provider on the
    loopback, checked again here so that a `TestBuild` made in code carries no other form: `ProductError`) and its
    copy of product.json; a normal build's `publish: null` otherwise kept."""
    feed = feed_address(test.feed) if test.feed else None                    # the loopback form, or refused
    config["directories"] = {"output": output}                               # never /out/packages
    config["linux"]["target"] = [t for t in config["linux"]["target"] if t["target"].lower() in test.targets]
    if feed:                                                                 # the build writes app-update.yml
        config["publish"] = {"provider": "generic", "url": feed}             # and latest-linux.yml beside the files
    if test.product:                                                         # the smoke's own copy
        source = f"/src/{test.product.relative_to(REPO).as_posix()}"         # as the container sees it
        config["extraResources"] = [dict(e, **({"from": source} if e["to"] == "product.json" else {}))
                                    for e in config["extraResources"]]       # in place of /src/product.json
    return config                                                            # written to /out/work


def for_release(config: dict, values: dict[str, str]) -> dict:
    """A release's configuration: `publish` is the `generic` provider on the feed's base the repository derives
    (`…/releases/latest/download`), so the builder writes `app-update.yml` into the resources and the feed file beside
    the packages; `ProductError` when no repository is named (no release ships without its feed). Called only for
    `--release` (`step_packages`)."""
    product = product_module()                                               # the readers
    found = product.repository_addresses(values["repository"])               # its one form, or refused
    if found is None:                                                        # not chosen yet
        raise product.ProductError("a release names its update feed: product.json's repository is empty")  # said
    config["publish"] = {"provider": "generic", "url": found["feed"]}       # the derived base, as written
    return config                                                            # written to /out/work


def step_packages(app: Path, release: bool, test: TestBuild | None = None) -> int:
    """The packages of `app` and their SHA256SUMS, from the frozen backend already in packaging/out/dist: the three
    in packaging/out/packages, or a test build's in its own folder. The inside half (and with it the inspection) is
    told `feed` whenever the configuration names a feed (a release, a test build with `--feed`), else `nofeed`; a
    release then leaves its feed file under the name asked (`release_feed`)."""
    if release and test:                                                     # a `TestBuild` made in code
        raise product_module().ProductError("a test build's options are never given with --release")  # refused
    values = say_product(release, test.product if test else None)            # placeholders said, or refused
    if test and test.version:                                                # a test version
        values["version"] = test.version                                     # in place of pyproject.toml's
    config = builder_config(app, values)                                     # what the builder is given
    output = f"/out/update/{test.folder(values['version'])}" if test else "/out/packages"  # where it lands
    if test:                                                                 # a test build
        config = for_test(config, test, output)                              # its folder, targets, feed, product
    if release:                                                              # the only path to the real feed
        config = for_release(config, values)                                 # the repository's feed
    (OUT / "work").mkdir(parents=True, exist_ok=True)                        # under the writable mount
    # Written under the writable mount, read by the builder in the container
    (OUT / "work" / "builder-config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    names = [values["slug"], values["version"], output, ",".join(test.targets if test else TARGETS),
             "feed" if config.get("publish") else "nofeed"]                  # one run a target with a feed
    code = podman_run(IMAGE, [*INSIDE, "packages", *names], env=CACHES, app=app)  # in the image, then inspected
    return release_feed(OUT / "packages") if release and code == 0 else code  # the feed file under its name


def feed_names_wrong(feed: str, sums: str) -> list[str]:
    """What is wrong with the files the feed file's text `feed` names (each `url:`), against `SHA256SUMS`'s text
    `sums`: a name that is not plain (`[A-Za-z0-9._-]` only), one the release does not upload, or none at all."""
    listed = {line.split(None, 1)[1] for line in sums.splitlines() if len(line.split(None, 1)) == 2}  # its names
    urls = [found.group(1).strip() for found in map(FEED_URL.match, feed.splitlines()) if found]  # every url
    wrong = [] if urls else ["the feed names no file"]                       # nothing to download
    for url in urls:                                                         # each file the library would ask for
        if not PLAIN_NAME.fullmatch(url):                                    # a path, an escape, quotes
            wrong.append(f"the feed names {url}, which is not a plain file name")  # named
        elif url not in listed:                                              # not an uploaded asset
            wrong.append(f"the feed names {url}, which SHA256SUMS does not list")  # named
    return wrong                                                             # empty when every name is an asset's


def release_feed(folder: Path) -> int:
    """After a release's inside half and inspection: the AppImage run's feed file copied to `latest-linux.yml` in
    `folder` once `feed_names_wrong` finds nothing; 1 with words when it is missing or names another file, and then no
    `latest-linux.yml` is left there."""
    target, source, sums = folder / FEED_FILE, folder / APPIMAGE_FEED_FILE, folder / "SHA256SUMS"  # the three files
    target.unlink(missing_ok=True)                                           # an older build's never uploaded
    if not source.is_file():                                                 # the AppImage run wrote none
        print(f"build: a release's feed file is missing: {source.name} is not in {folder}", file=sys.stderr)
        return 1                                                             # refused
    text = source.read_text(encoding="utf-8")                                # the feed file's text
    wrong = feed_names_wrong(text, sums.read_text(encoding="utf-8") if sums.is_file() else "")  # its names
    if wrong:                                                                # a name the release does not hold
        print(f"build: {source.name} cannot be published: {'; '.join(wrong)}", file=sys.stderr)  # each named
        return 1                                                             # refused
    target.write_text(text, encoding="utf-8")                                # the name the feed is asked by
    print(f"build: {source.name} copied to {target.name}")                   # said
    return 0                                                                 # done


def step_standin() -> int:
    """A stand-in app under packaging/out/standin: a neutral package.json (no author, homepage or address) pinning
    the newest Electron that packaging/electron-checksums.json holds, a main.js that starts and quits, and a file
    under test/ that the configuration must leave out (as shell/test/)."""
    sums = json.loads((HERE / "electron-checksums.json").read_text(encoding="utf-8"))  # the versions pinned
    versions = [name.split("-")[1][1:] for name in sums]                     # `electron-v<x.y.z>-linux-x64.zip`
    newest = max(versions, key=lambda v: tuple(int(p) for p in v.split(".")))  # by number
    folder = OUT / "standin"                                                 # under the writable mount
    folder.mkdir(parents=True, exist_ok=True)                                # made once
    manifest = {"name": "shell", "version": "0.0.0", "private": True, "main": "main.js",
                "devDependencies": {"electron": newest}}                     # as shell/package.json is agreed
    # The neutral manifest, as JSON
    (folder / "package.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (folder / "main.js").write_text(STANDIN_MAIN, encoding="utf-8")          # the second file
    (folder / "test").mkdir(exist_ok=True)                                   # as shell/test/: must not be packaged
    (folder / "test" / "left-out.js").write_text("// must not reach app.asar\n", encoding="utf-8")  # the proof's bait
    print(f"build: stand-in written to {folder.relative_to(REPO)} (electron {newest})")  # said
    return 0                                                                 # done


def main(argv: list[str] | None = None) -> int:
    """Run one step (`all`: image, backend, packages, stopping at the first failure); its exit code."""
    # The command line: one step, an app folder, the release switch, the test-only options
    parser = argparse.ArgumentParser(prog="packaging/build.py", description=__doc__.split("\n\n")[0])
    # The step
    parser.add_argument("step", choices=["lock", "image", "backend", "standin", "packages", "all"])
    # The app folder (the real shell by default; or the stand-in)
    parser.add_argument("--app", type=Path, default=REPO / "shell", help="the Electron app's folder (default shell/)")
    # The release switch: placeholders refused, the feed named
    parser.add_argument("--release", action="store_true",
                        help="refuse every placeholder of product.json; name the repository's update feed")
    for name, words in (("--feed", "a test feed, http://127.0.0.1:<port>/… only"), ("--version", "a test version"),
                        ("--targets", "the test build's packages: appimage,deb,rpm"),
                        ("--product", "a copy of product.json inside the repository")):  # test builds only
        parser.add_argument(name, default=None, help=f"{words} (never with --release)")  # checked by test_build
    args = parser.parse_args(argv)                                           # refused with usage on a wrong word
    app = args.app.resolve()                                                 # mounted by its absolute path
    try:
        test = test_build(args)                                              # refused before anything is built
        steps = {"lock": step_lock, "image": lambda: build_image(None, IMAGE), "standin": step_standin,
                 "backend": lambda: podman_run(IMAGE, [*INSIDE, "backend"], network=False, env=CACHES),  # no download
                 "packages": lambda: step_packages(app, args.release, test)}
        order = ["image", "backend", "packages"] if args.step == "all" else [args.step]  # `all` never runs `lock`
        if args.release:                                                     # refused before anything is built
            say_product(True)                                                # raises naming each placeholder
        return _run(steps, order)                                            # each step in turn
    except product_module().ProductError as error:                           # a file or an option the build cannot use
        print(f"build: {error}", file=sys.stderr)                            # its words, by field
        return 1                                                             # nothing more built


def _run(steps: dict, order: list[str]) -> int:
    """Each step of `order` in turn, stopping at the first that fails; its exit code, or 0."""
    for name in order:                                                       # in order
        code = steps[name]()                                                 # the step
        if code:                                                             # failed: the rest not run
            print(f"build: step {name} failed with exit code {code}", file=sys.stderr)  # said
            return code                                                      # its code
    return 0                                                                 # every step passed


if __name__ == "__main__":                                                   # `python packaging/build.py …`
    sys.exit(main())                                                         # the step's exit code
