"""The packaging build's small readers: the product's fields from `product.json`, the one version
number from `pyproject.toml`, the placeholders a build is given, what else a release may not ship, and the shell's
exact Electron pin.

`product.json` names the product in one place: a reader refuses a
file with a field missing, by its name; an empty value means «not chosen yet» and is never replaced by a guess; a
value under the reserved domain `.invalid` is a placeholder a build may use and a release may not. `repository` is
empty or exactly `https://github.com/OWNER/NAME` (`repository_addresses`, the app's own rule, deliberately narrow; the
shell's `product.js` holds the same rule, both checked against `tests/fixtures/repository_forms.json`): from it the
update feed's base and the release's page are derived as written. Beyond those,
`standing` names what a release may not ship though no value of `product.json` marks it: an app id under
`dev.placeholder.`, an angle-bracket placeholder in `NOTICE` or the README, a `NOTICE` copyright line that is not the
one `product.json` gives. These functions only read and judge: the build prints what they find, and its `--release`
switch calls `refuse_placeholders` with what `standing` found.

Not a package (`tools/` holds the repository's own tools): `packaging/build.py` and the checks in `tests/unit/` load
this file by its path. Standard library only, so the build image's interpreter runs it as well. One command, for the
release script: `python3 tools/product.py repository` prints `OWNER/NAME` of `product.json`'s repository, or refuses.
"""
from __future__ import annotations

import json                                                                  # product.json, package.json
import re                                                                    # the maintainer, a version, the domain
import sys                                                                   # the command's streams and exit code
import tomllib                                                               # pyproject.toml
from pathlib import Path                                                     # the files read

FIELDS = ("name", "slug", "appId", "homepage", "maintainer", "repository", "copyright")  # product.json, in order
PLACEHOLDER_DOMAIN = re.compile(r"[@./]invalid(?=[/:>\s]|$)", re.IGNORECASE)  # a host under `.invalid` (RFC 2606)
MAINTAINER = re.compile(r"^\s*(?P<name>[^<>]*\S)\s*<(?P<address>[^<>\s]+@[^<>\s]+)>\s*$")  # `Name <address>`
EXACT = re.compile(r"^\d+\.\d+\.\d+$")                                       # an exact `x.y.z`, no range
ELSEWHERE = re.compile(r"[A-Za-z0-9._-]+==[A-Za-z0-9.]+; sys_platform == '(?:darwin|win32)'")  # another system's alone
PLACEHOLDER_APP_ID = "dev.placeholder."                                      # the app id's prefix until one is chosen
PLACEHOLDER_WORDS = ("creator", "owner")                                     # drawn between angle brackets until chosen
PLACEHOLDER_HOLDERS = ("NOTICE", "README.md")                                # the files a release ships them in
COPYRIGHT_YEAR = "Copyright 2026"                                            # NOTICE's line starts so, then the holder
# The repository's one form, ASCII only, read with `fullmatch` (no newline after it): the host, an owner of 1 to 39
# letters, digits or inner hyphens, a name of 1 to 100 letters, digits, `.`, `_` or `-`
REPOSITORY = re.compile(r"https://github\.com/(?P<account>[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)"
                        r"/(?P<name>[A-Za-z0-9._-]{1,100})")
REPOSITORY_FORM = "https://github.com/OWNER/NAME"                            # the form, as a refusal names it
FEED_SUFFIX, PAGE_SUFFIX = "/releases/latest/download", "/releases/latest"   # the feed's base; the release's page


class ProductError(ValueError):
    """A file the build cannot use as it is: the message names the field or the file."""


def read_product(path: Path) -> dict[str, str]:
    """The fields of `product.json` at `path`, each a string; `ProductError` naming the first field missing or
    not text. An empty value is kept as it is (not chosen yet)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))                # the whole file
    if not isinstance(data, dict):                                           # not an object at all
        raise ProductError(f"{path}: not a JSON object")                     # said
    for field in FIELDS:                                                     # each in the file's order
        if field not in data:                                                # absent
            raise ProductError(f"{path}: the field {field} is missing")      # by its name
        if not isinstance(data[field], str):                                 # a number, a list, null
            raise ProductError(f"{path}: the field {field} is not text")     # by its name
    return {field: data[field] for field in FIELDS}                          # these and no others


def read_version(pyproject: Path) -> str:
    """`[project] version` of `pyproject.toml`: the app's one version number."""
    data = tomllib.loads(Path(pyproject).read_text(encoding="utf-8"))        # the whole file
    version = data.get("project", {}).get("version")                         # the one place it is written
    if not isinstance(version, str) or not version:                          # absent or empty
        raise ProductError(f"{pyproject}: [project] version is missing")     # said
    return version                                                           # as written


