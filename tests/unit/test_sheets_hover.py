"""Whatever has a hand answers the pointer, read from the sheets of `ade/web/` alone (not `vendor/`): every rule that
gives an element the hand of a press, or an edge the pointer of a drag, has a rule that says what the same element looks
like under the pointer: one of its own, or the one rule for all that a press acts on (the end of accent.css), which goes
by role: then the script that makes the element gives it one of the roles that rule names. It holds for what no browser check opens; `tests/e2e/test_words_hover.py` puts the pointer on
the real page. A menu's line is lit by its script, for the pointer and for the keys alike (`.lit`), which counts. Left
out by name: a drag under way (its hand is the whole window's) and a link of the terminal, whose line is drawn only
under the pointer. A failure names the sheet and the selector.
"""
import re                                                                    # rules, names

from tests.unit.test_sheets_scale import WEB, blank                          # the sheets; one without its comments

RULE = re.compile(r"([^{};]+)\{([^{}]*)\}")                                  # a selector and what it declares
HAND = re.compile(r"cursor:\s*(?:pointer|grab|[a-z]+-resize)")               # a press, a drag
NAME = re.compile(r"[.#][\w-]+")                                             # a class or an id
UNDER_WAY = re.compile(r"html\.[\w-]+(?: \*)?")                              # a drag: `html.dragging`, and all in it
AS_DRAWN = {".link-seg"}                                                     # its line comes with the pointer
EDGES = {".handle": {"#handle-bar", "#handle-file"}}                         # a class shared → each edge's own name


def split(text: str, at: str) -> "list[str]":
    """`text` cut at each character of `at` that stands outside every parenthesis."""
    parts, depth = [""], 0                                                   # the piece being read
    for char in text:                                                        # one after the other
        depth += (char == "(") - (char == ")")                               # inside a group, or out of it
        if char in at and not depth:
            parts.append("")                                                 # the next piece
        else:
            parts[-1] += char                                                # this one goes on
    return [part.strip() for part in parts if part.strip()]                  # none empty


def groups(compound: str) -> "tuple[str, list[str]]":
    """What stands outside the parentheses of `compound`, and the inside of each `:is(…)` and `:has(…)` of it (a
    `:not(…)` names what the element is not)."""
    head, inner, depth = "", [], 0                                           # outside; each inside
    for i, char in enumerate(compound):
        if char == "(" and not depth:                                        # a group opens
            inner.append("" if compound[:i].endswith((":is", ":has")) else None)
        elif depth and inner[-1] is not None and not (char == ")" and depth == 1):
            inner[-1] += char                                                # its text
        elif not depth:
            head += char                                                     # the element's own
        depth += (char == "(") - (char == ")")
    return head, [text for text in inner if text]                            # what counts


def called(selector: str) -> "set[str]":
    """The classes and ids of the element `selector` is about, its last: each way it is written."""
    head, inner = groups(split(selector, " >+~")[-1])                        # not the elements it stands in
    return set(NAME.findall(head)).union(*(called(way) for text in inner for way in split(text, ",")))


def hovered(selector: str) -> "set[str]":
    """The classes and ids of every element `selector` wants under the pointer."""
    found = set()                                                            # none yet
    for compound in split(selector, " >+~,"):                                # each element it names
        head, inner = groups(compound)
        if ":hover" in head or any(":hover" in split(text, ",") for text in inner):  # also `:is(:hover, .dragging)`
            found |= called(compound)
        for text in inner:                                                   # an element inside: `:has(> x:hover)`
            found |= hovered(text)
    return found


def rules() -> "list[tuple[str, str, str]]":
    """(sheet, selector, declarations) of every rule of the page's sheets."""
    return [(sheet.name, " ".join(m.group(1).split()), m.group(2)) for sheet in sorted(WEB.glob("*.css"))
            for m in RULE.finditer(blank(sheet.read_text(encoding="utf-8")))]  # a rule in a block too


def roles() -> "set[str]":
    """The roles that the one rule lights under the pointer, read from it: `button` for the element too."""
    lit = [selector for _, selector, body in rules() if "--lit: yes" in body and '[role="row"]' in selector]
    return {name for selector in lit for name in re.findall(r'\[role="(\w+)"\]', selector)}


def made_with(name: str, known: "set[str]") -> bool:
    """Whether a script of the page that names the class `name` gives a role of `known`, or makes a button."""
    named = re.compile(rf"""["'` ]{re.escape(name[1:])}["'` ]""")            # `.more` → the word in a string
    role = re.compile(r"""role["']?\s*[:,]\s*(?:\w+ \? )?["'](\w+)["']""")    # `role: "tab"`, `setAttribute("role", "button")`
    for script in (WEB / "js").glob("*.js"):                                 # each module
        text = script.read_text(encoding="utf-8")
        if named.search(text) and ("button" in known and 'createElement("button")' in text
                                   or known & set(role.findall(text))):
            return True
    return False                                                             # nothing makes it something that is pressed


def test_whatever_has_a_hand_says_how_it_looks_under_the_pointer():
    """Catches: a new control, row or edge with a hand that stays the same under the pointer, on a surface that no
    browser check opens."""
    every = rules()                                                          # all sheets
    lit = set().union(*(hovered(selector) for _, selector, _ in every if ":hover" in selector))  # who answers
    lit |= set().union(*(called(selector) for _, selector, _ in every if selector.endswith(".lit")))  # by a script
    known = roles()                                                          # who answers by the one rule
    silent, hands = [], 0                                                    # who does not; how many were read
    for sheet, selector, body in every:                                      # each rule that gives a hand
        for one in split(selector, ",") if HAND.search(body) else ():
            names, hands = called(one), hands + 1                            # as it is called; one more read
            edges = EDGES.get(one, set())                                    # an edge by its own names
            if not (UNDER_WAY.fullmatch(one) or names & AS_DRAWN or names & lit or edges and edges <= lit
                    or any(made_with(name, known) for name in names)):
                silent.append(f"{sheet}: {one}")                             # nothing for it
    assert silent == [] and hands > 50                                       # everybody; and the sheets were read


def test_the_reading_of_a_selector_tells_who_is_under_the_pointer():
    """Catches: a guard that takes a neighbour's hover, or a `:not(…)`, for an answer."""
    assert hovered(".tab:not(.shown):hover .counts") == {".tab"}             # not `.shown`, not its numbers
    assert hovered(":is(.a, #x .b:not(.c)):hover:not(.on)") == {".a", ".b"}  # each way it is written, not where
    assert hovered("#bar > .divider:is(:hover, .dragging)::before") == {".divider", ".dragging"}  # or while dragged
    assert hovered("#shell:is(:has(> #edge:hover), html.dragging *)") == {"#edge"}  # the edge, not what it lights
    assert hovered(".row .name") == set()                                    # nobody


def test_the_one_rule_knows_what_is_pressed_by_its_role():
    """Catches: the rule gone or without a role; a script's class taken for one that is pressed."""
    assert roles() == {"button", "tab", "option", "row", "treeitem", "menuitem"}
    assert made_with(".order-back", {"button"}) and not made_with(".order-back", {"tab"})  # as its script says
    assert not made_with(".no-such-class", roles())                          # nobody makes it
