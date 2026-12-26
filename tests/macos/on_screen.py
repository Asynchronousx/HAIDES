"""The windows on the second host's screen as its window server lists them: the layer and the place of each, by the process
it is of. For a check on the lab's machine that must know a window which the system's «System Events» does not tell, as the
panel of a program with no place in the Dock. Asked through the documented `CGWindowListCopyWindowInfo`
(https://developer.apple.com/documentation/coregraphics/cgwindowlistcopywindowinfo(_:_:)); these three need no permission."""
from __future__ import annotations

import ctypes                                                                # the system's own libraries

GRAPHICS = "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"  # the list, a place out of it
FOUNDATION = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"  # how the list is read
ON_SCREEN, LONG = 1, 10                                                      # `kCGWindowListOptionOnScreenOnly`; `kCFNumberLongType`
POINTER = ctypes.c_void_p                                                    # anything of theirs


class Box(ctypes.Structure):
    """A window's place (`CGRect`), in points from the screen's upper left."""
    _fields_ = [(name, ctypes.c_double) for name in ("left", "top", "width", "height")]  # in this order


def _libraries() -> "tuple[ctypes.CDLL, ctypes.CDLL]":
    """Both, with the types of the calls used here: a pointer cut to an `int` would end the process."""
    graphics, foundation = ctypes.CDLL(GRAPHICS), ctypes.CDLL(FOUNDATION)    # as the system has them
    for call, answer, *taken in (
            (graphics.CGWindowListCopyWindowInfo, POINTER, ctypes.c_uint32, ctypes.c_uint32),
            (graphics.CGRectMakeWithDictionaryRepresentation, ctypes.c_bool, POINTER, POINTER),
            (foundation.CFArrayGetCount, ctypes.c_long, POINTER),
            (foundation.CFArrayGetValueAtIndex, POINTER, POINTER, ctypes.c_long),
            (foundation.CFDictionaryGetValue, POINTER, POINTER, POINTER),
            (foundation.CFNumberGetValue, ctypes.c_bool, POINTER, ctypes.c_long, POINTER),
            (foundation.CFRelease, None, POINTER)):                          # what it answers, then what it takes
        call.restype, call.argtypes = answer, taken                          # told once
    return graphics, foundation                                              # ready


def _key(library: ctypes.CDLL, name: str) -> "int | None":
    """One of the system's own words by which a window's entry is read (`kCGWindowOwnerPID`)."""
    return POINTER.in_dll(library, name).value                               # where that word is


def windows(pid: int) -> "list[tuple[int, int, int, int, int]]":
    """The windows of the process `pid` that are on the screen, the one in front first: its layer, its left, its top, its
    width, its height. None when nobody is logged in at the screen."""
    graphics, foundation = _libraries()                                      # their calls
    listed, found = graphics.CGWindowListCopyWindowInfo(ON_SCREEN, 0), []    # every window that is drawn now
    if not listed:                                                           # no screen
        return []                                                            # none
    owner, layer, place = (_key(graphics, name) for name in ("kCGWindowOwnerPID", "kCGWindowLayer", "kCGWindowBounds"))

    def number(window: int, key: "int | None") -> int:
        """One number of a window's entry; -1 when it has none."""
        held, value = foundation.CFDictionaryGetValue(window, key), ctypes.c_long(-1)  # the system's own kind of number
        return value.value if held and foundation.CFNumberGetValue(held, LONG, ctypes.byref(value)) else -1  # as ours
    for at in range(foundation.CFArrayGetCount(listed)):                     # from the front to the back
        window, box = foundation.CFArrayGetValueAtIndex(listed, at), Box()   # one entry
        if number(window, owner) == pid:                                     # this process's
            graphics.CGRectMakeWithDictionaryRepresentation(foundation.CFDictionaryGetValue(window, place), ctypes.byref(box))
            found.append((number(window, layer), *(int(part) for part in (box.left, box.top, box.width, box.height))))
    foundation.CFRelease(listed)                                             # ours to give back
    return found                                                             # in their order
