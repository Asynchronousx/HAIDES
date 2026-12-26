"""The «another folder» field as a shell's line, the rule
pure: `model.complete.read_typed` reads the text, `to_list` says which directory the use case lists (none for a bare
name a used folder matches), `answer` decides everything the page writes. Over a made-up home given as a mapping, as
the scene `field` holds it. Expected values are written out here, never produced by the code under test.

`TABLE` is the task's table, line for line; the use case's test and the browser's import it.
"""
import pytest                                                                # tables of cases

from ade.model.complete import absolute, answer, read_typed, to_list, typed_parts  # under test
from ade.model.used import UsedFolder                                        # a folder sessions run in

H = "/home/user"                                                             # the made-up home
USED = (UsedFolder(f"{H}/code/billing", "~/code/billing", 3, 7000), UsedFolder(f"{H}/old-docs/notes", "~/old-docs/notes", 2, 4000),
        UsedFolder(f"{H}/code/shop-app", "~/code/shop-app", 1, 2000),
        UsedFolder(f"{H}/work/billing-docs", "~/work/billing-docs", 1, 1000))  # in their one order (test_used)
DISK = {H: ["work", "tmp-b", "code", "Documents", "eight", "Downloads", "old-docs", "nine", "tmp-a", ".cache"],
        f"{H}/code": ["shop-app", "billing-old", "Docs-site", "billing"], f"{H}/Documents": ["notes", "Notebooks"],
        f"{H}/old-docs": ["notes"], f"{H}/work": ["billing-docs"]}            # each directory as the disk gives it
HOME_NAMES = ["code", "Documents", "Downloads", "eight", "nine", "old-docs", "tmp-a", "tmp-b", "work"]  # no hidden one
CAP = 50                                                                     # the list's cap


def decide(text: str, used=USED, disk=DISK) -> dict:
    """The answer for `text`, the directory `to_list` names read from `disk` (missing: «no such folder»)."""
    typed = read_typed(text, H)                                              # the text, read
    where, names, why = to_list(typed, used), None, None                     # what to list; nothing read yet
    if where is not None:                                                    # a read
        key = where.rstrip("/") or "/"                                       # one spelling of a directory
        names, why = (disk[key], None) if key in disk else (None, "no such folder")
    return answer(typed, used, names, why, CAP)                              # the rule


# (the field, the dim line, grey, what Tab writes, the list Tab opens (None: none), what Enter writes (None: it
#  starts, or nothing for an empty field), the folder a start is sent (None: no start))
TABLE = [
    ("", "", None, None, ["~/code/billing", "~/old-docs/notes", "~/code/shop-app", "~/work/billing-docs"], None, None),
    ("bil", "~/code/billing", None, None, ["~/code/billing", "~/work/billing-docs"], "~/code/billing", None),
    ("shop", "~/code/shop-app", None, "~/code/shop-app/", None, "~/code/shop-app", None),
    ("doc", "~/work/billing-docs", None, None, ["~/work/billing-docs", "~/old-docs/notes"], "~/work/billing-docs", None),
    ("Dow", "~/Downloads", None, "~/Downloads/", None, "~/Downloads", None),
    ("Downloads", "~/Downloads", None, "~/Downloads/", None, "~/Downloads", None),  # a bare text is completed first
    ("tmp", "~/tmp-a", None, None, ["~/tmp-a", "~/tmp-b"], "~/tmp-a", None),
    ("zzz", "no folder matches", None, None, None, None, f"{H}/zzz"),        # its refusal is the start's own
    ("~", "~", None, "~/", HOME_NAMES, None, H),                             # starts in the home
    ("~/", "choose one of your folders, or ~ for all of your home", None, None, HOME_NAMES, None, None),    # as the field begins: no folder yet
    ("~/Doc", "~/Documents", "uments", "~/Documents/", None, "~/Documents", None),
    ("~/Do", "~/Documents", "cuments", None, ["Documents", "Downloads"], "~/Documents", None),
    ("~/co", "~/code/billing", "de/billing", "~/code/", None, "~/code/billing", None),
    ("~/code", "~/code", None, "~/code/", None, None, f"{H}/code"),
    ("~/code/", "~/code", None, None, ["billing", "billing-old", "Docs-site", "shop-app"], None, f"{H}/code/"),
    ("~/bil", "~/code/billing", None, None, ["~/code/billing", "~/work/billing-docs"], "~/code/billing", None),  # used
    ("~/shop", "~/code/shop-app", None, "~/code/shop-app/", None, "~/code/shop-app", None),  # the one of that name
    ("~/n", "~/nine", "ine", None, ["~/nine", "~/old-docs/notes"], "~/nine", None),  # the home's own first
    ("~/zzz", "no folder matches", None, None, None, None, f"{H}/zzz"),
    ("~/code/b", "~/code/billing", "illing", "~/code/billing", ["billing", "billing-old"], "~/code/billing", None),
    ("~/code/billing", "~/code/billing", None, None, ["billing", "billing-old"], None, f"{H}/code/billing"),
    ("~/nowhere/x", "~/nowhere/: no such folder", None, None, None, None, f"{H}/nowhere/x"),
    (f"{H}/code/bil", f"{H}/code/billing", "ling", f"{H}/code/billing", ["billing", "billing-old"], f"{H}/code/billing",
     None),
    (f"{H}/code/billing", f"{H}/code/billing", None, None, ["billing", "billing-old"], None, f"{H}/code/billing"),
]


