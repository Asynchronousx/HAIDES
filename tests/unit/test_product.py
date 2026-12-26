"""`tools/product.py`: the packaging build's small readers. `product.json` is refused with a field
missing, by the field's name; the version is `pyproject.toml`'s; a placeholder (an empty value, or one under the
reserved domain `.invalid`) is named, and the release switch refuses it; the Electron version is the shell's exact
pin. Made-up files in `tmp_path`, except the two checks that read the repository's own `product.json` and
`pyproject.toml`. The repository's product is named `HAIDES`, the person's spelling, all capitals (it was `ADE`; the
slug is `haides`, and the app id and the rest wait for the account).
"""
import importlib.util                                                        # tools/ is not a package
import json                                                                  # the made-up files
import re                                                                    # a refusal, word for word
import sys                                                                   # the module registered while it loads
import tomllib                                                               # the check's own read of pyproject.toml
from pathlib import Path                                                     # files

import pytest                                                                # raises, tmp_path

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
CLEAN = {"name": "Orchard", "slug": "orchard", "appId": "org.example.orchard",  # a product with no placeholder
         "homepage": "https://orchard.example.org", "maintainer": "Orchard team <team@orchard.example.org>",
         "repository": "https://example.org/orchard.git", "copyright": "Copyright 2026 Orchard team"}


_LOADED = {}                                                                 # one load per run: one ProductError class


def module():
    """`tools/product.py`, loaded from its file once (a second load would make a second `ProductError` class)."""
    if "product" not in _LOADED:                                             # the first check to ask
        spec = importlib.util.spec_from_file_location("tools_product", REPO / "tools" / "product.py")
        loaded = importlib.util.module_from_spec(spec)                       # not run yet
        sys.modules[spec.name] = loaded                                      # registered while it runs
        spec.loader.exec_module(loaded)                                      # run: its functions defined
        _LOADED["product"] = loaded                                          # kept for the others
    return _LOADED["product"]                                                # read by the checks


def written(folder: Path, name: str, data) -> Path:
    """`data` written as JSON to `folder/name`; its path."""
    path = folder / name                                                     # the test's own
    path.write_text(json.dumps(data), encoding="utf-8")                      # as given
    return path                                                              # read by the reader


def test_the_repository_product_is_read_whole():
    # Catches a reader that drops or renames a field of the real file.
    product = module().read_product(REPO / "product.json")                   # the real one
    assert sorted(product) == sorted(["name", "slug", "appId", "homepage", "maintainer", "repository", "copyright"])
    assert product["slug"] == "haides"                                       # the slug, written out
    assert product["name"] == "HAIDES"                                       # the name, as the person wrote it


@pytest.mark.parametrize("field", ["name", "slug", "appId", "homepage", "maintainer", "repository", "copyright"])
def test_a_missing_field_is_refused_by_name(tmp_path, field):
    # Catches a build that goes on with a field absent (a guess, or a crash with no name).
    data = {k: v for k, v in CLEAN.items() if k != field}                    # one field left out
    with pytest.raises(module().ProductError, match=rf"\b{field}\b"):        # named
        module().read_product(written(tmp_path, "product.json", data))


def test_a_value_that_is_not_text_is_refused_by_name(tmp_path):
    # Catches a number or a list taken as a name.
    with pytest.raises(module().ProductError, match=r"\bslug\b"):            # named
        module().read_product(written(tmp_path, "product.json", {**CLEAN, "slug": 7}))


def test_the_version_is_pyprojects(tmp_path):
    # Catches a second version number kept anywhere but pyproject.toml.
    own = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert module().read_version(REPO / "pyproject.toml") == own             # the check's own read
    made = tmp_path / "pyproject.toml"                                       # a made-up one
    made.write_text('[project]\nname = "x"\nversion = "9.8.7"\n', encoding="utf-8")
    assert module().read_version(made) == "9.8.7"                            # written out


def test_placeholders_are_named_in_the_files_order():
    # Catches a placeholder passed over in silence (an empty value or an address under `.invalid`).
    given = {**CLEAN, "homepage": "https://example.invalid/ade", "maintainer": "Team <team@example.invalid>",
             "repository": "", "copyright": ""}                              # four placeholders
    assert module().placeholders(given) == ["homepage", "maintainer", "repository", "copyright"]
    assert module().placeholders(CLEAN) == []                                # none
    assert module().placeholders({**CLEAN, "homepage": "https://invalid.example.org"}) == []  # not the domain