def read_licence(pyproject: Path) -> str:
    """`[project] license` of `pyproject.toml`: the licence's id, the one place it is stated (the packages' metadata
    and About read it from there)."""
    data = tomllib.loads(Path(pyproject).read_text(encoding="utf-8"))        # the whole file
    licence = data.get("project", {}).get("license")                         # the one place it is written
    if not isinstance(licence, str) or not licence.strip():                  # absent, empty, or a table
        raise ProductError(f"{pyproject}: [project] license is missing")     # said
    return licence.strip()                                                   # the id, as written


def read_description(pyproject: Path) -> str:
    """`[project] description` of `pyproject.toml`: the one line the deb (Description) and the rpm (Summary) carry
    (no field of `product.json` holds it)."""
    data = tomllib.loads(Path(pyproject).read_text(encoding="utf-8"))        # the whole file
    description = data.get("project", {}).get("description")                 # the one place it is written
    if not isinstance(description, str) or not description.strip():          # absent or empty
        raise ProductError(f"{pyproject}: [project] description is missing")  # said
    return description.strip()                                               # one line, as written


def read_dependencies(pyproject: Path) -> list[str]:
    """`[project] dependencies` of `pyproject.toml`, each an exact `name==version` pin as written (the frozen app
    carries the versions the app is tested with); `ProductError` naming any other form. A pin another system alone has
    (`ELSEWHERE`) is no library of the packages built here, and is left out."""
    data = tomllib.loads(Path(pyproject).read_text(encoding="utf-8"))        # the whole file
    asked = [str(item).strip() for item in data.get("project", {}).get("dependencies", [])]  # as written
    pins = [pin for pin in asked if not ELSEWHERE.fullmatch(pin)]            # what this system installs
    for pin in pins:                                                         # each one
        if not re.fullmatch(r"[A-Za-z0-9._-]+==[A-Za-z0-9.]+", pin):         # a range, an extra, a marker
            raise ProductError(f"{pyproject}: not an exact pin: {pin}")      # named
    return pins                                                              # in the file's order


def placeholders(product: dict[str, str]) -> list[str]:
    """The fields that are placeholders, in the file's order: an empty value, or one that names a host under the
    reserved domain `.invalid`."""
    return [field for field in FIELDS                                        # the file's order
            if not product[field].strip() or PLACEHOLDER_DOMAIN.search(product[field])]  # empty, or `.invalid`


def refuse_placeholders(product: dict[str, str], standing: "list[str] | tuple[str, ...]" = ()) -> None:
    """The release switch: `ProductError` naming every placeholder and every line of `standing` (what `standing()`
    found); nothing when there is none."""
    found = placeholders(product)                                            # in order
    parts = [f"placeholders: {', '.join(found)}"] if found else []           # each by name
    parts += [f"what it may not ship: {'; '.join(standing)}"] if standing else []  # each as `standing` said it
    if parts:                                                                # a release may not use them
        raise ProductError(f"a release cannot be built from {' and from '.join(parts)}")  # all of it, at once


def repository_addresses(repository: str) -> "dict[str, str] | None":
    """`product.json`'s `repository` read by its one form: None when it is empty (not chosen yet); else its `owner`,
    its `name`, the update feed's base `feed` (`…/releases/latest/download`) and the release's page `page`
    (`…/releases/latest`), each the text AS WRITTEN plus its suffix; `ProductError` naming the form for any other."""
    if not repository.strip():                                               # not chosen yet: a placeholder
        return None                                                          # no address
    match = REPOSITORY.fullmatch(repository)                                 # the whole text, no newline after it
    name = match.group("name") if match else ""                              # the second segment
    if match is None or name in (".", "..") or name.endswith(".git"):        # another form, a dot segment, a clone URL
        raise ProductError(f"product.json's repository is not of the form {REPOSITORY_FORM}: {repository!r}")
    return {"owner": match.group("account"), "name": name,                   # the two segments
            "feed": repository + FEED_SUFFIX, "page": repository + PAGE_SUFFIX}  # as written, never parsed again


