"""Who may read the app's own folder on the third host: its access list, read, and written when it lets in anybody else.

A file's mode means nothing there: who reads it is in a list, and a file made in a folder takes the folder's. The
folder holds the control file's token, the log and the sessions' names. Python gives a folder made with mode `0o700` a
list for its owner, the system and the administrators alone (https://docs.python.org/3.14/library/os.html#os.mkdir);
one made by another program takes the list of the folder above it, which is private under the person's profile and may
be anybody's on another drive. So the list is read at each start, before anything is written
(https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists), and put right when it is not private.

The system and the administrators always stay in it: they can take any file, and a backup needs them.
"""
from __future__ import annotations

import ctypes                                                                # the list's own memory
import struct                                                                # its fields
from ctypes import byref                                                     # an answer's place

from ade.adapters.refusal import Refused, refused                            # a folder that stays open to others
from ade.adapters.windows import process, winapi                             # this account; the calls to the system

SYSTEM = bytes.fromhex("010100000000000512000000")                           # S-1-5-18
ADMINISTRATORS = bytes.fromhex("01020000000000052000000020020000")           # S-1-5-32-544
OWNER = bytes.fromhex("010100000000000304000000")                            # S-1-3-4: whoever owns the file
MAKER = bytes.fromhex("010100000000000300000000")                            # S-1-3-0: whoever makes a file in it
DENIES = frozenset({1, 6, 10, 12})                                           # the kinds of an entry that keeps out
HEAD, ENTRY = "<BBHHH", "<BBHI"                                              # the list's head; an entry's
REVISION, INHERITED_BELOW = 2, 3                                             # a plain list; what is made in it takes it
ALL_RIGHTS = 0x1F01FF                                                        # `FILE_ALL_ACCESS`
ALONE = "a folder that this account alone can read"                          # what is refused


def keep_private(folder: str) -> bool:
    """See that `folder` lets in this account, the system and the administrators, and nobody else: its list is read, and
    written when it says otherwise. True when it was written. Refused by name when that cannot be shown: the folder is
    another account's, its disk keeps no lists, or the system does not answer. An `OSError` would not do: a start goes
    on after one (`launcher.serve`), and would write the control file's token there."""
    own = process.own_account()                                              # one whole number
    me = own.to_bytes((own.bit_length() + 7) // 8, "big")                    # and its bytes again
    try:
        owner, entries = _read(folder)                                       # as it is now
        if owner not in (me, SYSTEM, ADMINISTRATORS):                        # another's, who may change its list
            raise Refused(refused(f"{ALONE}: {folder} is another account's"))  # nothing is written in it
        if private(entries, me) and (owner == me or _names(entries, me)):    # nobody else, and this account is in
            return False                                                     # left as it is
        _write(folder, built([me, SYSTEM, ADMINISTRATORS]))                  # these three, and nothing from above
        if private(_read(folder)[1], me):                                    # read again
            return True                                                      # put right
    except OSError as error:                                                 # not asked, or not allowed
        raise Refused(refused(f"{ALONE}: {folder} ({error.strerror})")) from error  # the system's words
    raise Refused(refused(f"{ALONE}: {folder} is on a disk that keeps no access lists"))  # written, and still open


def private(entries: bytes | None, me: bytes) -> bool:
    """Whether the access list `entries` lets in nobody but `me`, the system and the administrators. No list at all lets
    in everybody; an entry of an unknown kind counts as letting in."""
    known = {me, SYSTEM, ADMINISTRATORS, OWNER, MAKER}                       # whom it may name
    return entries is not None and all(kind in DENIES or account in known for kind, account in _entries(entries))


def _names(entries: bytes, me: bytes) -> bool:
    """Whether the list lets `me` in by name: a folder made by an elevated start is the administrators', and lets in the
    same person without elevation only so."""
    return any(kind not in DENIES and account == me for kind, account in _entries(entries))  # not by its owner's entry


def _entries(entries: bytes) -> list[tuple[int, bytes]]:
    """Each entry of the access list: its kind, and the account it names."""
    found, at = [], struct.calcsize(HEAD)                                    # the first one
    for _ in range(struct.unpack_from(HEAD, entries)[3]):                    # as many as its head says
        kind, _flags, size, _rights = struct.unpack_from(ENTRY, entries, at)  # one entry's head
        account = entries[at + struct.calcsize(ENTRY):at + size]             # then the account, and what may follow it
        found.append((kind, account[:8 + 4 * account[1]]))                   # a head of eight, four for each part
        at += size                                                           # the next one
    return found                                                             # in order


def built(accounts: list[bytes]) -> bytes:
    """An access list that gives each of `accounts` every right, over the folder and all that is made in it."""
    head = struct.calcsize(ENTRY)                                            # what stands before the account
    entries = b"".join(struct.pack(ENTRY, 0, INHERITED_BELOW, head + len(one), ALL_RIGHTS) + one for one in accounts)
    return struct.pack(HEAD, REVISION, 0, struct.calcsize(HEAD) + len(entries), len(accounts), 0) + entries  # whole


def _read(folder: str) -> tuple[bytes, bytes | None]:
    """(who owns `folder`, its access list or None when it has none), as bytes."""
    owner, entries, whole = winapi.POINT(), ctypes.POINTER(winapi.Acl)(), winapi.POINT()  # three places
    what = winapi.OWNER_INFORMATION | winapi.DACL_INFORMATION                # both, in one question
    _done(winapi.GetNamedSecurityInfoW(folder, winapi.SE_FILE_OBJECT, what, byref(owner), None, byref(entries), None,
                                       byref(whole)), folder)                # `whole` holds the two others
    try:
        account = ctypes.string_at(owner, winapi.GetLengthSid(owner))        # the owner's identifier
        return account, ctypes.string_at(entries, entries[0].size) if entries else None  # copied: `whole` goes away
    finally:
        winapi.LocalFree(whole)                                              # as its page asks


def _write(folder: str, entries: bytes) -> None:
    """`entries` in the place of the folder's access list, with nothing taken from the folder above it; what is in the
    folder follows."""
    what = winapi.DACL_INFORMATION | winapi.PROTECTED_DACL                   # the list alone, its own
    _done(winapi.SetNamedSecurityInfoW(folder, winapi.SE_FILE_OBJECT, what, None, None, entries, None), folder)


def _done(said: int, folder: str) -> None:
    """Raise what these two calls answer instead of setting an error."""
    if said != winapi.NO_ERROR:                                              # the number is the answer itself
        raise OSError(said, f"the access list of the app's folder ({said})", folder)  # the system's number
