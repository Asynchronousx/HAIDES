"""Where this person's Documents and Desktop are, and whether the app reads them as any other folder: OneDrive keeps
both in the cloud on many a PC. Nothing is written; one small file is read that is on the disk already, so nothing is
fetched. What is said here names no file and no folder, also when it fails: how many, how long, and of which kind.

The system hides the mark of such a folder from most programs, and shows it to one that asks
(https://learn.microsoft.com/en-us/windows/win32/cfapi/build-a-cloud-file-sync-engine, «Compatibility with applications
that use reparse points»): it is looked at both ways."""
import asyncio                                                               # the reader is a coroutine
import ctypes                                                                # where the two are
import os                                                                    # a name's marks
import time                                                                  # how long a listing takes
import traceback                                                             # where a failure happened
import uuid                                                                  # the two by their numbers

import pytest                                                                # one case for each

from ade.adapters.windows import files                                       # under test
from ade.model.tree import FILE                                              # what may be read

PLACES = {"Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7", "Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641"}
# https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid
CLOUD, MASK = 0x9000001A, 0xFFFF0FFF                                         # `IO_REPARSE_TAG_CLOUD`, of any number
SHOWN = 2                                                                    # `PHCM_EXPOSE_PLACEHOLDERS`
MOST, LARGEST = 300, 65_536                                                  # files looked at; bytes read


def place(number: str) -> str:
    """Where a folder of the person's is, as the system says it."""
    said = ctypes.c_wchar_p()                                                # its answer
    given = ctypes.WinDLL("shell32").SHGetKnownFolderPath(uuid.UUID(number).bytes_le, 0, None, ctypes.byref(said))
    path = said.value                                                        # copied
    ctypes.WinDLL("ole32").CoTaskMemFree(said)                               # given back
    assert given == 0 and path, hex(given & 0xFFFFFFFF)                      # it is there
    return path                                                              # its full path


def mark(path: str) -> int:
    """The number of the folder's mark, or 0: by its entry in the folder above. Nothing in it is opened."""
    above, name = os.path.split(path)                                        # where it stands
    with os.scandir(above) as names:                                         # as the app lists a folder
        entry = next(entry for entry in names if entry.name.casefold() == name.casefold())  # itself
    return entry.stat(follow_symlinks=False).st_reparse_tag                  # as it is listed


def kind(path: str) -> str:
    """What kind of folder it is, in words, and whether this program sees that by itself."""
    plain = mark(path)                                                       # as every program of the app does
    ask = ctypes.WinDLL("ntdll").RtlSetThreadPlaceholderCompatibilityMode    # this thread's own way of looking
    ask.argtypes, ask.restype = [ctypes.c_byte], ctypes.c_byte               # its answer: the way before
    before = ask(SHOWN)                                                      # such marks are shown from here on
    try:
        whole = mark(path)                                                   # what it is
    finally:
        ask(max(before, 0))                                                  # as it was
    if whole & MASK != CLOUD:                                                # not kept by such a service
        return f"with a mark of its own ({whole:#x})" if whole else "an ordinary folder"  # a link has one too
    return f"kept in the cloud, {'and seen as such' if plain else 'seen as an ordinary folder'} by the app"  # both


async def looked(path: str) -> "list[str]":
    """The folder read as the app reads one: what was seen, in numbers."""
    reader, begun = files.WinFsReader(), time.monotonic()                    # under test; from here
    listed = await reader.list_dir(path, path)                               # as the Files tab does
    said = [f"{kind(path)}; {len(listed)} names, listed in {time.monotonic() - begun:.2f} s"]  # in the report
    real = await reader.resolve(path)                                        # as a start does with its folder
    held = [f"{real}/{entry.name}" for entry in listed if entry.kind == FILE][:MOST]  # some of its files
    away = {one for one in held if await reader.away(one)}                   # those that would be fetched
    here = sorted((os.path.getsize(one), one) for one in held if one not in away)  # the smallest first
    for size, one in [each for each in here if 0 < each[0] <= LARGEST][:1]:  # one of them, when there is one
        whole, cut = await reader.read_bytes(await reader.resolve(one), LARGEST)  # as a click does
        said.append(f"one of its files read, {len(whole)} bytes")            # and nothing more is said of it
        assert (len(whole), cut) == (size, False)                            # all of it
    said.append(f"{len(away)} of {len(held)} files are in the cloud alone, and stay there")  # in the report
    assert {one for one in held if await reader.away(one)} == away           # nothing was brought down by this
    return said                                                              # no name among them


@pytest.mark.parametrize("name", PLACES)
def test_a_folder_of_the_persons_own_is_read_as_any_other(name):
    # Catches: a person whose first folder is one of these two and who gets an error for every path in it; or a look at
    # it that brings files down from the cloud.
    try:
        path = place(PLACES[name])                                           # where it is
        if path.startswith("\\\\"):                                          # a company's own computer keeps it
            return print(f"{name}: on another computer, which the app does not open")  # as it says itself
        print("\n".join(f"{name}: {line}" for line in asyncio.run(looked(path))))  # in the report
    except Exception as error:                                               # noqa: BLE001 its words may name a file
        where = [f"{one.name} {one.lineno}" for one in traceback.extract_tb(error.__traceback__)]  # functions, lines
        number = getattr(error, "winerror", None) or getattr(error, "errno", None)  # the system's, when it has one
        raise AssertionError(f"{name}: {type(error).__name__} {number} in {' > '.join(where)}") from None  # no more
