"""A release build's update feed, read from `packaging/build.py` loaded by its path: only `--release` names the feed
the repository derives (the builder's `generic` provider on `…/releases/latest/download`), starts the inside half
(and with it the inspection) with `feed`, and after it copies the AppImage run's feed file to `latest-linux.yml` once
every file it names is one `SHA256SUMS` lists. Nothing is built: `podman` is never started (the inside half is a
recorder that leaves the files the check gives), and the tree a release reads is made up in `tmp_path`, but for the
shell's `package.json` and the builder's fixed configuration. Expected values are written out here.
"""
import importlib.util                                                        # build.py, by its path
import json                                                                  # the made-up product, the configuration
import shutil                                                                # pyproject.toml, copied
import sys                                                                   # the loaded module, registered
import tomllib                                                               # pyproject.toml
from pathlib import Path                                                     # files

import pytest                                                                # raises

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("packaging_build_release", REPO / "packaging" / "build.py")
build = importlib.util.module_from_spec(SPEC)                                # loaded once
sys.modules[SPEC.name] = build                                               # its dataclass reads its own module
SPEC.loader.exec_module(build)                                               # its functions defined
SHELL = str(REPO / "shell")                                                  # the real app folder: its package.json
HOME = "https://github.com/Asynchronousx/HAIDES"                             # the repository, as product.json names it
FEED = f"{HOME}/releases/latest/download"                                    # the feed's base it derives
LOOPBACK = "http://127.0.0.1:47431/"                                         # a test build's feed
VERSION = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]  # the app's own
NAMES = ("HAIDES-0.1.0-x86_64.AppImage", "HAIDES_0.1.0_amd64.deb", "HAIDES-0.1.0.x86_64.rpm")  # the three files
SUMS = "".join(f"{'0' * 64}  {name}\n" for name in NAMES)                    # `SHA256SUMS`, made up
APPIMAGE_FEED = (f"version: 0.1.0\nfiles:\n  - url: {NAMES[0]}\n    sha512: bWFkZS11cA==\n    size: 9\n"
                 f"path: {NAMES[0]}\nsha512: bWFkZS11cA==\nreleaseDate: made-up\n")  # the AppImage run's, made up


def release_tree(root: Path, repository: str = HOME) -> Path:
    """A made-up checkout a release may be built from: every value filled, the repository as given; its root."""
    root.mkdir(parents=True, exist_ok=True)                                  # the made-up checkout
    product = {"name": "HAIDES", "slug": "haides", "appId": "io.github.asynchronousx.haides", "homepage": HOME,
               "maintainer": "Made-up Name <made-up@example.org>", "repository": repository,
               "copyright": "Copyright 2026 Asynchronousx"}                  # no placeholder but the one given
    (root / "product.json").write_text(json.dumps(product), encoding="utf-8")  # its product
    (root / "NOTICE").write_text("HAIDES\nCopyright 2026 Asynchronousx\n", encoding="utf-8")  # product.json's line
    (root / "README.md").write_text("# HAIDES\n", encoding="utf-8")          # nothing to name
    shutil.copyfile(REPO / "pyproject.toml", root / "pyproject.toml")        # the version, description, licence
    return root                                                              # read by `say_product` and `standing`


def recorded(monkeypatch, tmp_path: Path, files: "dict[str, str] | None" = None) -> list:
    """The release tree as the build's root, its output under `tmp_path/out`; the inside half recorded, leaving
    `files` (name → text) in the output's `packages/`; what would have started, in order."""
    out = tmp_path / "out"                                                   # the writable mount, made up
    build.product_module()                                                   # loaded from the real tree, once
    monkeypatch.setattr(build, "REPO", release_tree(tmp_path / "tree"))      # the made-up checkout
    monkeypatch.setattr(build, "OUT", out)                                   # the configuration and packages here
    started = []                                                             # what would have run

    def inside(image, argv, **_):                                            # the inside half, then the inspection
        started.append(argv)                                                 # recorded
        (out / "packages").mkdir(parents=True, exist_ok=True)                # what the builder writes into
        for name, text in (files or {}).items():                             # each file the check gives
            (out / "packages" / name).write_text(text, encoding="utf-8")     # as the inside half would leave it
        return 0                                                             # passed
    monkeypatch.setattr(build, "podman_run", inside)                         # no container
    monkeypatch.setattr(build, "build_image", lambda *a, **k: started.append(["image"]) or 0)  # no image
    return started                                                           # read by the check


