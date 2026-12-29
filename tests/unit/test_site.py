"""The four pages of `site/`, read as files (no browser): every local address they name exists, nothing loads from a
host the project does not own (the research page's source links lead away when pressed, and load nothing), the media
stay within their budget, the content security policy is each page's own line, every picture says what it shows, the
film is silent until asked, fetched once it is in view, and every place that names its length names the same one, each
step that the page plays or lets be tried has its picture and its place, the front page is whole without its scripts
and as short as it was decided, and nothing inline needs the policy loosened. The site is served under `/HAIDES/`, so
every local address is relative.
"""
import re                                                                    # the addresses' forms
import struct                                                                # an mp4's boxes, read with no library
from html.parser import HTMLParser                                           # the page's tags, read with no library
from pathlib import Path                                                     # files
from urllib.parse import urlsplit                                            # an address's scheme and host

from ade.model import notify, orders                                        # its notices; what an order says
from ade.model.settings import Settings                                      # how the app is before anything is chosen
from tests.guard.jswalk import JsFile                                        # the page script, parsed

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SITE = REPO / "site"                                                         # the site's folder, served as it is
FRONT, TOUR, CALM, PRIVACY = (SITE / f"{name}.html" for name in ("index", "tour", "calm", "privacy"))  # its pages
PAGES = (FRONT, TOUR, CALM, PRIVACY)                                         # all four; the tour's leads to the film
SCRIPTS = {FRONT: ["site.js", "film.js", "mist.js", "fog.js", "hand.js", "plays.js", "live.js", "guard.js", "start.js",
                   "steps.js", "stage.js", "hound.js"], TOUR: [], CALM: [], PRIVACY: []}  # each page's, files of the site
BORROWED = {"mist.js": "start_mist.js", "dog.js": "start_dog.js", "gate.js": "start_gate.js"}  # the app's own, whole
FILM, STYLE = SITE / "film.js", SITE / "site.css"                            # the front page's film's script; the sheet
STEPS, PLAYS = SITE / "steps.js", SITE / "plays.js"                          # what is shown step by step, and where
CARDS = {"list": "card-list", "agent": "card-lead", "models": "card-models", "needs": "card-needs",
         "own": "card-window", "account": "card-accounts", "bring": "card-bring", "close": "card-return",
         "yours": "yours"}                                                   # a line of the page → the README's card
WAYS = ("one", "few", "many", "lead", "come")                                # the five answers to «How many sessions?»
TEXT_KINDS = (".html", ".css", ".js", ".svg")                                # the files that can name an address
ALLOWED = (re.compile(r"^https://github\.com/Asynchronousx/HAIDES(?:[/?#].*)?$"),  # the repository and its pages
           re.compile(r"^https://haides\.dev/.*$"))                          # the site itself (the og: tags)
CITED = frozenset({"doi.org", "developer.apple.com", "developer.gnome.org",
                   "www.nngroup.com", "www.w3.org"})                         # the research page's sources' hosts
ABSOLUTE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")                   # a scheme, or a host with no scheme
URL_IN_TEXT = re.compile(r"(?:https?:)?//[\w.-]+\.[a-z]{2,}[^\s\"'<>)]*")    # an address written anywhere in a text
CSS_URL = re.compile(r"url\(\s*[\"']?([^\"')]+)[\"']?\s*\)")                 # an address of the style sheet
XMLNS = re.compile(r"\sxmlns(?::\w+)?=\"[^\"]*\"")                           # a drawing's namespace: a name, never fetched
REFERENCING = {"href", "src", "poster", "srcset"}                            # the attributes that load or link
# The budgets. The film is about 9.3 MB: nothing of it is fetched until it is in view, and GitHub Pages serves it by
# byte ranges, so a visitor downloads what is watched. The whole site is the film in two encodings (WebM first, MP4
# where a browser has no VP9: a visitor fetches one), the pictures of each step, fetched one step ahead, the README's
# animations and the font.
SITE_BYTES, FILE_BYTES = 40_000_000, 12_000_000                              # the budgets: the whole site, one file
SCRIPT_LINES, FUNCTION_LINES = 400, 50                                       # a page script's budgets
FRONT_WORDS, README_WORDS = 1_050, 1_350  # at most, each; 880 and 1,200 until both said why and what comes next
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}  # no end tag
POLICED = ("default-src", "img-src", "media-src", "style-src", "script-src")  # each `'self'` and nothing else
LINE = re.compile(r'<li data-show="(\w+)" data-alt="([^"]*)"><h4>(.*?)</h4>')  # a line of an answer, each its pictures
PICTURE = re.compile(r'\b(?:show|held|own|carries): "([\w-]+)"')              # a step's picture, by its name
SHOWN = re.compile(r"\b(\d+):([0-5]\d)\b")                                   # a time as the page shows it, m:ss
CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")                               # a rule: its selectors, its body
SAID = re.compile(r"\b(\d+) minutes? (\d+)\b")                               # a length as a label says it


class Page(HTMLParser):
    """Every start tag of a page as (tag, attributes, the roles of the open elements around it), and the text of each
    `<script>` and `<style>` element."""

    def __init__(self):
        """Nothing read yet."""
        super().__init__(convert_charrefs=True)                              # entities read as text
        self.tags: "list[tuple[str, dict, tuple]]" = []                      # (tag, attributes, roles around it)
        self.open: "list[tuple[str, str, bool]]" = []                        # (tag, role, unseen) of the open elements
        self.bodies: "dict[str, str]" = {"script": "", "style": ""}          # the text inside each kind
        self.words: "list[str]" = []                                         # the words that are seen on the page

    def handle_starttag(self, tag, attrs):
        """One tag: kept with the roles of the elements around it."""
        found = {name: (value if value is not None else "") for name, value in attrs}  # a bare attribute is ""
        self.tags.append((tag, found, tuple(role for _, role, _ in self.open if role)))  # with what holds it
        if tag not in VOID:                                                  # an element that has an end
            self.open.append((tag, found.get("role", ""), "sr" in found.get("class", "").split()))  # now open

    def handle_endtag(self, tag):
        """The innermost open element of that name closes."""
        for i in range(len(self.open) - 1, -1, -1):                          # from the innermost
            if self.open[i][0] == tag:                                       # this one
                del self.open[i:]                                            # closed, with what it held
                break                                                        # done

    def handle_data(self, data):
        """Text inside a `<script>` or `<style>` is kept."""
        if self.open and self.open[-1][0] in self.bodies:                    # inside one of the two
            self.bodies[self.open[-1][0]] += data                            # its body
        elif any(one[0] == "body" for one in self.open) and not any(one[2] for one in self.open):  # what is seen
            self.words += data.split()                                       # word by word

