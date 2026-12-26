"""An imported palette never replaces another without a word: a VS Code theme takes its file's name, so two files
`theme.json` meet. Every name and colour is made up."""
import asyncio                                                               # the use case's coroutine

from tests.usecases.settings_rig import Settled                              # the service over the fakes

ANSI = ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")  # a theme's names of them


def theme(ground: str) -> str:
    """A VS Code theme on `ground`."""
    colours = {"terminal.background": ground, "terminal.foreground": "#e0e0e0",
               **{f"terminal.ansi{bright}{name}": "#a0b0c0" for name in ANSI for bright in ("", "Bright")}}
    return "{\"type\": \"dark\", \"colors\": " + str(colours).replace("'", '"') + "}"  # as its file says it


def brought(s: Settled, path: str, ground: str) -> str:
    """The name under which the theme at `path` now stands."""
    s.store.imports[path] = theme(ground)                                    # the file as it is now
    return asyncio.run(s.service.import_palette("vscode", path))             # its import


def test_another_palette_of_a_taken_name_takes_the_next_free_one():
    # Catches: the second written over the first, or a changed one over the palette in use.
    s = Settled()
    assert brought(s, "/made-up/a/theme.json", "#101010") == "theme"
    assert brought(s, "/made-up/b/theme.json", "#202020") == "theme 2"       # another one, beside it
    s.service.set_palette("theme 2")                                         # in use
    assert brought(s, "/made-up/b/theme.json", "#303030") == "theme 3"       # changed since: not over it
    assert {name: kept["ground"] for name, kept in s.store.themes.items()} == {
        "theme": "#101010", "theme 2": "#202020", "theme 3": "#303030"}      # each as it was brought in
    assert [kept["name"] for kept in s.store.themes.values()] == ["theme", "theme 2", "theme 3"]


def test_the_same_palette_again_stands_under_the_name_it_has():
    # Catches: one more entry in the list at each import of the same file.
    s = Settled()
    for path, ground in (("/made-up/a/theme.json", "#101010"), ("/made-up/b/theme.json", "#202020")):
        assert [brought(s, path, ground), brought(s, path, ground)] == \
            [brought(s, path, ground)] * 2                                   # one name
    assert sorted(s.store.themes) == ["theme", "theme 2"]


def test_a_name_that_differs_by_its_capitals_alone_is_taken_and_so_is_a_damaged_file():
    # Catches: on a system that keeps `Theme.json` and `theme.json` as one file, the first lost; a file a person may
    # still mend written over.
    s = Settled()
    s.store.themes["Theme"] = {"name": "Theme"}                              # no palette any more
    assert brought(s, "/made-up/a/theme.json", "#101010") == "theme 2" and s.store.themes["Theme"] == {"name": "Theme"}