@pytest.mark.parametrize("field, said, grey, tab, rows, enter, start", TABLE, ids=[line[0] or "empty" for line in TABLE])
def test_each_line_of_the_table(field, said, grey, tab, rows, enter, start):
    # Catches: any line of the task's table broken (what each key writes, whether Tab opens the list, whether Enter
    # starts and where): a bare name refused, Tab leaving it as it is, Enter starting where it should complete.
    got = decide(field)                                                      # the answer
    assert (got["said"], got["suggestion"], got["completed"]) == (said, grey, tab)  # the dim line, grey, Tab
    assert (got["opens"], got["names"] if rows is not None else None) == (rows is not None, rows)  # the list
    assert got["suggested"] == enter                                         # what → and Enter write
    if enter is None:                                                        # Enter does not write: it starts …
        assert got["absolute"] == start                                      # … there (None: nothing starts)


@pytest.mark.parametrize("field", [line[0] for line in TABLE if line[5] is not None])
def test_after_enter_wrote_a_path_the_next_enter_starts(field):
    # Catches: a path written by Enter (or →) that is still not «a folder's whole path», so that Enter writes forever.
    written = decide(field)["suggested"]                                     # what the first Enter wrote
    again = decide(written)                                                  # the field holding it
    assert again["suggested"] is None and again["absolute"] is not None      # the second Enter starts
    assert again["said"] == written                                          # the dim line names it


def test_enter_takes_no_folder_that_is_not_there():
    # Catches: a folder chosen for a session that can only be refused (a name nobody has, a directory that is not there,
    # the home by habit), or one refused that is there and cannot be listed.
    taken = {text: "nothing" not in decide(text) for text in ("zzz", "~/", "~/nowhere/x", "~", "~/code", "~/code/")}
    assert taken == {"zzz": False, "~/": False, "~/nowhere/x": False, "~": True, "~/code": True, "~/code/": True}
    typed = read_typed("~/locked/x", H)                                      # a directory only its owner reads
    assert "nothing" not in answer(typed, USED, None, "not readable here", CAP)
    assert answer(typed, USED, None, "not a folder", CAP)["nothing"] is True


def test_how_well_one_step_at_a_time():
    # Catches: «how well» not ranked before the used order (a last segment that only holds the text, or an earlier
    # segment that holds it, above a last segment that starts with it), or the home's own segments matched.
    used = (UsedFolder(f"{H}/logs-old/a", "~/logs-old/a", 9, 9), UsedFolder(f"{H}/x/catalog", "~/x/catalog", 5, 5),
            UsedFolder(f"{H}/y/logbook", "~/y/logbook", 1, 1))               # in their order: most sessions first
    assert decide("log", used)["names"] == ["~/y/logbook", "~/x/catalog", "~/logs-old/a"]
    assert decide("user", used)["said"] == "no folder matches"               # `/home/user` is not matched


def test_any_case():
    # Catches: a bare name or a path matched in the exact case only, or grey drawn where it would rewrite a letter.
    assert decide("BIL")["names"] == ["~/code/billing", "~/work/billing-docs"]  # a bare name, case aside
    lower = decide("~/doc")                                                  # a path in another case
    assert (lower["said"], lower["suggestion"], lower["suggested"]) == ("~/Documents", None, "~/Documents")  # → writes it