def page(path: Path = FRONT) -> Page:
    """A page of the site, read; the front one when none is named."""
    parsed = Page()                                                          # a new reader
    parsed.feed(path.read_text(encoding="utf-8"))                            # the whole page
    return parsed                                                            # its tags and bodies


def addresses(parsed: Page) -> "list[tuple[str, str, str]]":
    """Every address an attribute of the page names, as (tag, attribute, address): each of a `srcset` without its
    size, and the `content` of the `og:` and `twitter:` tags too."""
    out = []                                                                 # in the page's order
    for tag, attrs, _ in parsed.tags:                                        # each tag
        for name, value in attrs.items():                                    # each attribute
            if name == "srcset":                                             # several, with sizes
                out += [(tag, name, part.split()[0]) for part in value.split(",") if part.strip()]  # each address
            elif name in REFERENCING:                                        # one address
                out.append((tag, name, value))                               # kept
        if tag == "meta" and attrs.get("property", attrs.get("name", "")).startswith(("og:", "twitter:")):
            content = attrs.get("content", "")                               # what the tag says
            out += [(tag, "content", content)] if ABSOLUTE.match(content) else []  # an image's address
    return out                                                               # every one


def references(parsed: Page) -> "list[str]":
    """Every address an attribute of the page names, its tag and attribute left out."""
    return [address for _, _, address in addresses(parsed)]                  # the addresses alone


def local(address: str) -> "Path | None":
    """The file a relative address names, its query and fragment dropped; None for a fragment alone or an absolute
    address."""
    if ABSOLUTE.match(address) or address.startswith("#"):                   # elsewhere, or a place on the page
        return None                                                          # not a file of the site
    return SITE / address.split("#")[0].split("?")[0]                        # the file


def allowed(address: str) -> bool:
    """True for an address under the repository or the site itself."""
    return any(form.match(address) for form in ALLOWED)                      # one of the two


def cited(address: str) -> bool:
    """True for an `https` address on one of the research section's source hosts, the host compared whole."""
    parts = urlsplit(address)                                                # scheme, host, path
    return parts.scheme == "https" and parts.hostname in CITED and parts.port is None  # a source, as written


def policy(parsed: Page) -> "dict[str, list[str]]":
    """The page's content security policy, directive → sources; empty when the page has none."""
    metas = [a for t, a, _ in parsed.tags if t == "meta" and a.get("http-equiv", "").lower() == "content-security-policy"]
    if len(metas) != 1:                                                      # none, or two that would combine
        return {}                                                            # no single policy
    directives = [d.split() for d in metas[0].get("content", "").split(";") if d.split()]  # each, as words
    return {d[0]: d[1:] for d in directives}                                 # name → its sources


def film_seconds(path: Path) -> float:
    """A film's length in seconds, from the `mvhd` box inside its `moov` box (version 0 or 1); `ValueError` when the
    file has none."""
    data, at = path.read_bytes(), 0                                          # the whole file; the first top-level box
    while at + 8 <= len(data):                                               # each top-level box
        size, kind = struct.unpack(">I4s", data[at:at + 8])                  # its size and its kind
        head = 16 if size == 1 else 8                                        # a 64-bit size follows the kind
        size = struct.unpack(">Q", data[at + 8:at + 16])[0] if size == 1 else (size or len(data) - at)  # 0: to the end
        if kind == b"moov":                                                  # the film's description
            inner = at + head                                                # its first child
            while inner + 8 <= at + size:                                    # each child
                length, child = struct.unpack(">I4s", data[inner:inner + 8])  # its size and kind
                if child == b"mvhd":                                         # the film's header
                    wide = data[inner + 8] == 1                              # version 1: 64-bit times
                    scale, units = (struct.unpack(">IQ", data[inner + 28:inner + 40]) if wide
                                    else struct.unpack(">II", data[inner + 20:inner + 28]))  # units a second, units
                    return units / scale                                     # seconds
                inner += max(length, 8)                                      # the next child
        at += max(size, 8)                                                   # the next box
    raise ValueError(f"{path.name}: no mvhd box")                            # not a film this reader knows


def video(parsed: Page, ident: str) -> dict:
    """The attributes of the page's `<video>` of that id."""
    return next(a for t, a, _ in parsed.tags if t == "video" and a.get("id") == ident)  # the one


def code(path: Path) -> str:
    """A script's source without the lines that only explain it."""
    return re.sub(r"^\s*//.*$", "", path.read_text(encoding="utf-8"), flags=re.M)  # the statements alone


def lines_of(path: Path) -> "list[tuple[str, list[str]]]":
    """Each line of `steps.js`, or each play of `plays.js`, as (its name, its steps as they are written)."""
    first = code(path).split("\nconst ")[1]                                  # the first table: the steps
    return [(name, re.findall(r"^    \{.*\},$", body, re.M))                 # a step on a line of its own
            for name, body in re.findall(r"^  (\w+): \[\n(.*?)^  \],$", first, re.S | re.M)]


def free() -> "set[str]":
    """The pictures of the line that is free to press: one for each pair of its two rows of choices."""
    rows = re.findall(r"^      \{ (.*) \},$", code(STEPS), re.M)              # the palettes; the icons
    palettes, icons = [re.findall(r'(?:"([\w-]+)"|(\w+)): \[', row) for row in rows]  # each choice by its name
    return {f"yours-{a or b}-{c or d}" for a, b in palettes for c, d in icons}  # as `stage.js` puts them together


def live() -> "set[str]":
    """The pictures of the first screen: each CLI's session open, alone or while one of the others asks; near."""
    clis = re.findall(r'data-cli="(\w+)"', FRONT.read_text(encoding="utf-8"))  # the six
    return {f"live-{a}" for a in clis} | {
        f"live-{a}-{b}" for a in clis for b in clis if a != b}               # as `live.js` puts them together