def written_config(tmp_path: Path) -> dict:
    """The builder's configuration as the build wrote it."""
    return json.loads((tmp_path / "out" / "work" / "builder-config.json").read_text(encoding="utf-8"))


def test_a_release_names_the_repositorys_feed_and_starts_the_inside_half_with_feed(monkeypatch, tmp_path):
    # Catches: a release built with no feed (no installed copy could ever find an update), a feed of another address
    # than the repository's, or a release whose inside half and inspection run as a build with no feed (one run for
    # the three, no `app-update.yml` expected, `package-type` of one target in another).
    started = recorded(monkeypatch, tmp_path, {"latest-linux-appimage.yml": APPIMAGE_FEED, "SHA256SUMS": SUMS})
    assert build.main(["packages", "--release", "--app", SHELL]) == 0        # built (recorded)
    assert written_config(tmp_path)["publish"] == {"provider": "generic", "url": FEED}  # the derived base
    assert started[0][-5:] == ["haides", VERSION, "/out/packages", "appimage,deb,rpm", "feed"]  # one run a target
    fixture = (REPO / "tests" / "fixtures" / "app-update-release.yml").read_text(encoding="utf-8")  # the shell's
    assert f"\nurl: {FEED}\n" in fixture                                     # the reconstruction names this base


def test_a_build_that_is_not_a_release_names_no_feed_even_with_a_repository(monkeypatch, tmp_path):
    # Catches: a normal build that names the real feed (its packages would then ask the outside), or one that leaves a
    # `latest-linux.yml` beside its packages as a release does.
    started = recorded(monkeypatch, tmp_path, {"latest-linux-appimage.yml": APPIMAGE_FEED, "SHA256SUMS": SUMS})
    assert build.main(["packages", "--app", SHELL]) == 0                     # built (recorded)
    assert written_config(tmp_path)["publish"] is None                       # no feed, no request
    assert started[0][-1] == "nofeed"                                        # one run, nothing expected of a feed
    assert not (tmp_path / "out" / "packages" / "latest-linux.yml").exists()  # no copy outside a release


def test_a_test_build_whose_product_names_a_repository_keeps_its_loopback_feed(monkeypatch, tmp_path):
    # Catches: a test package carrying the real feed (a smoke would then ask the real repository) because its product
    # file names one.
    started = recorded(monkeypatch, tmp_path)                                # nothing left by the inside half
    assert build.main(["packages", "--feed", LOOPBACK, "--app", SHELL]) == 0  # built (recorded)
    assert written_config(tmp_path)["publish"] == {"provider": "generic", "url": LOOPBACK}  # the loopback, never FEED
    assert started[0][-1] == "feed"                                          # a test build's own feed


def test_the_releases_publish_is_set_only_under_release(monkeypatch, tmp_path):
    # Catches: a path to the real feed's setter outside `--release` (a test or a normal build naming it), or a release
    # build with a test build's options reaching it.
    recorded(monkeypatch, tmp_path, {"latest-linux-appimage.yml": APPIMAGE_FEED, "SHA256SUMS": SUMS})
    seen = []                                                                # each call of the setter
    real = build.for_release                                                 # the setter itself
    monkeypatch.setattr(build, "for_release", lambda config, values: seen.append(values["slug"]) or real(config, values))
    for argv in (["packages"], ["packages", "--feed", LOOPBACK], ["packages", "--version", "0.1.1"]):  # no release
        assert build.main([*argv, "--app", SHELL]) == 0 and seen == [], argv  # never reached
    assert build.main(["packages", "--release", "--app", SHELL]) == 0 and seen == ["haides"]  # reached once
    with pytest.raises(build.product_module().ProductError, match="--release"):  # a release with a test's options
        build.step_packages(Path(SHELL), True, build.TestBuild(feed=LOOPBACK))   # made in code, refused all the same


def test_the_repositorys_own_product_names_no_placeholder():
    # Catches: a release built from the repository's product.json with a placeholder left in it (the packages would
    # name a made-up mailbox, or a repository nobody owns), now that the maintainer is named (19 Dec).
    product = build.product_module()                                         # the build's own reader
    values = product.read_product(Path(build.__file__).resolve().parents[1] / "product.json")  # the repository's file
    assert product.placeholders(values) == []                                 # every field a real value


