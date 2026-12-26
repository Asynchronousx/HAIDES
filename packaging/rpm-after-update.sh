#!/bin/sh
# Run by rpm and dnf when everything else of an install or an update is done (`%posttrans`). At an update, and when the
# same version is installed once more, the older package's removal runs AFTER the newer one is in, and takes the command
# away that the newer one has just set. Here it is set again. Nothing is done where it is there; at a removal this never
# runs. The builder's own install script sets the same link (`after-install.tpl` of electron-builder).
command=/usr/bin/haides
program=/opt/HAIDES/haides
if [ -e "$command" ] || [ ! -x "$program" ]; then
    exit 0
fi
if type update-alternatives >/dev/null 2>&1; then
    update-alternatives --install "$command" haides "$program" 100 >/dev/null 2>&1 || ln -sf "$program" "$command"
else
    ln -sf "$program" "$command"
fi