def test_every_local_address_of_every_page_exists():
    # Catches: a page, picture, film, poster, icon, font, style sheet or script named by a page or the style sheet but
    # not shipped in `site/`; a jump to a place no page has; one name given to two places, so that a button of the
    # second works on the first.
    for path in PAGES:                                                       # each page
        named = [a for a in references(page(path)) if local(a) is not None]  # its relative addresses
        assert len(named) >= (2 if path == TOUR else 10), path.name          # its icons, its sheet, its links read
        assert [a for a in named if not local(a).is_file()] == [], path.name  # each one a file of the site
        assert [a for a in named if a.startswith("/")] == [], path.name      # relative: the site lives under /HAIDES/
        jumps = [(local(a) or path, a.split("#")[1]) for a in references(page(path))  # each jump: its page, its place
                 if "#" in a and not ABSOLUTE.match(a)]
        assert [j for j in jumps if j[1] not in {t[1].get("id") for t in page(j[0]).tags}] == [], path.name
        marks = [a["id"] for _, a, _ in page(path).tags if "id" in a]         # each place of the page
        assert sorted(marks) == sorted(set(marks)), path.name                # once: a script finds the first alone
    fonts = [a for a in CSS_URL.findall(STYLE.read_text(encoding="utf-8")) if local(a) is not None]  # the sheet's
    assert fonts and [a for a in fonts if not local(a).is_file()] == []      # the one face shipped


def test_no_address_leaves_for_another_host():
    # Catches: a font, a script, an analytics call, a picture or a link pointing to a host the project does not own.
    # A source of the research page may be a link (`<a href>`) to its publisher's host: following a link is a
    # navigation the reader asks for, not a load, so viewing the page still fetches nothing from that host. Every
    # other attribute, the style sheet's `url()` and the script stay on the site.
    outside = [f"{path.name} <{tag} {name}>: {a}" for path in PAGES for tag, name, a in addresses(page(path))
               if ABSOLUTE.match(a) and not allowed(a) and not (tag == "a" and name == "href" and cited(a))]
    for file in sorted(SITE.rglob("*")):                                     # every text file of the site
        if file.suffix in TEXT_KINDS:                                        # one that can name an address
            text = XMLNS.sub("", file.read_text(encoding="utf-8"))           # a drawing's namespace is no request
            outside += [f"{file.name}: {a}" for a in URL_IN_TEXT.findall(text)  # written anywhere
                        if not allowed(a) and not (file == CALM and cited(a))]  # a source's link, in its page alone
    assert outside == []                                                     # the repository, the site, the sources


def test_the_allowed_forms_refuse_a_lookalike():
    # Catches: an allow-list that a longer owner name or another site's path would pass.
    assert allowed("https://github.com/Asynchronousx/HAIDES/releases/latest")  # a path under the repository
    assert allowed("https://haides.dev/social-preview.png")                      # the site's own picture
    assert not allowed("https://github.com/Asynchronousx/HAIDES-fork")      # another repository
    assert not allowed("https://github.com/Asynchronousx")                   # the owner's page
    assert not allowed("https://fonts.googleapis.com/css2?family=Hack")      # an outside font


def test_the_cited_hosts_are_exactly_the_sources_of_the_research_page():
    # Catches: a source host listed but no longer linked (the list grows stale), a link to a host not listed, or a
    # host test that a longer name, a plain-http link or a host named only in the path would pass.
    linked = {urlsplit(a).hostname for tag, name, a in addresses(page(CALM))  # the hosts its links name
              if tag == "a" and name == "href" and ABSOLUTE.match(a) and not allowed(a)}  # outside the project's own
    assert linked == CITED                                                   # each one listed, each listed one used
    assert cited("https://doi.org/10.1145/1357054.1357072")                  # a source as the page writes it
    assert not cited("http://doi.org/10.1145/1357054.1357072")               # not over plain http
    assert not cited("https://doi.org.example.com/")                         # a longer host
    assert not cited("https://example.com/?to=https://doi.org/")             # the host named only in the query


def test_the_site_stays_within_its_size_budget():
    # Catches: a film or picture swapped for a larger one that GitHub Pages would serve slowly to every visitor.
    files = [f for f in SITE.rglob("*") if f.is_file()]                      # everything published
    assert sum(f.stat().st_size for f in files) <= SITE_BYTES                # the whole site
    assert [f.name for f in files if f.stat().st_size > FILE_BYTES] == []    # no single file over its share


def test_the_content_security_policy_keeps_every_load_on_the_site():
    # Catches: a page with no policy, two policies, or one that lets a style, script, picture or film load elsewhere.
    for path in PAGES:                                                       # each page has its own
        found = policy(page(path))                                           # directive → sources
        assert found.get("default-src") == ["'self'"], path.name             # the default: the site alone
        assert {n: found[n] for n in POLICED if n in found and found[n] != ["'self'"]} == {}, path.name  # none wider


def test_nothing_inline_needs_the_policy_loosened():
    # Catches: a `style=` attribute, a `<style>` or `<script>` body, or an `on…=` handler the policy would refuse.
    for path in PAGES:                                                       # each page
        parsed = page(path)                                                  # read
        inline = [(t, n) for t, a, _ in parsed.tags for n in a if n == "style" or n.startswith("on")]  # attributes
        assert inline == [], path.name                                       # none
        assert parsed.bodies["style"].strip() == "" and parsed.bodies["script"].strip() == "", path.name  # no body
        assert [a.get("src") for t, a, _ in parsed.tags if t == "script"] == SCRIPTS[path], path.name  # files alone


def test_every_picture_says_what_it_shows():
    # Catches: an `<img>` with no `alt`, which a screen reader would read as its file name; a line of an answer whose
    # pictures, put in by the script, would have no words; a terminal beside the window read out on top of its name.
    images = [a for path in PAGES for t, a, _ in page(path).tags if t == "img"]  # every picture of every page
    assert len(images) >= 10 and [a.get("src") for a in images if "alt" not in a] == []  # each has one
    beside = [a for a in images if a["src"].startswith("media4/term-")]      # a terminal of each CLI: its name and its
    assert len(beside) == 6 and {a["alt"] for a in beside} == {""}           # state stand over it as words
    shown = [a for a in images if a["src"].startswith("media") and a not in beside]  # the two windows, the first day's
    assert len(shown) == 3 and [a["src"] for a in shown if len(a["alt"]) < 20] == []  # each one described in words
    said = LINE.findall(FRONT.read_text(encoding="utf-8"))                   # each line's words for its pictures
    assert len(said) == 10 and [name for name, alt, _ in said if len(alt) < 20] == []  # none without


