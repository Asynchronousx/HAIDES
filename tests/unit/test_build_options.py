"""The packaging build's test-only options and its refusals, read from `packaging/build.py` loaded by
its path (`packaging/` is no package); nothing is built: `podman` is never started here (the step functions are
replaced by recorders). Expected values are written out here.
"""
import importlib.util                                                        # build.py, by its path
import json                                                                  # a product file of the check's own
import sys                                                                   # the loaded module, registered
import tomllib                                                               # pyproject.toml
from pathlib import Path                                                     # files

import pytest                                                                # parametrised cases

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("packaging_build", REPO / "packaging" / "build.py")
build = importlib.util.module_from_spec(SPEC)                                # loaded once
sys.modules[SPEC.name] = build                                               # its dataclass reads its own module
SPEC.loader.exec_module(build)                                               # its functions defined
FEED = "http://127.0.0.1:47431/"                                             # a loopback feed
VERSION = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]  # the app's own


def recorded(monkeypatch) -> list:
    """Every container, image or step the build would start, recorded instead."""
    started = []                                                             # what would have run
    monkeypatch.setattr(build, "podman_run", lambda *a, **k: started.append(("run", a)) or 0)
    monkeypatch.setattr(build, "build_image", lambda *a, **k: started.append(("image", a)) or 0)
    return started                                                           # read by the check


@pytest.mark.parametrize("text", [FEED, "http://127.0.0.1:1/", "http://127.0.0.1:65535/feed/latest/"])
def test_a_loopback_feed_is_accepted(text):
    # Catches: the one form a test feed may take refused, so no update could be proven on a local feed.
    assert build.feed_address(text) == text                                  # as given


@pytest.mark.parametrize("text", ["https://127.0.0.1:47431/", "http://localhost:47431/", "http://127.0.0.1/",
                                  "http://127.0.0.1:0/", "http://127.0.0.1:65536/", "http://127.0.0.10:80/",
                                  "http://127.0.0.1:80", "http://127.0.0.1:80@releases.example.org/",
                                  "http://127.0.0.1:80/?u=http://x.example.org/", "ftp://127.0.0.1:21/",
                                  "http://127.0.0.1:80/ a", "http://[::1]:80/"])
def test_any_other_feed_is_refused(text):
    # Catches: a test build that could ask a real server (another host, a user part, https to a name) or no port.
    with pytest.raises(build.product_module().ProductError, match="127.0.0.1"):  # refused, the form said
        build.feed_address(text)                                             # checked


@pytest.mark.parametrize("option", [["--feed", FEED], ["--version", "0.1.1"], ["--targets", "appimage"],
                                    ["--product", "product.json"]])
def test_each_test_option_is_refused_with_release(monkeypatch, capsys, option):
    # Catches: a release built with a loopback feed, another version, a subset of packages or another product file.
    started = recorded(monkeypatch)                                          # nothing may start
    assert build.main(["packages", "--release", *option]) == 1               # refused
    assert started == [] and "never with --release" in capsys.readouterr().err  # nothing built, said why


@pytest.mark.parametrize("argv, words", [(["--version", "0.1"], "x.y.z"), (["--targets", "snap"], "--targets"),
                                         (["--targets", "deb,deb"], "--targets"), (["--targets", ""], "--targets"),
                                         (["--product", "/etc/hostname"], "inside the repository"),
                                         (["--feed", "http://example.org/"], "127.0.0.1")])
def test_a_test_option_of_another_form_is_refused_before_anything_is_built(monkeypatch, capsys, argv, words):
    # Catches: a test build started with a value the build would misread (a version, a target, a file outside /src).
    started = recorded(monkeypatch)                                          # nothing may start
    assert build.main(["packages", *argv]) == 1 and started == []            # refused, nothing built
    assert words in capsys.readouterr().err                                  # said


FORM_WORDS = "not of the form https://github.com/OWNER/NAME"                 # the form's refusal, by its words


