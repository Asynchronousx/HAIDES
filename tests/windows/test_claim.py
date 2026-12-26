"""`windows.access_list` and `windows.claim` on any host: which access lists are private, what is done with one that is
not, and one claim a folder. The lists are bytes laid out as the system lays them out; a folder's list is made up."""
import ctypes                                                                # where a made-up list is kept
import errno                                                                 # a lock that fails for another reason
import os                                                                    # what a child would inherit
import struct                                                                # an entry of another kind

import pytest                                                                # one case per list

from ade.adapters.control_file import LOCK_NAME                              # the claim's file
from ade.adapters.refusal import Refused                                     # a folder that stays open
from ade.adapters.windows import access_list, claim, winapi                  # under test
from tests.fakes.env import FakeEnv                                          # the app's folders, made up
from tests.windows.standins import ME, Locks, System, failure, put           # calls made up

SELF = bytes([1, 2]) + bytes(6) + b"madeupme"                                # an identifier as long as its parts say
EVERYONE = bytes.fromhex("010100000000000100000000")                         # S-1-1-0
USERS = bytes.fromhex("01020000000000052000000021020000")                    # S-1-5-32-545
KEPT = [SELF, access_list.SYSTEM, access_list.ADMINISTRATORS]                # who is let in when it is written


def listed(*entries):
    """An access list of `entries`, each (its kind, its account), four bytes of padding after each account."""
    body = b"".join(struct.pack("<BBHI", kind, 0, 12 + len(who), 0x1F01FF) + who + bytes(4) for kind, who in entries)
    return struct.pack("<BBHHH", 2, 0, 8 + len(body), len(entries), 0) + body  # its head, then each


class Folder:
    """One folder's owner and list behind the two calls; `sticks` False: a disk that forgets the list it is given."""

    def __init__(self, monkeypatch, owner=SELF, entries=None, sticks=True, said=0):
        """In the place of the system's calls until the test ends."""
        self.owner, self.entries, self.sticks, self.said, self.freed = owner, entries, sticks, said, 0  # as told
        self.kept = []                                                       # the memory that was handed out
        put(monkeypatch, GetNamedSecurityInfoW=self.read, SetNamedSecurityInfoW=self.write, LocalFree=self.free,
            GetLengthSid=lambda place: len(self.owner))                      # one identifier is asked about
        monkeypatch.setattr(access_list.process, "own_account", lambda: int.from_bytes(SELF, "big"))  # this account

    def read(self, path, kind, what, owner, group, entries, audit, whole):
        """`GetNamedSecurityInfoW`: two places inside a third, which the caller gives back."""
        assert (kind, what) == (1, 5) and group is None and audit is None    # a file; its owner and its list
        if self.said:                                                        # not answered
            return self.said                                                 # the number itself
        there = self.entries or b"\0"                                        # a byte of its own, when there is none
        self.kept = [ctypes.create_string_buffer(one, len(one)) for one in (self.owner, there)]  # held until freed
        owner._obj.value = whole._obj.value = ctypes.addressof(self.kept[0])  # where the owner is
        if self.entries is not None:                                         # it has a list
            entries._obj.contents = winapi.Acl.from_buffer(self.kept[1])     # where it is
        return 0                                                             # answered

    def write(self, path, kind, what, owner, group, entries, audit):
        """`SetNamedSecurityInfoW`: the list alone, and nothing from the folder above."""
        assert (kind, what) == (1, 0x80000004) and (owner, group, audit) == (None, None, None)  # nothing else changes
        if self.sticks:                                                      # a disk that keeps lists
            self.entries = entries                                           # as given
        return 0                                                             # said to be done, whatever the disk does

    def free(self, whole):
        """`LocalFree`."""
        self.freed += 1                                                      # counted


@pytest.mark.parametrize("entries, private", [
    (None, False), (listed(), True),                                         # no list: everybody. An empty one: nobody
    (listed((0, SELF), (0, access_list.SYSTEM), (0, access_list.ADMINISTRATORS)), True),
    (listed((0, access_list.OWNER), (0, access_list.MAKER)), True),          # whoever owns it, whoever makes a file
    (listed((0, SELF), (0, EVERYONE)), False), (listed((0, USERS)), False),  # another account, anywhere in it
    (listed((1, EVERYONE), (0, SELF)), True), (listed((9, USERS)), False),   # kept out; let in on a condition
    (listed((99, USERS)), False)])                                           # a kind this does not know
def test_a_private_list_lets_in_nobody_else(entries, private):
    # Catches: a list whose second entry is never looked at, «no list» read as «nobody», or an entry that keeps an
    # account out taken for one that lets it in.
    assert access_list.private(entries, SELF) is private                     # by its bytes


def test_a_list_that_is_built_reads_back_as_private():
    # Catches: a list the system would refuse (a wrong size, a wrong count), or one that leaves this account out.
    made = access_list.built(KEPT)                                           # the three
    revision, _, size, count, _ = struct.unpack_from("<BBHHH", made)         # its head
    assert (revision, size, count) == (2, len(made), 3)                      # as the system reads it
    assert access_list._entries(made) == [(0, who) for who in KEPT]          # each let in, in order
    assert access_list.private(made, SELF) and made[9] == 3                  # what is made in the folder takes it