def test_the_release_switch_refuses_each_placeholder_by_name():
    # Catches a release built from a placeholder.
    given = {**CLEAN, "homepage": "https://example.invalid/ade", "copyright": ""}  # two placeholders
    with pytest.raises(module().ProductError, match=r"homepage.*copyright"):  # both named, in order
        module().refuse_placeholders(given)
    module().refuse_placeholders(CLEAN)                                      # none: nothing raised


def test_the_maintainer_is_split_into_name_and_address():
    # Catches an author the deb and the rpm cannot name.
    assert module().maintainer_parts("Orchard team <team@orchard.example.org>") == (
        "Orchard team", "team@orchard.example.org")                          # written out
    for bad in ("Orchard team", "<team@orchard.example.org>", "Orchard team <>"):  # no address, no name, empty
        with pytest.raises(module().ProductError, match="maintainer"):       # refused
            module().maintainer_parts(bad)


def test_the_electron_version_is_the_shells_exact_pin(tmp_path):
    # Catches a range, or an `electron` outside devDependencies, taken as a version.
    pin = {"name": "shell", "version": "0.0.0", "devDependencies": {"electron": "45.5.0"}}
    assert module().electron_version(written(tmp_path, "a.json", pin)) == "45.5.0"  # written out
    for bad in ({**pin, "devDependencies": {"electron": "^45.5.0"}},         # a range
                {**pin, "devDependencies": {}},                              # absent
                {"name": "shell", "version": "0.0.0", "dependencies": {"electron": "45.5.0"}}):  # not a dev one
        with pytest.raises(module().ProductError, match="electron"):         # refused
            module().electron_version(written(tmp_path, "b.json", bad))


def test_the_apps_libraries_are_pyprojects_exact_pins(tmp_path):
    # Catches a build that freezes other versions of the app's libraries than the ones it is tested with.
    assert module().read_dependencies(REPO / "pyproject.toml") == [          # written out, as pyproject.toml has them
        "aiohttp==3.14.5", "watchfiles==1.3.0", "pygments==2.21.0"]
    made = tmp_path / "pyproject.toml"                                       # a range among exact pins
    made.write_text('[project]\nname = "x"\nversion = "1.0"\ndependencies = ["a==1.0", "b>=2"]\n', encoding="utf-8")
    with pytest.raises(module().ProductError, match=r"b>=2"):                # refused, named
        module().read_dependencies(made)


def test_a_library_of_another_system_is_left_out_and_any_other_marker_is_refused(tmp_path):
    # Catches a build that asks for a library its own system does not have, or one that drops a library unseen.
    made = tmp_path / "pyproject.toml"                                       # one pin for each kind
    head = '[project]\nname = "x"\nversion = "1.0"\ndependencies = ["a==1.0", '  # the rest is the case's
    made.write_text(head + '"b==2.0; sys_platform == \'win32\'"]\n', encoding="utf-8")  # exact, and elsewhere alone
    assert module().read_dependencies(made) == ["a==1.0"]                    # not this build's
    for other in ("b==2.0; python_version < '3'", "b>=2; sys_platform == 'win32'", "b==2.0; sys_platform == 'linux'"):
        made.write_text(head + f'"{other}"]\n', encoding="utf-8")            # a marker that is none of the two
        with pytest.raises(module().ProductError, match=re.escape(other)):   # refused, named
            module().read_dependencies(made)


def test_the_description_is_pyprojects(tmp_path):
    # Catches a deb with an empty Description and an rpm whose Summary is `_`.
    assert module().read_description(REPO / "pyproject.toml") == (           # written out, as pyproject.toml has it
        "All your agentic coding sessions, finally in one place.")
    made = tmp_path / "pyproject.toml"                                       # one with none
    made.write_text('[project]\nname = "x"\nversion = "1.0"\n', encoding="utf-8")
    with pytest.raises(module().ProductError, match="description"):          # refused, named
        module().read_description(made)