def test_a_repository_of_another_form_is_refused_by_every_build(tmp_path):
    # Catches: a feed or a release page derived from a repository of a form the app does not define.
    fields = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # today's fields
    made = tmp_path / "product.json"                                         # with a repository of another form
    made.write_text(json.dumps({**fields, "repository": "https://github.com/Asynchronousx/HAIDES.git"}), encoding="utf-8")
    with pytest.raises(build.product_module().ProductError, match=FORM_WORDS):  # refused, the form said
        build.say_product(False, made)                                       # not a release, refused all the same


def test_a_normal_build_names_no_feed_and_writes_to_packages(monkeypatch, tmp_path):
    # Catches: a normal build that writes an update feed into the app (its one request would then go out), or one
    # whose artifacts land where a test build's do.
    started = recorded(monkeypatch)                                          # the container recorded
    monkeypatch.setattr(build, "OUT", tmp_path)                              # the configuration written here
    assert build.main(["packages"]) == 0                                     # built (recorded)
    config = json.loads((tmp_path / "work" / "builder-config.json").read_text(encoding="utf-8"))
    assert config["publish"] is None and config["directories"] == {"output": "/out/packages"}
    assert [t["target"] for t in config["linux"]["target"]] == ["AppImage", "deb", "rpm"]
    assert started[0][1][1][-5:] == ["haides", VERSION, "/out/packages", "appimage,deb,rpm", "nofeed"]


def test_a_test_build_has_its_folder_feed_version_targets_and_product(monkeypatch, tmp_path):
    # Catches: a test build that overwrites the normal packages, carries no feed, or packs the repository's product.json.
    started = recorded(monkeypatch)                                          # the container recorded
    monkeypatch.setattr(build, "OUT", tmp_path)                              # the configuration written here
    page = REPO / "packaging" / "out" / "test-product-page.json"             # a copy inside the repository
    page.parent.mkdir(parents=True, exist_ok=True)                           # packaging/out, ignored by git
    page.write_text((REPO / "product.json").read_text(encoding="utf-8"), encoding="utf-8")  # the same fields
    try:
        assert build.main(["packages", "--feed", FEED, "--version", "0.1.1", "--targets", "rpm,deb",
                           "--product", str(page)]) == 0                     # built (recorded)
    finally:
        page.unlink()                                                        # the copy goes
    config = json.loads((tmp_path / "work" / "builder-config.json").read_text(encoding="utf-8"))
    assert config["publish"] == {"provider": "generic", "url": FEED}         # the loopback feed
    assert config["directories"] == {"output": "/out/update/0.1.1-feed-test-product-page"}  # its own folder
    assert config["extraMetadata"]["version"] == "0.1.1"                     # the test version
    assert [t["target"] for t in config["linux"]["target"]] == ["deb", "rpm"]  # in the build's order
    assert {"from": "/src/packaging/out/test-product-page.json", "to": "product.json"} in config["extraResources"]
    assert started[0][1][1][-5:] == ["haides", "0.1.1", "/out/update/0.1.1-feed-test-product-page", "deb,rpm", "feed"]


def test_a_repository_given_as_http_is_refused_too(tmp_path):
    # Catches: a product file whose repository names a plain-http feed built all the same (no signature: the feed's
    # own checksum would be the only integrity, over a network anyone on the way can rewrite).
    fields = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # today's fields
    made = tmp_path / "product.json"                                         # with an http repository
    made.write_text(json.dumps({**fields, "repository": "http://releases.example.invalid/ade"}), encoding="utf-8")
    with pytest.raises(build.product_module().ProductError, match=FORM_WORDS):  # refused, the form said
        build.say_product(False, made)                                       # by every build


@pytest.mark.parametrize("feed", ["http://example.invalid/", "https://releases.example.org/ade/",
                                  "http://127.0.0.1/", "http://localhost:47431/"])
def test_a_test_build_made_directly_cannot_carry_another_feed(feed):
    # Catches: a `TestBuild` made in code (not through the command line) that writes a feed of another form into
    # the app, so a test package would ask a real server, or a plain-http one.
    config = {"linux": {"target": [{"target": "AppImage"}]}, "extraResources": []}  # the part `for_test` reads
    with pytest.raises(build.product_module().ProductError, match="127.0.0.1"):  # refused, the one form said
        build.for_test(config, build.TestBuild(feed=feed), "/out/update/x")  # before any configuration is written
