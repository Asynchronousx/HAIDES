"""The «another folder» field that begins in the home, on the three systems' paths. Pure: `~/` alone names no folder yet,
so that nobody starts a session in the whole home by mistake; a name behind it finds the home's own folders, then the
used folders called so."""
import pytest                                                                # the three systems

from ade.model.complete import answer, read_typed, to_list                   # under test
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.used import UsedFolder                                        # a folder sessions run in

HOMES = {LINUX: "/home/user", MACOS: "/Users/user", WINDOWS: "C:/Users/user"}  # a home, in the app's one form
NAMES = ["work", "Documents", "gpu-old", "music", ".config"]                 # its folders, as the disk gives them
ON = pytest.mark.parametrize("host", HOMES)                                  # each system


def used(host: str, *shown: str) -> "tuple[UsedFolder, ...]":
    """Folders that sessions ran in, as the list writes them, in their order."""
    return tuple(UsedFolder(one.replace("~", HOMES[host], 1), one, 1, 1) for one in shown)  # `~/…` under that home


def decide(host: str, text: str, folders: "tuple[UsedFolder, ...]" = (), names=NAMES, why: "str | None" = None) -> dict:
    """The answer for `text` where the home holds `names`; only the home is ever read here."""
    typed = read_typed(text, HOMES[host], host)
    where = to_list(typed, folders)
    assert where in (None, HOMES[host]), where                               # nothing else is asked of the disk
    return answer(typed, folders, None if where is None else names, why, 50)


def spelled(host: str) -> "tuple[str, ...]":
    """What a person may type for a beginning in the home there: both slashes where both are one."""
    return ("~/", "~\\") if host == WINDOWS else ("~/",)


@ON
def test_the_home_alone_is_no_choice_and_enter_shows_what_tab_shows(host):
    # Catches: a session started in the whole home by Enter on an untouched field; a grey rest or a → that writes one;
    # a dim line that names the home as if it were chosen; a hidden folder shown.
    for text in spelled(host):
        got = decide(host, text)
        assert (got["suggested"], got["absolute"], got["shown"], got["suggestion"], got["completed"]) == (None,) * 5
        assert (got["said"], got["opens"], got["nothing"]) == ("choose one of your folders, or ~ for all of your home", True, True)
        assert (got["typed_directory"], got["names"]) == ("~/", ["Documents", "gpu-old", "music", "work"])
        one = decide(host, text, names=["work"])                             # a home with one folder: shown as well,
        assert (one["completed"], one["opens"], one["names"]) == (None, True, ["work"])  # never written unasked


@ON
def test_the_home_mark_typed_alone_still_starts_there(host):
    # Catches: `~` refused with `~/` (then no way is left to start in the home itself).
    got = decide(host, "~")
    assert (got["said"], got["suggested"], got["absolute"]) == ("~", None, HOMES[host]) and "nothing" not in got


@ON
def test_a_home_with_nothing_to_show_says_so(host):
    # Catches: «choose one of your folders, or ~ for all of your home» where Tab shows nothing.
    empty = decide(host, "~/", names=[".config"])                            # hidden ones alone
    assert (empty["said"], empty["opens"], empty["absolute"]) == ("no folder matches", False, None)
    refused = decide(host, "~/", names=None, why="not readable here (permission refused)")
    assert (refused["said"], refused["opens"]) == ("~/: not readable here (permission refused)", False)


@ON
def test_a_name_behind_it_finds_the_home_s_folders_then_the_used_ones_called_so(host):
    # Catches: a used folder that the bare name finds and that the prefix hides; one listed twice; the home's own not
    # first; rows in two forms, of which a press would write a wrong path.
    folders = used(host, "~/work/gpu-bench", "~/gpu-old", "~/work/my-gpu", "/srv/gpu")
    for begun in spelled(host):
        got = decide(host, begun + "gpu", folders)
        assert (got["names"], got["typed_directory"]) == (["~/gpu-old", "~/work/gpu-bench", "/srv/gpu"], "")
        assert (got["said"], got["suggested"], got["completed"], got["opens"]) == ("~/gpu-old", "~/gpu-old", None, True)
    assert decide(host, "gpu", folders)["names"][0] == "~/work/gpu-bench"    # the bare name, as it always was


@ON
def test_where_the_home_has_none_the_used_ones_are_found_as_by_the_bare_name(host):
    # Catches: «no folder matches» for a name that the field found before it began with `~/`.
    folders = used(host, "~/work/my-bench", "~/work/bench/one", "~/work/bench-two")
    behind, bare = decide(host, "~/bench", folders), decide(host, "bench", folders)
    assert behind["names"] == bare["names"] == ["~/work/bench-two", "~/work/my-bench", "~/work/bench/one"]
    assert behind["suggested"] == "~/work/bench-two"                         # Enter writes it, and starts nothing yet
    one = decide(host, "~/two", folders)                                     # a single one: Tab goes into it
    assert (one["completed"], one["opens"], one["suggested"]) == ("~/work/bench-two/", False, "~/work/bench-two")


@ON
def test_a_letter_and_tab_go_into_the_home_s_one_folder_as_before(host):
    # Catches: exploring the home stopped at each letter by used folders that only hold it somewhere in their path.
    folders = used(host, "~/work/some-music", "~/work/imports/one")
    got = decide(host, "~/m", folders)
    assert (got["completed"], got["opens"], got["said"]) == ("~/music/", False, "~/music")
    assert decide(host, "~/work", used(host, "~/work/work-notes"))["names"] == ["~/work", "~/work/work-notes"]


def test_one_folder_in_two_cases_is_one_where_names_ignore_it():
    # Catches: a used folder told apart from the home's own by the case a session was started with.
    assert decide(WINDOWS, "~/gpu", used(WINDOWS, "~/GPU-Old"))["names"] == ["gpu-old"]  # as today: the home's names
    assert decide(LINUX, "~/gpu", used(LINUX, "~/GPU-Old"))["names"] == ["~/gpu-old", "~/GPU-Old"]  # two folders there