PLACEHOLDER_LINE = "Copyright 2026 <creator>"                                # NOTICE's line while no copyright is given
FILLED_LINE = "Copyright 2026 Orchard team"                                  # a whole line: a year and a holder


def tree(root: Path, product: dict, notice_line: str, readme: str = "# Orchard\n") -> Path:
    """A made-up tree under `root`: its product.json, a NOTICE with one copyright line, a README; the root."""
    root.mkdir(parents=True, exist_ok=True)                                  # the made-up checkout
    written(root, "product.json", product)                                   # its product
    (root / "NOTICE").write_text(f"Orchard\n{notice_line}\n\nA made-up notice.\n", encoding="utf-8")  # one line
    (root / "README.md").write_text(readme, encoding="utf-8")                # its README
    return root                                                              # read by `standing`


def test_the_notices_copyright_line_is_product_jsons_both_ways(tmp_path):
    # Catches: a NOTICE that keeps the placeholder line once product.json gives the copyright, or one that names a holder
    # while product.json gives none; and the repository's own pair out of step.
    tool = module()                                                          # the readers
    product = tool.read_product(REPO / "product.json")                       # the real one
    lines = [line for line in (REPO / "NOTICE").read_text(encoding="utf-8").splitlines() if line.startswith("Copyright")]
    assert lines == [tool.notice_copyright(product)]                         # the repository's pair agrees
    assert tool.notice_copyright({**CLEAN, "copyright": ""}) == PLACEHOLDER_LINE  # empty: the placeholder line
    assert tool.notice_copyright(CLEAN) == FILLED_LINE                       # given: that whole line
    tied = [line for line in tool.standing(tree(tmp_path / "a", CLEAN, PLACEHOLDER_LINE)) if "copyright" in line]
    assert len(tied) == 1 and FILLED_LINE in tied[0], tied                   # the line product.json gives, named
    tied = [line for line in tool.standing(tree(tmp_path / "b", {**CLEAN, "copyright": ""}, FILLED_LINE))
            if "copyright" in line]                                          # a holder NOTICE names on its own
    assert len(tied) == 1 and PLACEHOLDER_LINE in tied[0], tied              # the placeholder line wanted, named
    assert not [line for line in tool.standing(tree(tmp_path / "c", {**CLEAN, "copyright": ""}, PLACEHOLDER_LINE))
                if "copyright" in line]                                      # in step: no line on the copyright


def test_standing_names_what_a_release_may_not_ship(tmp_path):
    # Catches: a release built with the placeholder app id, with the angle-bracket placeholders in NOTICE or the README,
    # or a check that names something on a tree with every value filled in.
    tool = module()                                                          # the readers
    today = tool.standing(REPO)                                              # the repository as it is
    assert today == [], today                                                # its id and its holder are chosen
    unnamed = tool.standing(tree(tmp_path / "unnamed", {**CLEAN, "copyright": ""}, PLACEHOLDER_LINE))  # no holder
    assert any("NOTICE" in line and "<creator>" in line for line in unnamed), unnamed  # the placeholder named
    assert tool.standing(tree(tmp_path / "filled", CLEAN, FILLED_LINE)) == []  # every value filled: nothing
    owner = tree(tmp_path / "owner", CLEAN, FILLED_LINE, "# Orchard\ngithub.com/<owner>/orchard\n")  # planted
    assert [line for line in tool.standing(owner) if "<owner>" in line and "README.md" in line], tool.standing(owner)
    placeholder = tree(tmp_path / "id", {**CLEAN, "appId": "dev.placeholder.orchard"}, FILLED_LINE)  # the id alone
    assert len(tool.standing(placeholder)) == 1 and "appId" in tool.standing(placeholder)[0]


