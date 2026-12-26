"""The second host's installed monospace families, from the system's own library of text (Core Text), asked in this
process: every font it has, each one's family and traits. No program is started and no font's file is read here.

The library keeps some faces for its own use, whose names begin with a dot; it says not to ask for them by name, and
they are left out. A list that the library does not give is a `FontListError`, never an empty one.
"""
from __future__ import annotations

import asyncio                                                               # some hundred fonts, off the loop
from ctypes import CDLL, byref, c_bool, c_char_p, c_int64, c_long, c_uint32, c_void_p, create_string_buffer
from typing import Iterator                                                  # one font after the other

from ade.adapters.font_lister import FontLister, FontListError, _sorted_unique  # the contract, its order

_FRAMEWORKS = "/System/Library/Frameworks/{0}.framework/{0}"                 # where the two libraries are asked for
_FIXED_WIDTH = 1 << 10                                                       # `kCTFontTraitMonoSpace`
_INT64, _UTF8 = 4, 0x08000100                                                # `kCFNumberSInt64Type`; the text's form
_NAME_BYTES = 1024                                                           # a family's name, with room
_CALLS = {                                                                   # each call: what it answers, what it takes
    "CoreText": {"CTFontCollectionCreateFromAvailableFonts": (c_void_p, c_void_p),
                 "CTFontCollectionCreateMatchingFontDescriptors": (c_void_p, c_void_p),
                 "CTFontDescriptorCopyAttribute": (c_void_p, c_void_p, c_void_p)},
    "CoreFoundation": {"CFArrayGetCount": (c_long, c_void_p), "CFArrayGetValueAtIndex": (c_void_p, c_void_p, c_long),
                       "CFDictionaryGetValue": (c_void_p, c_void_p, c_void_p),
                       "CFNumberGetValue": (c_bool, c_void_p, c_long, c_void_p),
                       "CFStringGetCString": (c_bool, c_void_p, c_char_p, c_long, c_uint32),
                       "CFRelease": (None, c_void_p)}}


class MacFontLister(FontLister):
    """Lists fonts; installs and reads none."""

    async def monospace_families(self) -> list[str] | None:
        """The family names, each once, sorted. Raises `FontListError` when the system gives no list."""
        try:
            return _sorted_unique(await asyncio.to_thread(lambda: list(_of_one_width(Library()))))  # in a thread
        except (OSError, AttributeError, ValueError) as error:               # no library, no such call or name; no list
            raise FontListError(f"the system gave no list of its fonts: {error}", "") from error  # its words

    async def system_monospace(self) -> str | None:
        """None: this system names no font for «monospace»; each browser has its own."""
        return None                                                          # nothing is asked


class Library:
    """The two libraries, their calls and the names of what is asked of a font."""

    def __init__(self):
        """Loaded, each call declared. `OSError` without the libraries, `AttributeError` without a call."""
        for library, calls in _CALLS.items():                                # both
            loaded = CDLL(_FRAMEWORKS.format(library))                       # of the system, by its whole path
            for name, (answer, *takes) in calls.items():                     # each one
                call = getattr(loaded, name)                                 # there, or an error that names it
                call.restype, call.argtypes = answer, takes                  # as its header says
                setattr(self, name, call)                                    # by its own name
        text = CDLL(_FRAMEWORKS.format("CoreText"))                          # the one with the names
        self.family, self.traits, self.kinds = (                             # a font's family; its traits; in them, bits
            c_void_p.in_dll(text, name) for name in ("kCTFontFamilyNameAttribute", "kCTFontTraitsAttribute",
                                                     "kCTFontSymbolicTrait"))


def _of_one_width(library: Library) -> Iterator[str]:
    """The families whose characters are all of one width, once for each of their fonts, as the system lists them."""
    fonts = library.CTFontCollectionCreateFromAvailableFonts(None)           # every font there is
    found = library.CTFontCollectionCreateMatchingFontDescriptors(fonts)     # one description each
    library.CFRelease(fonts)                                                 # ours to give back
    if not found:                                                            # it has none to give
        raise ValueError("no font is described")                             # not «none is of one width»
    try:
        for index in range(library.CFArrayGetCount(found)):                  # in its order
            font = library.CFArrayGetValueAtIndex(found, index)              # the list's own: not given back
            if _bits(library, font) & _FIXED_WIDTH:                          # of one width
                name = _text(library, font)                                  # its family
                if name and not name.startswith("."):                        # the system's own are left out
                    yield name                                               # kept
    finally:
        library.CFRelease(found)                                             # whatever happened


def _bits(library: Library, font: int) -> int:
    """The font's traits as bits; 0 when it says none."""
    traits = library.CTFontDescriptorCopyAttribute(font, library.traits)     # a dictionary, or nothing
    if not traits:                                                           # nothing is said of it
        return 0                                                             # not one to offer
    bits, held = c_int64(0), library.CFDictionaryGetValue(traits, library.kinds)  # a number of its own; not ours
    if held:                                                                 # it is there
        library.CFNumberGetValue(held, _INT64, byref(bits))                  # filled
    library.CFRelease(traits)                                                # a copy: given back
    return bits.value                                                        # as it stands


def _text(library: Library, font: int) -> str:
    """The name of the font's family; "" when it has none that can be read."""
    name = library.CTFontDescriptorCopyAttribute(font, library.family)       # a text, or nothing
    if not name:                                                             # without one
        return ""                                                            # nobody could choose it
    room = create_string_buffer(_NAME_BYTES)                                 # ended by a zero
    whole = library.CFStringGetCString(name, room, _NAME_BYTES, _UTF8)       # False: longer than the room
    library.CFRelease(name)                                                  # a copy: given back
    return room.value.decode("utf-8") if whole else ""                       # as the settings show it
