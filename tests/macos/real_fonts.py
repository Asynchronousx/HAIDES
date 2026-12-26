"""`macos.fonts` on the real system, with no window on the screen: the fonts of one width that it lists."""
import asyncio                                                               # the fonts are asked for on a loop
import time                                                                  # how long a person waits for them

from ade.adapters.macos import fonts                                         # under test


def test_the_fonts_of_the_system_are_listed():
    # Catches: a list that stops at its first font, one with the proportional ones in it, a face the system keeps for
    # itself, or a call declared in another form than the library has.
    begun = time.monotonic()                                                 # from here
    families = asyncio.run(fonts.MacFontLister().monospace_families())       # as the settings ask
    print(f"fonts of one width, in {time.monotonic() - begun:.2f} s:", families)  # part of the answer
    assert {"Menlo", "Monaco", "Courier New"} <= set(families)               # they come with the system
    assert not {"Helvetica", "Arial", "Times New Roman"} & set(families)     # and these are not of one width
    assert not [name for name in families if name.startswith(".")]           # nor offered under a hidden name
    assert asyncio.run(fonts.MacFontLister().monospace_families()) == families  # asked again: nothing was given back twice