def test_a_link_to_the_site_shows_its_picture():
    # Catches: a link shared elsewhere with a cut picture, or one that says nothing to a reader who cannot see it. The
    # size is the one GitHub's page on the social preview asks for, so the same file serves there.
    picture = SITE / "social-preview.png"                                    # the site's own
    head = picture.read_bytes()[:24]                                         # its signature and its first chunk
    assert head[1:4] == b"PNG" and struct.unpack(">II", head[16:24]) == (1280, 640)  # twice as wide as high
    assert picture.stat().st_size < 1_000_000                                # under GitHub's megabyte
    for path in (FRONT, CALM, PRIVACY):                                      # the pages that are shared
        told = {a["property"]: a["content"] for t, a, _ in page(path).tags if t == "meta" and "property" in a}  # og: tags
        assert told["og:image"] == "https://haides.dev/social-preview.png" and len(told["og:image:alt"]) >= 40, path.name


def test_the_readme_shows_the_sites_features_and_says_the_same_of_their_pictures():
    # Catches: a picture renamed or taken away and still named by the README; a picture described in other words in one
    # of the two; a feature that only one of them has. The names differ on purpose: the README's say what it does, the
    # page's what a person does.
    text = (REPO / "README.md").read_text(encoding="utf-8")                  # the README, as text
    readme = Page()                                                          # its tags are HTML too
    readme.feed(text)                                                        # read with the same reader
    named = [a.split("#")[0] for a in references(readme) if a.startswith(("site/", ".github/"))]  # the theme's mark off
    assert len(named) >= 30 and [a for a in named if not (REPO / a).is_file()] == []  # each one there
    here = {a["src"]: a["alt"] for t, a, _ in readme.tags if t == "img"}     # what it says of each
    names = re.findall(r"<p><b>(.+?)\.</b>", text)                            # the features, as it calls them
    there = {line: alt for line, alt, _ in LINE.findall(FRONT.read_text(encoding="utf-8"))}  # the page's: line → words
    assert len(names) == len(set(names)) == len(CARDS)                       # nine, each once
    assert set(there) - set(CARDS) == {"alone"} and set(CARDS) <= set(there)  # the page has them all, and one more:
    assert "\n- Hide the list and work in full screen\n" in text              # it stands in the README's list below them
    assert [n for n in CARDS if here.get(f"site/media2/{CARDS[n]}.webp") != there[n]] == []  # word by word


def test_the_readme_moves_only_where_that_is_welcome_and_no_button_is_seen_twice():
    # Catches: an animation with no still picture for a reader whose system asks for less motion; a still one that says
    # it moves; a picture for one of GitHub's two themes inside a link, where GitHub hides neither, so that both show.
    text = (REPO / "README.md").read_text(encoding="utf-8")                  # the README, as text
    moving = {name for name in re.findall(r'src="(site/media2/[\w-]+\.webp)"', text)  # those that are animations
              if b"ANIM" in (REPO / name).read_bytes()[:64]}                 # by the file's own header
    calm = dict(re.findall(r'<source media="\(prefers-reduced-motion: reduce\)" srcset="([^"]+)">'
                           r'<img [^>]*src="([^"]+)"', text))                # still → moving
    assert len(moving) >= 5 and set(calm.values()) == moving                 # each has its still one, and no other has
    assert [a for a in calm if b"ANIM" in (REPO / a).read_bytes()[:64]] == []  # which stands still
    assert [a for a in re.findall(r"<a [^>]*>(.*?)</a>", text, re.S) if "-mode-only" in a] == []  # one file in a link


def test_the_film_is_silent_and_nothing_of_it_is_fetched_before_it_is_in_view():
    # Catches: a film that starts with sound, or turns its sound on without being asked; a front page that fetches
    # the film with itself (a `preload`, an `autoplay`, the script that asks for it at once); a third one beside the
    # recording of the first steps; one offered in a single encoding: a browser with no H.264 decoder (Firefox on a
    # Fedora without the full codecs) said «the file is corrupt» to the MP4 alone, so the WebM (VP9) stands first.
    parsed = page(FRONT)                                                     # the one page with films
    assert [(path.name, a.get("id")) for path in PAGES for t, a, _ in page(path).tags if t == "video"] == [
        (FRONT.name, "film"), (FRONT.name, "opening")]                       # the film, and the recording
    assert [a.get("src") for t, a, _ in parsed.tags if t == "source" and "type" in a] == [
        "media/haides.webm", "media/haides.mp4", "media2/start.webm", "media2/start.mp4"]  # each in both encodings
    for ident, picture in (("film", "media2/film.jpg"), ("opening", "media2/start.webp")):  # as the page is served
        one = video(parsed, ident)                                           # its attributes
        assert {"muted", "playsinline", "controls"} <= one.keys() and "autoplay" not in one  # whole without a script
        assert one.get("preload") == "none" and one.get("poster") == picture  # one picture of it alone
    script = FILM.read_text(encoding="utf-8")                                # what plays it
    assert "media/" not in script and ".load(" not in script and "preload" not in script  # it fetches nothing itself
    assert "film.muted = true" in script and script.count("film.muted =") == 2  # silent at the start; one other place,
    asked = script[script.index('mute.addEventListener("click"'):]           # the press on its sound
    assert "film.muted = !film.muted" in asked[:asked.index("});")]          # and nowhere else


def test_the_film_starts_by_itself_once_in_view_and_stands_still_where_less_motion_is_asked_for():
    # Catches: a film that waits for a press, one that starts far below the screen, one that plays on out of view or
    # over the person's own pause, one that moves for somebody who asked for less motion.
    script = FILM.read_text(encoding="utf-8")                                # what plays it
    assert 'let stopped = matchMedia("(prefers-reduced-motion: reduce)").matches;' in script  # it waits for a press
    assert "const HALF = 0.5, GONE = 0.03;" in script                        # the parts of the film in view
    assert "if (seen > HALF && !stopped && film.paused) play();" in script   # in view: by itself
    assert "if (seen < GONE && !film.paused) film.pause();" in script        # out of view: it rests
    assert "stopped = !film.paused;" in script                               # the person's pause outlasts the scroll
    assert script.count("play();") == 3                                      # in view, a press, back to the beginning


