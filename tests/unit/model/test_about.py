"""`model/about`: what the About panel and `ade about` say, from the product's own fields: the name, the version, the
creator (the name of `maintainer` in its `Name <address>` form), the repository, the licence and the notice; a value
that is empty or names a host under `.invalid` is drawn as a placeholder, by the same rule as the packaging build's
(`tools/product.py`). Made-up values only; expected values written out.
"""
import pytest                                                                # a table of cases

from ade.model.about import CREATOR_PLACEHOLDER, NOTICE, REPOSITORY_PLACEHOLDER, about_state  # under test
from tests.unit.test_product import module as product_tool                   # tools/product.py, loaded by its path

TODAY = ("HAIDES", "HAIDES maintainers <maintainers@example.invalid>", "", "0.1.0", "AGPL-3.0-only")  # product.json now


def test_the_repositorys_own_placeholders():
    """The maintainer under `.invalid` and the empty repository are drawn as placeholders; no link."""
    # Catches: a made-up address shown as the creator, an empty repository drawn as nothing, or a link to nowhere.
    state = about_state(*TODAY)                                              # as product.json stands
    assert (state["creator"], state["repository"]) == ("<creator>", "github.com/<owner>/haides")
    assert (CREATOR_PLACEHOLDER, REPOSITORY_PLACEHOLDER) == ("<creator>", "github.com/<owner>/haides")
    assert state["placeholders"] == ["creator", "repository"] and state["repository_url"] is None


def test_real_values_are_shown_as_written_with_their_link():
    """A maintainer `Name <address>` gives its name; an `https://` repository is shown and linked."""
    # Catches: the address shown beside the name, the repository rewritten, a real link not offered.
    state = about_state("HAIDES", "Made-up Name <made-up@example.org>", "https://example.org/made-up/haides",
                        "0.1.0", "AGPL-3.0-only")                            # filled in
    assert (state["creator"], state["repository"]) == ("Made-up Name", "https://example.org/made-up/haides")
    assert state["repository_url"] == "https://example.org/made-up/haides" and state["placeholders"] == []


def test_another_shape_is_a_placeholder_and_a_plain_repository_is_shown_unlinked():
    """A maintainer not in the `Name <address>` form is the placeholder; a repository not `https:` is shown as
    written, with no link."""
    # Catches: an address alone drawn as a person's name, or a link opened to an address that is no web page.
    for maintainer in ("made-up@example.org", "Made-up Name", "<made-up@example.org>"):  # no name, no address
        state = about_state("HAIDES", maintainer, "git@example.org:made-up/haides.git", "0.1.0", "AGPL-3.0-only")
        assert state["creator"] == "<creator>" and state["placeholders"] == ["creator"], maintainer
        assert state["repository"] == "git@example.org:made-up/haides.git" and state["repository_url"] is None
    plain = about_state("HAIDES", "Made-up Name <made-up@example.org>", "http://example.org/made-up", "1", "MIT")
    assert (plain["repository"], plain["repository_url"], plain["placeholders"]) == ("http://example.org/made-up",
                                                                                       None, [])


def test_name_version_licence_and_notice_as_given():
    """Name, version and licence as given; the notice is the module's own words."""
    # Catches: a version or licence taken from anywhere but the files, the notice left out.
    state = about_state("Made-up App", "Made-up Name <made-up@example.org>", "", "9.8.7", "Made-up-1.0")
    assert (state["name"], state["version"], state["licence"]) == ("Made-up App", "9.8.7", "Made-up-1.0")
    assert state["notice"] == NOTICE == ("HAIDES is an independent open-source project. It is not affiliated with, "
                                         "endorsed by or sponsored by the makers of the coding CLIs it runs. Claude and "
                                         "Claude Code are trademarks of Anthropic, PBC; the names of the other CLIs "
                                         "belong to their makers.")
    assert list(state) == ["name", "version", "creator", "repository", "repository_url", "licence", "notice",
                           "placeholders"]                                   # the shape, in order


MAINTAINERS = ("", "  ", "Made-up <made-up@example.invalid>", "Made-up <made-up@made-up.invalid>",
               "Made-up <made-up@example.org>", "Made-up <made-up@invalid.example.org>")  # empty, `.invalid`, real
REPOSITORIES = ("", "https://example.invalid/haides", "https://made-up.invalid", "https://example.org/haides",
                "https://invalid.example.org/haides", "https://example.org/invalid-made-up")  # the same kinds


@pytest.mark.parametrize("maintainer", MAINTAINERS)
@pytest.mark.parametrize("repository", REPOSITORIES)
def test_the_placeholder_rule_is_the_packaging_builds(maintainer, repository):
    """On a table of values, `about_state`'s placeholders agree with `tools/product.py`'s `placeholders` for the
    two fields (that file is not part of the app: the rule is written twice, and this ties the two)."""
    # Catches: About drawing a value the release build refuses as a placeholder, or the reverse (a twin drifted).
    tool = product_tool()                                                    # loaded by its path
    product = {"name": "HAIDES", "slug": "made-up", "appId": "org.example.made-up", "homepage": "https://example.org",
               "maintainer": maintainer, "repository": repository, "copyright": "made-up"}  # the rest real
    expected = ["creator" if f == "maintainer" else f for f in tool.placeholders(product)]  # the tool's verdict
    assert about_state("HAIDES", maintainer, repository, "0.1.0", "AGPL-3.0-only")["placeholders"] == expected