def test_the_angle_bracket_placeholders_stand_only_where_they_are_drawn():
    # Catches: a placeholder left in the README, a document or the code, where a release would ship it; or a second
    # copyright line written with it.
    from tests.guard.listing import tracked                                  # the files of git's index
    allowed = {"NOTICE", "ade/model/about.py", "docs/guide.md"}              # where they are drawn, and the tests
    found = {}                                                               # file → its lines with one
    for rel in tracked(REPO):                                                # every tracked file
        if rel.startswith("docs/diary/") or not (REPO / rel).is_file():      # the build's diary is never exported
            continue                                                         # the next one
        text = (REPO / rel).read_text(encoding="utf-8", errors="replace")    # binary files read as replaced text
        lines = [line for line in text.splitlines() if "<creator>" in line or "<owner>" in line]  # its holders
        if lines and rel not in allowed and not rel.startswith("tests/"):    # anywhere else
            found[rel] = lines                                               # named
    assert found == {}, found                                                # nowhere else, the README included
    notice = (REPO / "NOTICE").read_text(encoding="utf-8").splitlines()      # the notice's lines
    assert [line for line in notice if "<creator>" in line or "<owner>" in line] == []  # none: its holder is chosen


FORMS = json.loads((REPO / "tests" / "fixtures" / "repository_forms.json").read_text(encoding="utf-8"))  # shared
FORM_WORDS = "not of the form https://github.com/OWNER/NAME"                 # the refusal's words


@pytest.mark.parametrize("case", FORMS["accepted"], ids=lambda case: case["text"][19:40])
def test_a_repository_of_the_one_form_gives_its_two_addresses_as_written(case):
    # Catches: the one accepted form refused (no release could name its feed), or a derived address rewritten
    # (parsed and written again, a slash added or dropped) instead of the text as written plus its two suffixes.
    assert module().repository_addresses(case["text"]) == {
        "owner": case["owner"], "name": case["name"],                        # the two segments
        "feed": case["text"] + "/releases/latest/download",                  # the feed's base, to the letter
        "page": case["text"] + "/releases/latest"}                           # the release's page, to the letter


@pytest.mark.parametrize("case", FORMS["refused"], ids=lambda case: case["shows"])
def test_a_repository_of_any_other_form_is_refused_naming_the_form(case):
    # Catches: a loose reading that lets through another scheme, host, port, user part, a path that is not exactly
    # two plain segments, a dot segment, a `.git` name, a hyphen where GitHub allows none, or a newline or a space.
    with pytest.raises(module().ProductError, match=FORM_WORDS):             # refused, the form named
        module().repository_addresses(case["text"])


def test_an_empty_repository_names_no_address():
    # Catches: «not chosen yet» refused as a form (no build could run before the repository exists) or given an address.
    assert module().repository_addresses("") is None and module().repository_addresses("  ") is None


def test_the_repository_command_prints_owner_and_name_or_refuses(tmp_path, capsys):
    # Catches: the release script reading another repository than product.json's, or going on with an empty or a
    # malformed one (the draft would then go where the feed does not point).
    root = tmp_path                                                          # a made-up checkout
    written(root, "product.json", {**CLEAN, "repository": FORMS["accepted"][0]["text"]})  # the real form
    assert module().main(["repository"], root) == 0                          # answered
    assert capsys.readouterr().out == "Asynchronousx/HAIDES\n"               # owner/name, one line
    for bad, words in (("", "names no repository"), ("https://github.com/Asynchronousx/HAIDES/", FORM_WORDS)):
        written(root, "product.json", {**CLEAN, "repository": bad})          # empty, then another form
        assert module().main(["repository"], root) == 1                      # refused
        said = capsys.readouterr()                                           # its words
        assert said.out == "" and words in said.err, said                    # nothing printed to read as a name
    assert module().main(["another"], root) == 2                             # an unknown command: usage


def test_the_licence_is_pyprojects(tmp_path):
    # Catches: packages told another licence than the one pyproject.toml states, or a build that goes on with none.
    own = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["license"]
    assert module().read_licence(REPO / "pyproject.toml") == own == "AGPL-3.0-only"  # the check's own read
    made = tmp_path / "pyproject.toml"                                       # a made-up one
    made.write_text('[project]\nname = "x"\nversion = "1.0"\nlicense = "MIT"\n', encoding="utf-8")
    assert module().read_licence(made) == "MIT"                              # written out
    made.write_text('[project]\nname = "x"\nversion = "1.0"\n', encoding="utf-8")  # none stated
    with pytest.raises(module().ProductError, match="license"):              # refused, named
        module().read_licence(made)