def test_the_first_steps_follow_the_recording():
    # Catches: a recording taken again and the steps left at the old one's seconds, so that a step is lit which the
    # window does not show; one that moves for somebody who asked for less motion, or plays on out of view; a button
    # that does not stop it; a page that says in other words than the README what a session is.
    text, script = FRONT.read_text(encoding="utf-8"), code(SITE / "start.js")  # the page; what plays it
    steps = re.findall(r'<li data-from="([\d.]+)" data-near="[\d. ]+"><h3>(.+?)</h3><p>(.+?)</p></li>', text)  # each
    begins = [float(second) for second, _, _ in steps]                       # the second at which each one begins
    assert len(steps) == 4 and begins[0] == 0 and begins == sorted(set(begins))  # one after the other
    assert begins[-1] < film_seconds(local("media2/start.mp4")) - 3          # the last with time to be seen
    assert 'let halted = matchMedia("(prefers-reduced-motion: reduce)").matches' in script  # less motion: it waits
    assert "if (halted || !seen) { film.pause(); return; }" in script        # out of view or stopped: it rests
    assert "function turn() { halted = !halted; go(); }" in script           # what a press does,
    assert 'halt.addEventListener("click", turn);' in script                 # on its button
    readme = (REPO / "README.md").read_text(encoding="utf-8")                # which has the same steps
    whole = "Each session runs the original CLI in its own terminal"         # what a session is: here in the third step,
    assert whole in steps[2][2] and f"<br>\n{whole}. " in readme            # in the README in its second line


def test_the_old_address_of_the_tour_leads_to_the_film():
    # Catches: a link of December 2026 to `tour.html` that lands on nothing, or on a page that waits for a press.
    parsed = page(TOUR)                                                      # the page of the old address
    ahead = [a.get("content") for t, a, _ in parsed.tags if a.get("http-equiv", "").lower() == "refresh"]  # where to
    assert ahead == ["0; url=index.html#tour"]                               # at once, to the film
    assert "index.html#tour" in [a for t, n, a in addresses(parsed) if t == "a"]  # and a link, should it not go


def rules(selector: str) -> "list[str]":
    """The bodies of the style sheet's rules that name `selector` as one of their selectors (media rules included)."""
    css = re.sub(r"/\*.*?\*/", "", STYLE.read_text(encoding="utf-8"), flags=re.S)  # the sheet, its comments dropped
    return [body for names, body in CSS_RULE.findall(css) if selector in [n.strip() for n in names.split(",")]]


def test_the_front_page_says_what_it_is_then_shows_the_window_then_how_it_is_used():
    # Catches: a film or a picture above the words, or a section out of its place; a first screen held in place while
    # the page scrolls; a system or a CLI missing from it, or a sign that stands without its name.
    text = FRONT.read_text(encoding="utf-8")                                 # the page, as text
    order = ["<h1>", 'id="live"', "media3/live-claude.webp", 'id="systems"', 'id="tour"', "<video", 'id="get"',
             'id="start"', 'id="why"', 'id="ahead"', 'id="clis"', 'id="calm"', 'id="download"']  # each one's place
    assert [text.index(mark) for mark in order] == sorted(text.index(mark) for mark in order)  # in this order
    assert [b for b in rules(".hero") if "sticky" in b] == []                # the first screen moves at once
    first = text[text.index('id="live"'):text.index('id="tour"')]            # the six and the downloads
    for name in ("Linux", "macOS", "Windows", "Claude Code", "Codex", "OpenCode", "Antigravity", "Pi",
                 "Deep Agents Code", "+ yours"):                             # each system, each CLI
        assert f"{name}</" in first, name                                    # its name in words, beside its sign


def test_the_end_of_the_front_page_is_a_place_to_rest_too():
    # Catches: a phone on which the page springs back to the downloads, so that no stroke of a finger reaches the foot.
    assert ["scroll-snap-align: start" in b for b in rules(".page")].count(True) == 1  # each section is one
    assert "scroll-snap-align: end" in "".join(rules("main:has(.page) + footer"))  # and so is the foot under the last
    assert '<section class="page"' in FRONT.read_text(encoding="utf-8").split("</main>")[0]  # what the rule asks for
    free = "@media (max-width: 760px), (pointer: coarse) { html { scroll-snap-type: none; } }"  # and under a finger nothing pulls:
    assert free in (FRONT.parent / "site.css").read_text(encoding="utf-8")   # a page is taller than a phone, a short stroke was undone


def test_the_links_shared_before_the_page_was_redone_still_arrive():
    # Catches: a link of a post of December 2026 that lands at the top of the page, its section renamed or gone.
    text = FRONT.read_text(encoding="utf-8")                                 # the page, as text
    for name in ("download", "privacy", "research", "tour"):                 # the sections of the page before
        assert text.count(f'id="{name}"') == 1, name                         # one place each


def test_the_front_page_is_whole_without_its_script():
    # Catches: one of three downloads that stands out; a control that does nothing without the scripts; a state told by
    # its colour alone; a session that asks where nobody can answer it.
    parsed, text = page(), FRONT.read_text(encoding="utf-8")                 # the page, as it is served
    icons = [a for t, a, _ in parsed.tags if t == "input" and a.get("type") == "radio"]  # a phone's head of the table: the style answers them
    assert len(icons) == 7 and not [a for a in icons if "checked" in a]      # one for each column, and no name before a press
    assert all(f"th:nth-child({k}) :checked" in (FRONT.parent / "site.css").read_text(encoding="utf-8") for k in range(2, 9))  # each lights its column
    own = [a for t, a, _ in parsed.tags if t in ("button", "input") and "data-copy" not in a and a not in icons]  # the scripts' controls
    assert len(own) == 12 and [a["id"] for a in own if "hidden" not in a] == []  # each shown by its script alone
    three = text[text.index('id="systems"'):text.index('class="down"')]      # the downloads of the first screen
    assert re.findall(r'<a class="([^"]*)"', three) == ["all", "button", "button", "button"]  # three alike
    row = text[text.index('id="live"'):text.index('id="window"')]            # a session of each CLI
    words = re.findall(r'data-state="(\w+)">.*?</i><span>([^<]+)</span>', row)  # each state as it is, and in a word
    assert "<button" not in row and [w for w in words if w != (w[0], {"rest": "idle"}.get(w[0], w[0]))] == []
    assert len(words) == 6 and "needs" not in dict(words)                    # plain, and nobody waits
    assert re.search(r'id="answered" role="status"></p>', text)              # the answer's place: empty, and said


