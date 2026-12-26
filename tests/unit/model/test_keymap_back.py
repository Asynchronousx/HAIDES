"""Esc, one action («Esc when not typing + Ctrl+Q»): the default
map binds a bare `esc` to the page action `page:back`, which closes an open panel or asks the backend's `unfold`.
The reserved chord's rule is untouched: `unfold` keeps exactly one chord, and Esc is never a second one (the
terminal keeps Esc for Claude Code). Expected values are written out here.
"""
import pytest                                                                # a refusal

from ade.model.keymap import (DEFAULT_KEYS, LOCAL_ACTIONS, KeymapError, kept, reserved_chord, validate,
                              window_chords)

NAMES = ("tab", "fold", "unfold", "stop", "restart", "delete", "select", "centre", "zoom-in", "zoom-out",
         "zoom-reset", "hide", "pin", "shell")                               # a table's names, written out (C; SH)


def test_esc_is_the_page_action_back_in_the_default_map():
    # Catches: Esc left out of the map (it would do nothing outside a panel's box), or bound to a name the page
    # does not run.
    assert DEFAULT_KEYS["esc"] == "page:back" and "page:back" in LOCAL_ACTIONS


def test_the_default_map_with_esc_is_valid_and_keeps_one_reserved_chord():
    # Catches: a bare `esc` refused for a page action, or the reserved chord moved by it.
    assert validate(DEFAULT_KEYS, NAMES)["esc"] == "page:back"               # accepted as it is
    assert reserved_chord(DEFAULT_KEYS) == "ctrl+q"                          # still the one chord kept from the session
    assert "esc" not in window_chords(DEFAULT_KEYS)                          # never kept from the terminal


def test_esc_bound_to_unfold_is_refused():
    # Catches: Esc made a second reserved chord: it would be kept from the session, and Claude Code interrupts with it.
    with pytest.raises(KeymapError, match="exactly one chord"):
        validate({**DEFAULT_KEYS, "esc": "unfold"}, NAMES)                   # two chords for `unfold`


def test_a_kept_map_without_esc_stays_valid():
    # Catches: a key map kept by hand (`keys.json` replaces the default map whole) refused because it predates Esc.
    kept = {chord: value for chord, value in DEFAULT_KEYS.items() if chord != "esc"}  # as written before
    assert validate(kept, NAMES) == kept                                     # accepted: Esc then does nothing there


def test_a_stored_map_loses_its_bad_lines_alone_and_names_each():
    # Catches: every key of a person lost to one line of an older version; a line dropped without a word.
    keys, out = kept({"ctrl+q": "unfold", "x": "explode", "j": "page:down", "alt+": "page:up", "+": "zoom-in"}, ("unfold", "zoom-in"))
    assert keys == {"ctrl+q": "unfold", "j": "page:down"}                    # the person's own, in their order
    assert sorted(out) == ["+", "alt+", "x"] and "explode" in out["x"]       # each with its reason


def test_the_way_back_to_the_list_is_put_back_only_when_its_own_line_was_the_bad_one():
    # Catches: a map with no way back to the list; the person's own key taken for it; a map that never had one mended.
    usual = reserved_chord(DEFAULT_KEYS)
    assert kept({"q": "unfold", "j": "page:down"}, ("unfold", "zoom-in"))[0] == {"j": "page:down", usual: "unfold"}  # a typed key: back
    assert kept({"q": "unfold", "alt+b": "unfold"}, ("unfold", "zoom-in"))[0] == {"alt+b": "unfold"}  # another line has it
    for lost in ({"j": "page:down"}, {"q": "unfold", usual: "page:down"}, ["unfold"]):  # none; its key taken; no object
        with pytest.raises(KeymapError):
            kept(lost, ("unfold", "zoom-in"))
