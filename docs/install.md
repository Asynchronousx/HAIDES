# Install

The files, what macOS and Windows ask at the first opening, the AppImage in the applications menu, the checksums, and a
prompt with which a coding session installs HAIDES.

One file for each system, from the [releases page](https://github.com/Asynchronousx/HAIDES/releases/latest) of this repository:

| system | file | install |
|---|---|---|
| macOS, Apple silicon | [`HAIDES-1.0.0-macos-arm64.dmg`](https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES-1.0.0-macos-arm64.dmg) | open it and drag HAIDES to Applications; then [the first opening](#the-first-opening-on-macos-and-windows) |
| Windows 11, x64 | [`HAIDES-1.0.0-windows-x64-setup.exe`](https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES-1.0.0-windows-x64-setup.exe) | start it, no administrator needed; then [the first opening](#the-first-opening-on-macos-and-windows) |
| Ubuntu, Debian | [`HAIDES_1.0.0_amd64.deb`](https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES_1.0.0_amd64.deb) | `sudo apt install ./HAIDES_1.0.0_amd64.deb` |
| Fedora | [`HAIDES-1.0.0.x86_64.rpm`](https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES-1.0.0.x86_64.rpm) | `sudo dnf install ./HAIDES-1.0.0.x86_64.rpm` |
| any other Linux | [`HAIDES-1.0.0-x86_64.AppImage`](https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES-1.0.0-x86_64.AppImage) | make it executable and start it |

It was tried on macOS 26 and on Windows 11; on older ones it has not been.

## The first opening on macOS and Windows

HAIDES carries no signature from Apple or Microsoft. Both stop such an app once, when a browser downloaded it.

**macOS.** The first opening ends in a warning: press **Done**, not *Move to Trash*. Then open System Settings, Privacy & Security, scroll to the bottom and press **Open Anyway**; the button stays there for about an hour.

Or install it from the terminal. A browser marks what it downloads and `curl` does not, so macOS asks nothing:

    curl -fL https://github.com/Asynchronousx/HAIDES/releases/download/v1.0.0/HAIDES-1.0.0-macos-arm64.zip -o /tmp/HAIDES.zip && ditto -xk /tmp/HAIDES.zip /Applications && open -a HAIDES

For an update, quit HAIDES and put the old one in the Trash first. On a Mac that a company manages, keep to *Open Anyway*; if the button is not there, the company does not allow it.

**Windows.** «Windows protected your PC»: press **More info**, then **Run anyway**. Where Smart App Control is on, Windows starts no unsigned installer, and HAIDES cannot be installed there.

## On Linux

The deb and the rpm add HAIDES to your applications on install. The AppImage joins them with these lines, `A` being
the path where you put it:

    A=~/Applications/HAIDES-1.0.0-x86_64.AppImage
    chmod +x "$A"
    T=$(mktemp -d); (cd "$T" && "$A" --appimage-extract haides.desktop && "$A" --appimage-extract 'usr/share/icons/*') >/dev/null
    mkdir -p ~/.local/share/applications ~/.local/share/icons
    cp -r "$T/squashfs-root/usr/share/icons/hicolor" ~/.local/share/icons/
    sed "s|^Exec=.*|Exec=\"$A\" %U|" "$T/squashfs-root/haides.desktop" > ~/.local/share/applications/haides.new
    mv ~/.local/share/applications/haides.new ~/.local/share/applications/haides.desktop; rm -r "$T"

The entry takes its name only once it is whole: some menus read it the moment it appears, and one read half written can
take the desktop down with it.

**Already downloaded the AppImage?** Give a coding session this prompt, and it adds HAIDES to your applications:

    Add the HAIDES AppImage to the applications menu of this Linux machine: move the downloaded HAIDES-1.0.0-x86_64.AppImage into ~/Applications and make it executable; in a temporary folder, extract haides.desktop and usr/share/icons from it with --appimage-extract; copy the hicolor icons into ~/.local/share/icons; in ~/.local/share/applications write the entry as haides.new, with its Exec line set to the AppImage's full path, in quotes, followed by %U, and only then rename it to haides.desktop, so that no menu reads it half written; then remove the temporary folder.

## Check a file

Every file is listed with its checksum in the release's `SHA256SUMS`: `sha256sum -c SHA256SUMS --ignore-missing` on Linux, `shasum -a 256 <file>` on macOS, `Get-FileHash <file>` in PowerShell on Windows.

<details>
<summary>Notes on the rpm and the AppImage</summary>

- The rpm is not signed: dnf installs it from the file without a signature to check, so check the file against
  `SHA256SUMS` first.
- The AppImage needs FUSE 2 (`libfuse2`). It may refuse to start where unprivileged user namespaces are restricted
  (Ubuntu 24.04): use the .deb there.
- The AppImage's menu entry, to remove it with the AppImage: `~/.local/share/applications/haides.desktop` and
  `~/.local/share/icons/hicolor/*/apps/haides.png`.

</details>

## A newer version

HAIDES looks for a newer release once, when its window opens, and says it at the left of the quick commands, and once
on the message line; `docs/guide.md` says what a press on it does with each package. To put a newer version over the
old one by hand: on Windows start the new installer; on a Mac quit HAIDES, put the old one in the Trash and install
the new one as the first time; with a deb or an rpm install the new file as the first one.

## Let a coding session install it

Give a coding session this prompt:

    Install HAIDES on this machine: from https://github.com/Asynchronousx/HAIDES/releases/latest/download/ fetch SHA256SUMS and the file for this system (macOS on Apple silicon: the macos-arm64 .zip, fetched with curl and unpacked with ditto into /Applications; Windows x64: the -setup.exe; Ubuntu or Debian: the .deb; Fedora: the .rpm; any other Linux, such as Arch, openSUSE or Fedora Silverblue: the AppImage, with its entry in the applications menu), check it against its line in SHA256SUMS, install it, and tell me what to press if the system stops its first opening.

## The command in any terminal

The sessions HAIDES runs find its command `haides` on their own `PATH`. For the same command in any other terminal, link
it once, after HAIDES's first start, into a folder of your `PATH` (it answers while HAIDES runs):

    ln -s ~/.local/share/haides/bin/haides ~/.local/bin/haides                         # Linux
    ln -s ~/Library/Application\ Support/haides/bin/haides ~/.local/bin/haides         # macOS