def test_a_release_with_an_empty_repository_is_refused_before_anything_is_built(monkeypatch, tmp_path, capsys):
    # Catches: a release shipped with no feed at all (no installed copy would ever be offered the next version).
    started = recorded(monkeypatch, tmp_path)                                # the recorder
    release_tree(tmp_path / "tree", repository="")                           # the repository not chosen
    assert build.main(["packages", "--release", "--app", SHELL]) == 1        # refused
    assert started == [] and "repository" in capsys.readouterr().err         # nothing built, named
    with pytest.raises(build.product_module().ProductError, match="repository"):  # the setter's own refusal
        build.for_release({"publish": None}, {"repository": ""})             # never a release without its feed


def test_a_release_leaves_the_appimage_runs_feed_file_under_the_plain_name(monkeypatch, tmp_path):
    # Catches: a release whose output holds no `latest-linux.yml` (each run's file is kept by its target's name), so
    # the draft carries no feed file and every installed copy's check finds nothing.
    recorded(monkeypatch, tmp_path, {"latest-linux-appimage.yml": APPIMAGE_FEED, "latest-linux-deb.yml": "url: x\n",
                                     "SHA256SUMS": SUMS})                    # the three runs' files, one shown
    assert build.main(["packages", "--release", "--app", SHELL]) == 0        # built (recorded)
    plain = tmp_path / "out" / "packages" / "latest-linux.yml"               # the name the feed is asked by
    assert plain.read_text(encoding="utf-8") == APPIMAGE_FEED                # the AppImage run's, byte for byte


def test_a_release_with_no_appimage_feed_file_is_refused_in_words(monkeypatch, tmp_path, capsys):
    # Catches: a release that goes on to its draft with no feed file, or with an older build's left in place.
    recorded(monkeypatch, tmp_path, {"SHA256SUMS": SUMS})                    # the AppImage run left no feed file
    stale = tmp_path / "out" / "packages" / "latest-linux.yml"               # an older build's
    stale.parent.mkdir(parents=True, exist_ok=True)                          # the output folder
    stale.write_text(APPIMAGE_FEED, encoding="utf-8")                        # left from before
    assert build.main(["packages", "--release", "--app", SHELL]) == 1        # refused
    assert "latest-linux-appimage.yml" in capsys.readouterr().err            # the missing file, by name
    assert not stale.exists()                                                # no feed file left to upload


def test_the_feeds_file_names_are_names_sha256sums_lists():
    # Catches: a feed whose url is not an uploaded asset's name (a path, an escaped or a relative name, a file left
    # out of the release), so the library would ask for a file the release does not hold.
    assert build.feed_names_wrong(APPIMAGE_FEED, SUMS) == []                 # the AppImage, listed
    assert build.feed_names_wrong("files:\n  - url: other.AppImage\n", SUMS) == [
        "the feed names other.AppImage, which SHA256SUMS does not list"]     # not uploaded
    for bad in ("sub/HAIDES-0.1.0-x86_64.AppImage", "HAIDES%2D0.1.0.AppImage", "'HAIDES_0.1.0_amd64.deb'", "../x"):
        assert build.feed_names_wrong(f"files:\n  - url: {bad}\n", SUMS) == [
            f"the feed names {bad}, which is not a plain file name"], bad    # named
    assert build.feed_names_wrong("version: 0.1.0\n", SUMS) == ["the feed names no file"]  # nothing to download


def test_a_release_whose_feed_names_another_file_is_refused_in_words(monkeypatch, tmp_path, capsys):
    # Catches: the check above written but never applied at the copy.
    recorded(monkeypatch, tmp_path, {"latest-linux-appimage.yml": APPIMAGE_FEED.replace(NAMES[0], "x.AppImage"),
                                     "SHA256SUMS": SUMS})                    # a name no file has
    assert build.main(["packages", "--release", "--app", SHELL]) == 1        # refused
    assert "x.AppImage" in capsys.readouterr().err                           # named
    assert not (tmp_path / "out" / "packages" / "latest-linux.yml").exists()  # nothing to upload
