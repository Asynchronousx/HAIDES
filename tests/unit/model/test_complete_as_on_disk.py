"""What the folder field makes of a name that the disk writes with its accents apart, and of a folder that is never looked
at while it is typed. Pure; every form is written out here."""
import pytest                                                                # each way to type one

from ade.model.complete import answer, matching, read_typed, to_list         # under test
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.used import UsedFolder                                        # a folder sessions run in

ONE_SIGN, APART = "citt\u00e0", "citta\u0300"                                # à, and a with its accent after it
HOME = "/home/user"


def decide(text: str, names, used=(), host: str = LINUX, home: str = HOME) -> dict:
    """The answer where the directory at hand holds `names`."""
    typed = read_typed(text, home, host)
    return answer(typed, used, None if to_list(typed, used) is None else names, None, 50)


@pytest.mark.parametrize("typed, there", [(ONE_SIGN, APART), (APART, ONE_SIGN), (APART, APART)])
def test_a_name_is_found_however_its_accent_is_written_and_a_start_takes_it_as_the_disk_has_it(typed, there):
    # Catches: «no folder matches» for a folder that is there; a start in a path that the disk does not have.
    got = decide(f"~/{typed}", [there, "work"])
    assert (got["said"], got["absolute"], got["shown"]) == (f"~/{there}", f"{HOME}/{there}", f"~/{there}")
    assert got["suggested"] is None and "nothing" not in got                 # Enter starts there
    assert decide(f"{HOME}/{typed}", [there])["absolute"] == f"{HOME}/{there}"
    bare = decide(typed, [there])                                            # a bare name is completed first
    assert (bare["suggested"], bare["completed"]) == (f"~/{there}", f"~/{there}/")


def test_of_two_that_look_alike_the_one_that_is_typed_is_taken():
    # Catches: the wrong one of two folders, on a disk that keeps both.
    for one in (ONE_SIGN, APART):
        assert decide(f"~/{one}", [APART, ONE_SIGN])["absolute"] == f"{HOME}/{one}"


def test_a_part_of_such_a_name_finds_it_in_any_case():
    assert matching([APART + "-vecchia", "work"], "CITT\u00c0", 50) == ([APART + "-vecchia"], 0)
    assert matching(["la-" + APART], ONE_SIGN, 50) == (["la-" + APART], 0)
    assert decide(f"~/{ONE_SIGN}", [APART + "-a"])["suggested"] == f"~/{APART}-a"


def test_a_used_folder_is_known_so_too():
    used = (UsedFolder(f"/srv/{APART}", f"/srv/{APART}", 1, 1),)
    got = decide(f"/srv/{ONE_SIGN}", None, used)
    assert (got["absolute"], got["said"]) == (f"/srv/{APART}", f"/srv/{APART}")


@pytest.mark.parametrize("typed", [r"\\nas\projects\app", r"\\wsl.localhost\projects\app", "//nas/projects/app/"])
def test_a_folder_of_another_machine_is_taken_by_enter_as_it_is_typed(typed):
    # Catches: «no folder matches», and an Enter that does nothing, for a folder that was never looked at on purpose.
    place = "//wsl.localhost/projects/app" if "wsl" in typed else "//nas/projects/app"
    got = decide(typed, ["never asked"], host=WINDOWS, home="C:/Users/user")
    assert got["said"] == place and got["absolute"].rstrip("/") == place
    assert got["suggested"] is None and "nothing" not in got and got["names"] == []


def test_a_used_one_that_goes_on_from_it_is_still_offered_first():
    used = (UsedFolder("//nas/projects/app", "//nas/projects/app", 1, 1),)
    assert decide(r"\\nas\projects\a", None, used, WINDOWS, "C:/Users/user")["suggested"] == "//nas/projects/app"


def test_a_folder_that_was_looked_for_and_is_not_there_still_starts_nothing():
    for host, home in ((LINUX, HOME), (MACOS, "/Users/user"), (WINDOWS, "C:/Users/user")):
        got = decide("~/zzz", ["work"], host=host, home=home)
        assert got["said"] == "no folder matches" and got["nothing"]