def test_a_hidden_name_only_after_a_dot():
    # Catches: a hidden folder offered unasked, or never reachable.
    assert ".cache" not in decide("~/")["names"] and decide("~/.")["names"] == [".cache"]
    assert decide(".ca")["said"] == "~/.cache"                               # a bare dot name, under the home


def test_the_cap_and_what_it_leaves_out():
    # Catches: a list of a thousand rows, the cut not counted, or Tab completing over the shown names only.
    disk = {H: [f"made-up-{n:02d}" for n in range(55)]}                      # more than the cap
    got = decide("~/", disk=disk)                                            # every folder of the home
    assert len(got["names"]) == 50 and got["names"][-1] == "made-up-49" and got["more"] == 5
    split = {H: [f"aa-{n:02d}" for n in range(50)] + [f"ab-{n}" for n in range(5)]}  # the shown fifty share `aa-`
    cut = decide("~/a", disk=split)                                          # all fifty-five share only `a`
    assert (cut["more"], cut["completed"]) == (5, None)                      # nothing to add over every match
    assert len(decide("", used=tuple(UsedFolder(f"{H}/u{n}", f"~/u{n}", 1, n) for n in range(52)))["names"]) == 50


def test_the_form_typed_is_the_form_written():
    # Catches: `~/…` turned into the home's path, an absolute text turned into `~`, a bare name written bare.
    assert decide("~/co")["completed"] == "~/code/" and decide(f"{H}/co")["completed"] == f"{H}/code/"
    assert decide(f"{H}/co")["said"] == f"{H}/code/billing"                  # the used folder, absolute
    assert decide("shop")["completed"] == "~/code/shop-app/" and decide("~/")["typed_directory"] == "~/"
    assert decide("bil")["typed_directory"] == "" and decide("~/code/b")["typed_directory"] == "~/code/"


def test_spaces_only_is_an_empty_field_and_the_text_is_trimmed():
    # Catches: spaces read as a name (a folder `~/ ` offered), or a name with spaces around it not matched.
    assert decide("   ") == decide("")                                       # an empty field
    assert decide("  bil ")["said"] == "~/code/billing"                      # trimmed, then read


def test_a_used_folder_that_is_not_on_disk():
    # Catches: a used folder checked on disk (nothing is read for it), or written by Enter forever when it is gone.
    used = USED + (UsedFolder(f"{H}/gone/proj", "~/gone/proj", 1, 1),)       # its folder is not on the disk
    assert to_list(read_typed("proj", H), used) is None                      # nothing read for a matched bare name
    assert (decide("proj", used)["said"], decide("proj", used)["suggested"]) == ("~/gone/proj", "~/gone/proj")
    gone = decide("~/gone/proj", used)                                       # the field holding it
    assert (gone["suggested"], gone["absolute"]) == (None, f"{H}/gone/proj")  # Enter starts: the start answers


def test_no_form_is_refused():
    # Catches: a text refused for its form, or `a/b`, `..`, `~user` refused or read elsewhere.
    assert absolute("bil", H) == f"{H}/bil" and typed_parts("bil", H) == (H, "bil")
    inside = decide("code/bil")                                              # a `/` inside, none in front: under the home
    assert (inside["said"], inside["completed"], inside["names"]) == ("~/code/billing", "~/code/billing",
                                                                      ["billing", "billing-old"])
    assert (decide("..")["said"], decide("..")["absolute"]) == ("no folder matches", f"{H}/..")
    assert (decide("~user")["said"], decide("~user")["absolute"]) == ("no folder matches", f"{H}/~user")


def test_one_spelling_of_the_last_slash():
    # Catches: a dim line, a grey rest or an Enter that ends in `/` (only Tab writes it), the root aside.
    assert decide("~/code/")["said"] == "~/code" and decide(f"{H}/code/")["said"] == f"{H}/code"
    assert decide("/", disk={"/": ["srv"]})["said"] == "/"                   # the root keeps its one `/`
    assert all(not decide(line[0])["said"].endswith("/") for line in TABLE)  # no dim line of the table


def test_what_to_list():
    # Catches: a directory read for an empty field or for a bare name a used folder matches, or the wrong one read.
    assert to_list(read_typed("", H), USED) is None and to_list(read_typed("bil", H), USED) is None
    assert to_list(read_typed("Dow", H), USED) == H                          # no used folder: the home
    assert to_list(read_typed("~/code/b", H), USED) == f"{H}/code"           # the parent
    assert to_list(read_typed("~/code/", H), USED) == f"{H}/code" and to_list(read_typed("~", H), USED) == H