def test_each_step_has_its_picture_and_its_place():
    # Catches: a step whose picture is not there, so that the window stands still where the words go on; a place to
    # press outside the window; a line of the page that the script does not know; a place with nothing said about it.
    known = {file.stem for file in (SITE / "media3").glob("*.webp")}          # the pictures that are there
    lines, plays = lines_of(STEPS), lines_of(PLAYS)                          # what can be tried; what plays above
    text = FRONT.read_text(encoding="utf-8")                                 # the page, as text
    assert [name for name, _ in lines] == [name for name, _, _ in LINE.findall(text)]  # each of its lines, in its order
    assert [name for name, _ in plays] == re.findall(r'data-cli="(\w+)"', text)  # and each CLI of the first screen
    assert all(len(steps) >= 2 for _, steps in lines + plays)                 # each read, and more than one picture
    named = {name for _, steps in lines + plays for step in steps for name in PICTURE.findall(step)}  # by a step
    assert sorted((named | free() | live()) - known) == []                   # each one there
    assert sorted(known - named - free() - live()) == []                     # and none that nothing shows any more
    places = [(float(x), float(y)) for path in (STEPS, PLAYS)
              for x, y in re.findall(r"\b(?:at|to): \[([\d.]+), ([\d.]+)\]", code(path))]  # each press, each drag's end
    assert len(places) > 30 and [p for p in places if not (0 < p[0] < 100 and 0 < p[1] < 100)] == []  # in the window
    mute = [s for name, steps in lines if name != "yours" for s in steps if ("at: " in s) != ("ask: " in s)]
    assert mute == []                                                        # a place to press says what to do there


def test_the_visitor_s_turn_waits_and_what_plays_by_itself_never_mixes_with_it():
    # Catches: a step that goes on by itself while the visitor looks for the place to press (it was refused as
    # confusing on 25 December 2026); a page that moves by itself for somebody who asked for less motion.
    stage, bar = (code(SITE / name) for name in ("stage.js", "live.js"))      # the two that play
    turn = stage[stage.index("async function guides("):stage.index("async function free(")]  # the visitor's turn
    assert "const how = await new Promise((done) => { go = done; });" in turn  # a press ends the wait, no clock does
    assert turn.count("rest(") == 1 and "if (!step().at)" in turn            # one timed wait: where the app acts alone
    assert "trying = still.matches;" in stage and "theirs = still.matches;" in bar  # less motion: theirs from the start


def test_the_one_that_asks_waits_for_the_visitor_before_the_press_is_shown():
    # Catches: a first screen that answers its own question before anybody has the time to press (until 26 December
    # 2026 after 2.3 s); no word that says what to press; one CLI that always comes first.
    bar = code(SITE / "live.js")                                             # what plays there
    patient = int(re.search(r"\bPATIENT_MS = (\d+)", bar).group(1))          # how long it waits, in milliseconds
    assert 5000 <= patient <= 12000                                          # time to read and to press, and it goes on
    turn = bar[bar.index("async function round("):bar.index("async function waits(")]  # one turn by itself
    assert turn.index("ask(mine)") < turn.index("rest(PATIENT_MS, mine)") < turn.index("pointer.go(")  # in this order
    assert "${CLICK} to answer" in bar and "called = true;" in bar           # the word beside the one that asks
    assert "open = names[Math.floor(Math.random() * names.length)];" in bar  # chance says whose session is open


def test_what_the_site_borrows_from_the_app_is_the_app_s():
    # Catches: the app's mist, its hound or its gate changed and the site's copy left as it was, or changed on its own.
    for here, there in BORROWED.items():                                     # each copy
        assert (SITE / here).read_bytes() == (REPO / "ade" / "web" / "js" / there).read_bytes(), here  # byte by byte


def test_the_pages_say_of_orders_notices_sound_and_keys_what_the_app_does():
    # Catches: a page that goes on describing an earlier HAIDES, or more than it does: the questions of a session that
    # is led promised to the person, while its orders tell it to ask in its answer; other notices or sounds than there
    # are; a line of keys that is always there; an app without a signature, and nothing said of it.
    said = {path.name: " ".join(page(path).words) for path in PAGES}         # what each page says
    for name in ("README.md", "docs/calm.md", "docs/install.md"):            # and what stands beside them
        said[name] = (REPO / name).read_text(encoding="utf-8")               # as written
    assert "Ask in your answer, not in a question box" in orders.LINE         # its questions reach the lead
    assert [name for name, words in said.items() if "questions still come to you" in words] == []  # promised nowhere
    assert all("Permission prompts still come to you" in said[name] for name in ("README.md", "index.html"))  # these do
    calm = said["calm.html"]                                                 # what it does, beside the research
    assert len({notify.NEEDS, notify.FINISHED, notify.FAILED}) == 3 and "three events only" in calm  # its notices
    recipe = (REPO / "ade" / "web" / "js" / "pop_recipe.js").read_text(encoding="utf-8")  # its sound, as numbers
    assert re.findall(r"^export const (\w+)", recipe, re.M) == ["POP"] and "one short, soft sound" in calm  # one
    assert Settings().quick_commands == "asked" and "Ctrl+Q opens one line" in calm  # the keys, when asked for
    assert "carries no signature from Apple or Microsoft" in said["docs/install.md"]  # as long as it is so,
    assert "not signed by Apple or Microsoft" in said["README.md"]           # the README says it


def test_the_mist_is_there_at_every_visit_and_does_not_end_at_the_bar():
    # Catches: «off» kept for good, so that somebody who tried the switch once never sees the mist again; a bar that
    # cuts the mist off, or one that is see-through again and lets what is scrolled under it shine through; the large
    # logo with the links beside it on another line.
    fog, css = code(SITE / "fog.js"), (SITE / "site.css").read_text(encoding="utf-8")  # what draws it; the styles
    names = {name for names in SCRIPTS.values() for name in names} | {"dog.js"}  # every script of the site
    assert not [name for name in names if "localStorage" in code(SITE / name)]  # nothing is kept for good
    assert 'set(kept !== "off");' in fog and "kept = sessionStorage.getItem(KEPT)" in fog  # on, but for this visit's «off»
    assert "brush.putImageData(picture, 0, 0);" in fog and "bar.prepend(over);" in fog  # the same picture, on the bar
    bar = re.search(r"^\.bar \{(.*?)\}", css, re.S | re.M).group(1)          # the bar's own ground
    assert "background: var(--ground);" in bar and "backdrop-filter" not in css  # solid: nothing shines through
    assert ".bar.first .bar-fog { opacity: 0; }" in css                      # there the one behind is seen
    assert ".logo { --high: var(--mark);" in css and "translateY(calc(var(--mark) / 2 - 18px))" in css  # one line


