"""Text that must never be looked up as a path, told by the text alone, and files that must never be handed to another
program, told by their names. Pure: nothing is read.

A session's screen, its transcript, a downloaded theme and a command's argument may name anything. On the first two
systems that is harmless: `//host/a` is `/host/a`, `CON` and `a:b` are names like any other, and where a path leads is
judged once its links are followed (`usecases._checkout`). On the third, to look is to act:

- `\\\\host\\share\\a` opens a connection to another machine under the person's own account, `\\\\.\\pipe\\x` one to a
  program of this one;
- `CON`, `NUL.txt` and `COM1` are devices, and a read of one may never end;
- `a.txt:s` is a stream behind `a.txt`, and `C:a` or `\\a` is read from wherever the process stands;
- a name's last dot or space is dropped by the system, so what opens is not what was read.

There `barred` refuses such a text before the disk. It takes the inner form (`model.path_form.inner`), where another
way to write a drive's path (`\\\\?\\C:\\a`, `/c/a`) is `C:/a` already and its names are judged like any other's.
`starts` names the kinds of file that system starts, or lets a program start from, when they are «opened».

Sources: Microsoft, «Naming files, paths and namespaces», «File path formats on Windows systems», «File streams»; the
names are Python's own reading of the first (`ntpath.isreserved`). Microsoft, «Blocked attachments in Outlook»: the
kinds of file that can start a program.
"""
from __future__ import annotations

import ntpath                                                                # that system's reserved names: text, no disk

from ade.model.path_form import LINUX, WINDOWS, folded, is_network, rooted, same  # a path's written forms

ELSEWHERE = "another machine, or a device of this one"                       # `//server/share/a`, `//./pipe/x`
NO_PLACE = "a path read from wherever the process stands"                    # `C:a`, `/usr`, `\a`
NAME = "a name the system reads as something else"                           # `CON`, `a.txt:s`, `a.`, `a*`
_STARTED = frozenset("""
    ade adp apk app appcontent-ms application appref-ms appx asp aspx asx bas bat bgi cab cdxml cer chm cmd cnt com cpl
    crt csh der diagcab exe fxp gadget grp hlp hpj hta htc img inf ins iso isp its jar jnlp js jse ksh library-ms lnk
    mad maf mag mam maq mar mas mat mau mav maw mcf mda mdb mde mdt mdw mdz mht mhtml msc msh msh1 msh1xml msh2 msh2xml
    mshxml msi msp mst msu ops osd pcd pif pl plg prf prg printerexport ps1 ps1xml ps2 ps2xml psc1 psc2 psd1 psdm1 pssc
    pst py pyc pyo pyw pyz pyzw reg scf scr sct search-ms settingcontent-ms shb shs theme tmp udl url vb vbe vbp vbs vhd
    vhdx vsmacros vsw webpnp website ws wsb wsc wsf wsh xbap xll xnk
    ahk appinstaller appxbundle au3 deskthemepack msix msixbundle psm1 rb rbw rdp searchconnector-ms sh tcl themepack vsix
""".split())                                                                 # Microsoft's list whole; the last line: ours


def barred(path: str, host: str = LINUX, near: str = "") -> str | None:
    """Why `path`, in the inner form, is never looked up on `host`, or None when it may be (always, on the first two
    systems). `near` is a folder trusted already, the checkout or the folder a person named: a network folder is let
    through only on `near`'s own, and the names of `near` itself are not judged again in a path under it."""
    if host != WINDOWS:                                                      # a path there is only a path
        return None                                                          # its links decide where it leads
    root = rooted("", path, host)                                            # `C:/`, `//server/share`; "": not absolute
    if is_network(path, host) and not (root and same(root, rooted("", near, host), host)):  # not `near`'s machine
        return ELSEWHERE                                                     # to look is to connect
    if not root and (path[:1] in ("/", "\\") or path[1:2] == ":"):           # from the current drive, or a drive's folder
        return NO_PLACE                                                      # no one place
    known = near.rstrip("/") + "/"                                           # what stands before a path under it
    under = bool(near) and folded(path.rstrip("/"), host).startswith(folded(known, host))  # below it: trusted up to there
    names = path[len(known if under else root):].split("/")                  # the names left to judge
    return NAME if any(ntpath.isreserved("/" + name) for name in names) else None  # its slash: `a:s` is no drive there


def starts(name: str, host: str = LINUX) -> bool:
    """Whether a file so named may start a program when `host` «opens» it, by its last ending in any case; never on
    the first two systems, where the file itself is looked at (`adapters.default_app`)."""
    ending = name.rpartition(".")[2].lower() if "." in name else ""          # `a.txt.BAT` → `bat`
    return host == WINDOWS and ending in _STARTED                            # or one that only shows