def test_a_private_folder_is_left_as_it_is(monkeypatch):
    # Catches: the person's own list replaced at every start, or the system's memory never given back.
    mine = Folder(monkeypatch, entries=listed((0, SELF), (0, access_list.SYSTEM)))  # private already
    before = mine.entries                                                    # as it was
    assert access_list.keep_private("C:/made") is False                      # nothing written
    assert mine.entries is before and mine.freed == 1                        # and the answer given back


@pytest.mark.parametrize("owner, entries", [
    (SELF, None), (SELF, listed((0, SELF), (0, USERS))),                     # everybody; the machine's accounts
    (access_list.ADMINISTRATORS, listed((0, access_list.OWNER)))])           # by an elevated start: shut to this one
def test_a_folder_that_is_not_as_it_should_be_is_put_right(monkeypatch, owner, entries):
    # Catches: a token written where every account of the machine reads it, or a person shut out of the app's folder
    # because its first start was an administrator's.
    folder = Folder(monkeypatch, owner=owner, entries=entries)               # as another program left it
    assert access_list.keep_private("C:/made") is True                       # written
    assert folder.entries == access_list.built(KEPT) and folder.freed == 2   # these three, read again


@pytest.mark.parametrize("folder, why", [
    ({"owner": USERS}, "another account's"), ({"said": 5}, r"\(5\)"),        # not ours; not answered
    ({"entries": None, "sticks": False}, "keeps no access lists")])          # a memory card
def test_a_folder_that_stays_open_is_refused_by_name(monkeypatch, folder, why):
    # Catches: a start that goes on and writes the token in a folder others read. An `OSError` would do just that.
    Folder(monkeypatch, **folder)                                            # as told
    with pytest.raises(Refused, match=f"^not available on this system: {access_list.ALONE}: C:/made .*{why}"):
        access_list.keep_private("C:/made")                                  # the start ends with this line


@pytest.fixture
def claims(monkeypatch, tmp_path):
    """The locks of this host's files, a private folder, and the app's folders under the test's own."""
    Folder(monkeypatch, entries=listed((0, SELF)))                           # private
    locks = Locks(monkeypatch)                                               # nothing is held
    locks.env = FakeEnv(tmp_path)                                            # where the runtime folder is
    return locks                                                             # to look at


def test_one_backend_claims_the_folder_until_it_ends(claims):
    # Catches: two backends over one set of files, a claim kept by a clean end, or a lock file taken for the claim.
    first = claim.claim(claims.env)                                          # the folder is made
    assert first is not None and claim.claim(claims.env) is None             # one, and no second
    first.release(), first.release()                                         # twice is harmless
    assert claims.held == {} and (claims.env.app_dirs().runtime / LOCK_NAME).exists()  # the file stays
    second = claim.claim(claims.env)                                         # the next start
    assert second is not None                                                # over the same file
    second.release()                                                         # let go


def test_no_child_inherits_the_claim(claims, monkeypatch):
    # Catches: a session's shell that keeps the claim after the backend ended: the app would not start again.
    opened, plain = [], os.open                                              # each descriptor
    monkeypatch.setattr(os, "open", lambda *args: opened.append(plain(*args)) or opened[-1])  # kept
    held = claim.claim(claims.env)                                           # claimed
    assert [os.get_inheritable(fd) for fd in opened] == [False]              # one file, this process's alone
    assert claim.claim(claims.env) is None                                   # another start is told
    with pytest.raises(OSError):                                             # its descriptor is closed again
        os.fstat(opened[1])                                                  # nothing is kept
    held.release()                                                           # let go


def test_a_lock_that_fails_is_an_error_and_not_another_backend(claims):
    # Catches: «another HAIDES runs» said on a disk that cannot lock: the person would look for a window that is not.
    claims.fails = errno.EINVAL                                              # the disk's own answer
    with pytest.raises(OSError, match="made up"):                            # as raised: the start goes on, and says it
        claim.claim(claims.env)                                              # asked


def test_a_folder_open_to_others_is_never_claimed(claims, monkeypatch):
    # Catches: a lock file, then a token, written in a folder that could not be made private.
    Folder(monkeypatch, entries=None, sticks=False)                          # everybody's
    with pytest.raises(Refused, match=access_list.ALONE):                    # by name
        claim.claim(claims.env)                                              # asked
    assert not (claims.env.app_dirs().runtime / LOCK_NAME).exists()          # nothing was written


def test_the_account_is_the_one_the_process_runs_as(monkeypatch):
    # Catches: an account's number turned into other bytes than it came from: no list would ever be private.
    System().put(monkeypatch)                                                # this process
    own = access_list.process.own_account()                                  # as one number
    assert own.to_bytes((own.bit_length() + 7) // 8, "big") == ME            # and back
    assert failure(5).winerror == 5                                          # as an error carries it there
