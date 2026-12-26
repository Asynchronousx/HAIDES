"""The update feed of a native build (`packaging/native.py`): a release names the address its repository derives, a test
one on this machine's loopback, any other build none; and the inspection refuses an app that asks another address, or a
package whose feed file says another version or names a file that is not there. Nothing is built; the expected values
are written out here.
"""
import pytest                                                                # one case a system, a form

from tests.unit.native_scripts import VALUES, native, native_config, native_inspect, systems  # the scripts

FEED = "https://github.com/made/up/releases/latest/download"                 # what the repository below derives
PRODUCT = {**VALUES, "repository": "https://github.com/made/up"}             # a product with one
PACKED = [systems.MACOS, systems.WINDOWS]                                    # the two whose packages are made here
MADE = pytest.mark.parametrize("row", PACKED, ids=lambda row: row.name)      # each of them


@MADE
def test_only_a_release_or_a_test_names_a_feed(row):
    # Catches: a build for one person that announces the project's next release (it may hold nothing for this system),
    # or a release that no window ever hears of.
    assert native.feed_named(row, PRODUCT, False, "") == ""                  # a build for one person
    assert native.feed_named(row, PRODUCT, True, "") == FEED                 # a release
    assert native.feed_named(row, PRODUCT, False, "http://127.0.0.1:4567/") == "http://127.0.0.1:4567/"  # a test


@MADE
def test_a_feed_of_another_form_is_refused(row):
    # Catches: a test build that asks somebody's server, a release that asks this machine, a release without its feed.
    refused = native.build.product_module().ProductError                     # the product's own error
    for address in ("https://example.org/feed/", "http://127.0.0.1/", "http://192.168.1.2:4567/", "http://127.0.0.1:0/"):
        with pytest.raises(refused, match="only as http://127.0.0.1"):       # one form for a test
            native.feed_named(row, PRODUCT, False, address)                  # another
    with pytest.raises(refused, match="repository is empty"):                # nowhere to look
        native.feed_named(row, VALUES, True, "")                             # no repository named
    with pytest.raises(native.BuildError, match="never with --release"):     # both at once
        native.feed_named(row, PRODUCT, True, "http://127.0.0.1:4567/")      # never


def test_each_systems_file_has_the_name_its_window_asks_for():
    # Catches: a release whose feed file no window reads, because its name is another system's. The names are the
    # updater's own (`AppUpdater`, 6.8.12), seen in the requests of each system.
    assert [row.feed for row in PACKED] == ["latest-mac.yml", "latest.yml"]  # the second host's, the third's


def test_the_system_whose_packages_are_the_containers_names_none_here():
    # Catches: a second place that announces the first system's releases beside the container's build.
    assert native.feed_named(systems.LINUX, PRODUCT, False, "") == ""        # the folder alone
    for release, test in ((True, ""), (False, "http://127.0.0.1:4567/")):    # either way
        with pytest.raises(native.BuildError, match="packaging/build.py"):   # where it is done
            native.feed_named(systems.LINUX, PRODUCT, release, test)         # refused


@MADE
def test_the_builder_is_given_the_feed_and_nothing_else_of_an_update(row, tmp_path):
    # Catches: a feed of another kind of server, or an installer cut in blocks for a fetch that the app never makes.
    config = native_config.configuration(row, PRODUCT, tmp_path / "e.zip", native_config.Places(tmp_path), FEED)  # a release's
    assert config["publish"] == {"provider": "generic", "url": FEED}         # plain files at one address
    assert config.get("nsis", {}).get("differentialPackage", False) is False  # one whole file
    assert config.get("dmg", {}).get("writeUpdateInfo", False) is False      # the zip is the one it names


@pytest.mark.parametrize(("written", "wrong"), [
    (None, ["resources: app-update.yml does not say «provider: generic»", f"resources: app-update.yml does not say «url: {FEED}»"]),
    (f"provider: generic\nurl: {FEED}\nupdaterCacheDirName: orchard-updater\n", []),
    ("provider: generic\nurl: http://127.0.0.1:4567/\n", [f"resources: app-update.yml does not say «url: {FEED}»"]),
    ("provider: github\nowner: made\nrepo: up\n", ["resources: app-update.yml does not say «provider: generic»",
                                                  f"resources: app-update.yml does not say «url: {FEED}»"]),
], ids=["none", "as the builder writes it", "another address", "another provider"])
def test_the_app_asks_the_address_the_build_was_given(written, wrong, tmp_path):
    # Catches: a release whose window never asks, or asks a test's address; a form the window refuses to read.
    file = tmp_path / "app-update.yml"                                       # in the resources
    if written is not None:                                                  # the builder wrote one
        file.write_text(written, encoding="utf-8")                           # this
    assert native_inspect.feed_wrong(file, FEED) == wrong                    # each difference
    # And a build with none may hold no such file, whatever it says
    assert native_inspect.feed_wrong(file, "") == ([] if written is None else ["resources: app-update.yml names an update"])


@MADE
def test_the_feeds_file_says_this_version_and_names_what_is_there(row, tmp_path):
    # Catches: a release announced under another version, one whose file the release does not hold, another system's
    # feed file beside it, or none at all.
    names = [native_config.filled(name, VALUES) for name in row.packages]    # what a person is given
    for name in names:                                                       # each
        (tmp_path / name).write_bytes(b"package")                            # there
    (tmp_path / "SHA256SUMS").write_text("".join(f"{'0' * 64}  {name}\n" for name in names), encoding="utf-8")  # its sums
    said = lambda version, name: f"version: {version}\nfiles:\n  - url: {name}\n    sha512: AAAA\npath: {name}\n"  # the builder's
    asked = lambda: native_inspect.packages_wrong(tmp_path, names, row.feed, "1.2.3")  # a build with a feed
    assert asked() == [f"packages: no {row.feed}, and a feed is named"]      # nothing to answer with
    (tmp_path / row.feed).write_text(said("1.2.3", names[-1]), encoding="utf-8")  # as it is written
    assert asked() == []                                                     # whole
    assert native_inspect.packages_wrong(tmp_path, names) == [f"packages: {row.feed} describes an update"]  # with no feed: never
    (tmp_path / row.feed).write_text(said("1.2.2", "Orchard.zip"), encoding="utf-8")  # an older build's, renamed since
    assert asked() == [f"packages: {row.feed} does not say version 1.2.3",
                       "packages: the feed names Orchard.zip, which SHA256SUMS does not list"]  # both
    (tmp_path / row.feed).write_text(said("1.2.3", names[-1]), encoding="utf-8")  # right again
    (tmp_path / "latest-linux.yml").write_text(said("1.2.3", names[-1]), encoding="utf-8")  # another system's
    assert asked() == ["packages: latest-linux.yml describes an update"]     # not this one's