def test_the_hound_over_the_downloads_is_decoration_that_can_be_stilled():
    # Catches: a drawing that a screen reader reads out, or that the keyboard stops at; one that goes on moving for
    # somebody who asked for less motion, or who turned the fog off; the app's drawing fetched by a visitor who never
    # comes as far as the downloads; a headline that needs the drawing to be read.
    hound, text = code(SITE / "hound.js"), FRONT.read_text(encoding="utf-8")  # what draws it; the page
    assert 'box.setAttribute("aria-hidden", "true")' in hound and "tabindex" not in hound.lower()  # told to nobody
    still = 'if (calm.matches || fog.getAttribute("aria-pressed") === "false") {'  # who asked for rest, in either way
    turn = hound[hound.index("function go() {"):hound.index("function call(")]  # what leads from one look to the next
    assert turn.index(still) < turn.index("return; }", turn.index(still)) < turn.index("setTimeout(")  # then no next
    assert "!seen || document.hidden" in turn                                # and none that nobody can see
    come = hound[hound.index("async function come("):]                       # his coming, and what calls him
    assert hound.count("import(") == come.count("import(") == 2 and "near.disconnect(); come();" in come  # once near
    assert ">Download</span> <span>HAIDES</span></h2>" in text               # the headline: words, without him


def test_the_question_has_five_answers_that_stand_open_without_the_scripts():
    # Catches: an answer without its sentence or its lines; one that only a press would show to somebody whose browser
    # runs no script; an answer that the hound beside it does not know, so that he does nothing there.
    text, guard = FRONT.read_text(encoding="utf-8"), code(SITE / "guard.js")  # the page; what the hound does
    found = re.findall(r'<li class="answer" data-way="(\w+)" data-herd="[wrnit]+"><h3>.+?</h3>\s*<p class="then">.+?</p>\s*'
                       r'<ol class="lines">(.*?)</ol></li>', text, re.S)      # each: its name, its dots, its sentence
    assert [way for way, _ in found] == list(WAYS) and all(LINE.findall(lines) for _, lines in found)  # with its lines
    assert sum(len(LINE.findall(lines)) for _, lines in found) == 10          # none of them outside an answer
    folded = ".stage.ready .answer:not(.on) :is(.then, .lines) { display: none; }"  # by the class the script gives
    assert folded in STYLE.read_text(encoding="utf-8") and 'class="stage ready' not in text  # and by nothing else
    assert [way for way in WAYS[:4] if f'way === "{way}"' not in guard] == []  # the fifth is what he does otherwise


def test_the_hound_on_the_windows_is_decoration_that_can_be_stilled():
    # Catches: a drawing that a screen reader reads out, or that the keyboard stops at; one that goes on moving for
    # somebody who asked for less motion or who turned the fog off, or out of sight; a press on him that opens what is
    # under him; the app's drawing fetched where no window needs it.
    guard = code(SITE / "guard.js")                                          # what draws him
    assert 'own.setAttribute("aria-hidden", "true")' in guard and "tabindex" not in guard.lower()  # told to nobody
    assert 'const still = calm.matches || fog.getAttribute("aria-pressed") === "false";' in guard  # who asked for rest
    turn = guard[guard.index("function go() {"):guard.index('canvas.addEventListener("pointerdown"')]  # look by look
    assert turn.index("!seen || document.hidden") < turn.index("setTimeout(")  # none that nobody can see
    assert "if (still) pose = { ...dog.RESTING, shut: sleep };" in guard      # at rest he sits
    assert guard.count("e.stopPropagation()") == 2 and guard.count("import(") == 1  # his own press; one drawing


def test_the_readme_s_hound_is_there_for_both_themes_and_rests_with_less_motion():
    # Catches: the mascot drawn for one of GitHub's two themes alone, or in other shapes in one of them; an animation that
    # goes on for somebody who asked for less motion; one that names an address, which GitHub would not load.
    text = (REPO / "README.md").read_text(encoding="utf-8")                  # the README, as text
    drawn = {}                                                               # theme → his drawing, its colours aside
    for theme in ("light", "dark"):                                          # each of the two
        assert text.count(f".github/assets/hound-{theme}.svg#gh-{theme}-mode-only") == 2, theme  # by the name, at the end
        svg = (REPO / ".github" / "assets" / f"hound-{theme}.svg").read_text(encoding="utf-8")  # him
        assert re.search(r"@media\(prefers-reduced-motion:reduce\)\{\.f\{animation:none\}\.f\d+\{visibility:visible\}\}", svg)
        assert URL_IN_TEXT.findall(XMLNS.sub("", svg)) == [] and "<script" not in svg  # nothing is fetched or run
        drawn[theme] = re.sub(r'fill="#[0-9a-f]{6}"', "", svg)                # his shapes
    assert drawn["light"] == drawn["dark"]                                   # the same dog


def test_the_front_page_stays_as_short_as_decided():
    # Catches: a page that grows back into the long one: 1,050 words at most (880 before the five ways to use it, why
    # there is another one and what comes next), the prompt of a coding session aside, and the «yes» and «no» that the
    # table says to a screen reader alone; the README 1,350 (1,200 before the same two), its end under the logo aside (a
    # test of its own keeps that short).
    words = page().words                                                     # every word that is seen on it
    prompt = re.search(r'<p id="prompt">(.*?)</p>', FRONT.read_text(encoding="utf-8"), re.S).group(1).split()  # folded
    assert 300 < len(words) - len(prompt) <= FRONT_WORDS                      # read at all, and within it
    readme = Page()                                                          # the README's words, its marks aside
    text = (REPO / "README.md").read_text(encoding="utf-8").split('<hr width="50%">')[0]  # as far as the short line
    readme.feed("<body>" + re.sub(r"\]\([^)]*\)", "]", text))                # the addresses aside, too
    assert 500 < len([w for w in readme.words if re.search(r"\w", w)]) <= README_WORDS  # within its own


