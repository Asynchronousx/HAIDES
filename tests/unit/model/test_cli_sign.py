"""The sign of a coding CLI (`model/cli_sign`): what a drawing may hold, and the letter of a CLI without one. Would catch:
markup taken for a drawing, a letter that two CLIs share while another was free.
"""
import pytest                                                                # one case a text

from ade.model.cli_sign import PATH, PATH_MAX, letters                       # under test


@pytest.mark.parametrize("path", [
    "M2.3 3.2 6.1 7 2.3 10.8M7.9 10.8h4", "m2.9,11.7V7a4.1 4.1 0 0 1 8.2 0v4.7z", "M1e-3-2.5L+4 .5",
    "M" + "1" * (PATH_MAX - 1)])
def test_the_data_of_a_path_is_a_drawing(path):
    """Moves, lines, curves and arcs, with numbers written in every way that a drawing program writes them."""
    assert PATH.fullmatch(path)


@pytest.mark.parametrize("text", [
    "", " ", "3 4.2 10.8 12", "L3 4", " M3 4", "<path d='M3 4'/>", 'M3 4" onload="x', "M3 4;fill:red", "url(#a)", "M3 4&#10;",
    "M3 4\nL5 6", "M3 4\x00", "M3 4é", "M" + "1" * PATH_MAX])
def test_anything_else_is_none(text):
    """Nothing, a path that starts nowhere, markup, an attribute, a style, an address, a line's end, one sign too many."""
    assert PATH.fullmatch(text) is None


def test_a_cli_without_a_drawing_gets_the_first_letter_nobody_has():
    """In the order a person sees them."""
    assert letters(["my-cli", "made-up", "mine"]) == {"my-cli": "M", "made-up": "A", "mine": "I"}
    assert letters([]) == {}                                                 # each of them has a drawing


def test_the_letter_is_a_capital_and_never_a_dash():
    """`7z` starts with a digit; a command in small letters, as nearly all are, has its letter as large as the signs."""
    assert letters(["7z", "-zed"]) == {"7z": "7", "-zed": "Z"}


def test_with_no_letter_left_the_first_one_is_shared():
    """A sign that two CLIs share says less than two signs, and more than an empty place."""
    assert letters(["a", "aa"]) == {"a": "A", "aa": "A"}