def main(argv: list[str], root: "Path | None" = None) -> int:
    """`repository`: `OWNER/NAME` of the repository `product.json` (under `root`, the checkout by default) names, on
    one line; 1 with words when it names none or one of another form; 2 for any other command."""
    if argv != ["repository"]:                                               # the one command
        print("usage: tools/product.py repository", file=sys.stderr)         # said
        return 2                                                             # refused
    try:
        product = read_product(Path(root or Path(__file__).resolve().parents[1]) / "product.json")  # the fields
        found = repository_addresses(product["repository"])                  # its form, or refused
    except ProductError as error:                                            # a field missing, another form
        print(f"product: {error}", file=sys.stderr)                          # its words
        return 1                                                             # nothing printed to read as a name
    if found is None:                                                        # empty: nothing to release to
        print("product: product.json names no repository", file=sys.stderr)  # said
        return 1                                                             # refused
    print(f"{found['owner']}/{found['name']}")                               # what `gh --repo` names
    return 0                                                                 # done


def notice_copyright(product: dict[str, str]) -> str:
    """The copyright line `NOTICE` must hold: `copyright` of `product.json` when given (the whole line, a year and a
    holder), else the placeholder line while no copyright is chosen."""
    given = product["copyright"].strip()                                     # the whole line, or nothing yet
    return given or f"{COPYRIGHT_YEAR} <{PLACEHOLDER_WORDS[0]}>"             # the value, or the placeholder line


def standing(root: Path) -> list[str]:
    """What a release may not ship beyond `placeholders()`, one line each, in this order: an app id under
    `dev.placeholder.`, an angle-bracket placeholder in `NOTICE` or `README.md`, a `NOTICE` copyright line that is not
    the one `product.json` gives (`notice_copyright`). `LICENSE` is never read. [] when there is none."""
    product = read_product(Path(root) / "product.json")                      # refused with a field missing
    app_id = product["appId"]                                                # the package's id
    found = [f"appId {app_id} is under {PLACEHOLDER_APP_ID}"] if app_id.startswith(PLACEHOLDER_APP_ID) else []
    texts = {name: (Path(root) / name).read_text(encoding="utf-8") if (Path(root) / name).is_file() else ""
             for name in PLACEHOLDER_HOLDERS}                                # each holder's text, or none
    found += [f"{name} holds <{word}>" for name in PLACEHOLDER_HOLDERS for word in PLACEHOLDER_WORDS
              if f"<{word}>" in texts[name]]                                 # each placeholder, by file
    lines = [line for line in texts["NOTICE"].splitlines() if line.startswith("Copyright")]  # its copyright lines
    wanted = notice_copyright(product)                                       # the one product.json gives
    if lines != [wanted]:                                                    # another, none, or more than one
        found.append(f"NOTICE's copyright line is {lines} where product.json gives {wanted!r}")  # both named
    return found                                                             # empty when a release may ship it


def maintainer_parts(maintainer: str) -> tuple[str, str]:
    """`Name <address>` split into the name and the address the deb and the rpm need; `ProductError` otherwise."""
    match = MAINTAINER.match(maintainer)                                     # the one accepted shape
    if match is None:                                                        # no name, no address, or another shape
        raise ProductError(f"the maintainer is not `Name <address>`: {maintainer!r}")  # said
    return match.group("name"), match.group("address")                       # both parts


def electron_version(package_json: Path) -> str:
    """The exact Electron version the shell pins under `devDependencies` (where `electron-builder` requires it);
    `ProductError` for a range, an absent pin, or one outside `devDependencies`."""
    data = json.loads(Path(package_json).read_text(encoding="utf-8"))        # the shell's package.json
    pinned = data.get("devDependencies", {}).get("electron")                 # the only place it may be
    if not isinstance(pinned, str) or not EXACT.match(pinned):               # absent, elsewhere, or a range
        # Refused, naming the file
        raise ProductError(f"{package_json}: electron is not pinned to an exact version under devDependencies")
    return pinned                                                            # `x.y.z`


if __name__ == "__main__":                                                   # `python3 tools/product.py repository`
    sys.exit(main(sys.argv[1:]))                                             # the command's exit code
