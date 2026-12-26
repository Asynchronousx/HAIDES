"""`macos.fonts` on any host: which families are offered, and that all that was given to us is given back. The system's
library is made up: each font is a family and its traits; `real_fonts.py` asks the real one."""
import asyncio                                                               # the fonts are asked for on a loop

import pytest                                                                # an expected error

from ade.adapters.font_lister import FontListError                           # the port's own error
from ade.adapters.macos import fonts                                         # under test

FIXED, BOLD = 1 << 10, 1 << 1                                                # two traits, as the system's header has them


class Library:
    """A made-up Core Text: its fonts, and what was handed out and not given back."""
    family, traits, kinds = "family", "traits", "kinds"                      # the names of what is asked

    def __init__(self, held):
        """`held`: (family or None, traits or None) for each font; None instead of the list: it gives none."""
        self.held, self.out = held, []                                       # what it has; what is not back yet

    def CTFontCollectionCreateFromAvailableFonts(self, options):             # noqa: N802 the system's own names
        """The collection."""
        assert options is None                                               # every font
        return self._given("collection")                                     # ours to give back

    def CTFontCollectionCreateMatchingFontDescriptors(self, collection):     # noqa: N802
        """The list of the fonts, or nothing."""
        assert collection == "collection"                                    # the one it gave
        return self._given("list") if self.held is not None else None        # ours too

    def CFArrayGetCount(self, found):                                        # noqa: N802
        """How many."""
        assert found in self.out                                             # not after it was given back
        return len(self.held)                                                # all of them

    def CFArrayGetValueAtIndex(self, found, index):                          # noqa: N802
        """One font, the list's own."""
        assert found in self.out                                             # not after it was given back
        return self.held[index]                                              # as it is

    def CTFontDescriptorCopyAttribute(self, font, name):                     # noqa: N802
        """Its family or its traits, a copy; nothing when it has none."""
        value = font[0] if name == self.family else font[1]                  # one of the two
        return None if value is None else self._given((name, value))         # ours to give back

    def CFDictionaryGetValue(self, traits, name):                            # noqa: N802
        """The bits' number, or nothing."""
        assert traits in self.out and name == self.kinds                     # of a copy we still have
        return traits if traits[1] >= 0 else None                            # below 0: traits with no bits

    def CFNumberGetValue(self, number, kind, place):                         # noqa: N802
        """The bits, in the place."""
        assert kind == 4                                                     # sixty-four of them
        place._obj.value = number[1]                                         # filled
        return True                                                          # exactly

    def CFStringGetCString(self, name, room, size, code):                    # noqa: N802
        """The family's name, when it fits."""
        assert (size, code) == (len(room), 0x08000100)                       # as long as the room; UTF-8
        text = name[1].encode()                                              # its letters
        if len(text) < size:                                                 # with the zero that ends it
            room.value = text                                                # filled
        return len(text) < size                                              # or not

    def CFRelease(self, what):                                               # noqa: N802
        """Given back, once."""
        self.out.remove(what)                                                # an error when it was not out

    def _given(self, what):
        """`what`, noted as handed out."""
        self.out.append(what)                                                # until it is given back
        return what                                                          # to the caller


def listed(monkeypatch, held):
    """What the settings read from a machine with these fonts, and the library after it."""
    library = Library(held)                                                  # made up
    monkeypatch.setattr(fonts, "Library", lambda: library)                   # in the place of the real one
    return asyncio.run(fonts.MacFontLister().monospace_families()), library  # asked as the settings ask


def test_the_families_of_one_width_are_listed_once_and_sorted(monkeypatch):
    # Catches: a proportional font offered for the terminal, a family once per face, the system's own hidden faces, one
    # with no name, or anything the system lent that is never given back (a megabyte at each opening of the settings).
    got, library = listed(monkeypatch, [("Menlo", FIXED), ("Helvetica", BOLD), ("andale mono", FIXED | BOLD),
                                        ("Menlo", FIXED | BOLD), (".SF NS Mono", FIXED), (None, FIXED), ("Zapfino", None),
                                        ("Nobits", -1), ("x" * 2000, FIXED)])
    assert got == ["andale mono", "Menlo"] and library.out == []             # as a person reads a list; all given back


def test_a_machine_with_none_of_one_width_says_none_and_one_with_no_list_says_so(monkeypatch):
    # Catches: «no font is installed» said of a library that gave no answer, or a failure said of an empty list.
    assert listed(monkeypatch, [("Helvetica", 0)])[0] == []                  # asked, and there is none
    with pytest.raises(FontListError, match="the system gave no list of its fonts: no font is described"):
        listed(monkeypatch, None)                                            # it gave none


def test_a_system_without_the_library_says_so(monkeypatch):
    # Catches: a list asked where the library is not, which ends in a traceback in the settings.
    monkeypatch.setattr(fonts, "_FRAMEWORKS", "/made/up/{0}")                # on every host: not there
    with pytest.raises(FontListError, match="the system gave no list of its fonts: .*/made/up/CoreText"):  # by its name
        asyncio.run(fonts.MacFontLister().monospace_families())