def test_the_table_of_the_site_is_the_readme_s():
    # Catches: a cell corrected in one of the two tables and left wrong in the other; a yes for a CLI that nobody has
    # tried: what a file of a few lines gives depends on the CLI.
    site = re.findall(r'<tr><th scope="row">(.*?)</th>(.*?)</tr>', FRONT.read_text(encoding="utf-8"))  # its rows
    mark = r'<span class="sr">(yes|no|possible)</span>(<span[^>]*>–</span>)?'  # one, in a word for a screen reader
    said_there = [[name, *(re.sub(r"<[^>]+>", "", re.sub(mark, r"\1", c))
                           for c in re.findall(r"<td[^>]*>(.*?)</td>", cells))] for name, cells in site]  # as words
    readme = (REPO / "README.md").read_text(encoding="utf-8").split("\n## Which CLIs\n")[1].split("\n## ")[0]  # its part
    figures = str.maketrans({"✓": "yes", "–": "no", "○": "possible", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁶": "6",
                             " ": None})                                 # the marks as words
    said_here = [[c.strip() for c in line.strip("| ").split(" | ")] for line in readme.splitlines()
                 if line.startswith("| ") and "<img" not in line]            # its rows, the head aside
    assert len(site) == 8 and [[r[0], *(c.translate(figures) for c in r[1:])] for r in said_here] == [
        [r[0], *(c.replace(" ", "") for c in r[1:])] for r in said_there]    # cell by cell
    assert {r[-1] for r in said_here} == {"○"}                               # any other CLI: possible, never a yes


def test_the_film_has_minimal_controls_that_rest_with_the_pointer():
    # Catches: a film the person cannot pause; a control drawn as a bordered box, or an icon over 16 px, or two of them
    # in the accent and lower than the others (a link's rule that named their class too); controls that never hide
    # while the pointer rests, or that hide while the film stands still.
    controls = [a for t, a, _ in page().tags if t == "button" and "ctl" in a.get("class", "").split()]  # the film's
    assert [a.get("id") for a in controls] == ["mute", "pause", "again", "grow"]  # sound, pause, the start, enlarge
    assert all(a.get("aria-label") for a in controls)                         # each says what it does
    assert [b for b in rules(".ctl") if re.search(r"(?<![-\w])border\s*:(?!\s*0\b)", b)] == []  # no box drawn
    assert any("width: 16px" in b and "height: 16px" in b for b in rules(".ctl svg"))  # the icon alone, 16 px
    assert rules(".on") == [] and rules(".off") == []                        # no other rule of the sheet reaches a drawing
    assert any("opacity: 0" in b for b in rules(".ctl")) and any("opacity: 0" in b for b in rules(".seek"))  # at rest
    for one in (".ctl", ".seek"):                                            # it stands still: they stay in sight
        assert any("opacity: 1" in b for b in rules(f".frame:not(.playing) {one}")), one
    script = FILM.read_text(encoding="utf-8")                                # what plays it
    assert "const SHOWN_MOVE = 2000, SHOWN_TAP = 3000, CUE_SHOWN = 4000;" in script  # after a move, a tap; its cue
    assert 'frame.classList.toggle("playing", !film.paused);' in script      # told by the film itself
    assert 'film.addEventListener("click"' in script                         # a press on the film pauses it


def test_the_film_can_be_taken_back_and_moved_through():
    # Catches: a film that starts and can only go forwards: no way back to its start and no bar to move through it,
    # or a bar the keyboard and a screen reader cannot use.
    seek = [a for t, a, _ in page().tags if t == "input" and a.get("id") == "seek"]  # the seek bar
    assert len(seek) == 1 and seek[0].get("type") == "range" and seek[0].get("aria-label")  # a range, named
    script = FILM.read_text(encoding="utf-8")                                # what moves it
    assert 'again.addEventListener("click"' in script and "goTo(0)" in script  # the circle arrow: from the start
    assert 'seek.addEventListener("keydown"' in script and "aria-valuetext" in script  # arrows move it; said as a time


def test_the_films_length_stands_in_one_place():
    # Catches: a film swapped and its length left as the old one's was, so that the seek bar ends before the film or
    # after it; a second place that says the length, which the next swap would forget.
    film = local("media/haides.mp4")                                         # the MP4 has a header this reader knows
    seek = next(a for t, a, _ in page().tags if a.get("id") == "seek")       # its bar
    assert abs(float(seek["max"]) - film_seconds(film)) <= 0.5               # its end is the film's, to the second
    around = FRONT.read_text(encoding="utf-8").split('<figure class="film">')[1].split("</figure>")[0]  # round it
    around = around.replace('aria-valuetext="0:00"', "")                     # the bar at its start
    assert SAID.findall(around) == SHOWN.findall(around) == []               # no length in words
    numbers = {float(text) for kind, text, _ in JsFile(REPO, FILM).leaves() if kind == "number"}  # the script's own
    assert {n for n in numbers if 60 < n < 600} == {100}                     # a percentage; no length: it reads the bar


def test_the_full_notes_are_always_shown():
    # Catches: the privacy notes folded behind a toggle again, or one of them lost: they stand open on their page.
    text = PRIVACY.read_text(encoding="utf-8")                               # the page, as text
    assert "<details" not in text and "<button" not in text                  # nothing to open
    assert text.count("<h3>") == 9 and "<h2>In detail</h2>" in text          # the nine notes, headed
    folds = re.findall(r'<details class="([^"]*)"', CALM.read_text(encoding="utf-8"))  # what the research page folds
    assert folds and set(folds) == {"more"}                                  # further sources alone


def test_every_length_that_is_named_is_the_film_s():
    # Catches: the film swapped, and the headline over it, the link of the first screen, the old address or the README
    # left with the length of the one before. The length comes from the film's `mvhd` box.
    long = round(film_seconds(local("media/haides.mp4")))                    # its length
    for path in (FRONT, TOUR, REPO / "README.md"):                           # each file that names it
        text = path.read_text(encoding="utf-8").replace('aria-valuetext="0:00"', "")  # the bar at its start aside
        times = [int(m) * 60 + int(s) for m, s in SHOWN.findall(text)]       # as m:ss
        times += [int(n) for n in re.findall(r"\b(\d+) seconds\b", text)]    # in words
        assert times and set(times) == {long}, path.name                     # read at all, and the film's


def test_each_page_script_stays_within_its_budgets():
    # Catches: a page's script grown past its size, or a function grown past what a reader holds at once; a script in
    # the site that no page asks for.
    names = {name for names in SCRIPTS.values() for name in names} | {"dog.js", "gate.js"}  # these two on demand
    assert {file.name for file in SITE.glob("*.js")} == names                # those, and no others
    for path in (SITE / name for name in sorted(names)):                     # each of them
        script = JsFile(REPO, path)                                          # parsed with the guard's reader
        assert script.lines <= SCRIPT_LINES, path.name                       # the module's budget
        assert [(n, b - a + 1) for n, a, b in script.functions() if b - a + 1 > FUNCTION_LINES] == [], path.name
