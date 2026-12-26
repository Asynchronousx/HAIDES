#!/bin/sh
# The tag's entry, run on the CI runner: the release built as packaging/build.py's docstring says, the frozen
# backend's smoke, each package's smoke on a clean system of its kind, then a DRAFT release holding the packages, their
# checksums and the update feed's file `latest-linux.yml`, uploaded under that plain name (the name the installed
# copies ask for). The packages of the two other systems, built and used on their own machines (tools/ci_native.sh),
# are in the same draft, each system's with its own feed's file, all their checksums in the one `SHA256SUMS`: a release
# holds the three systems or it is not made. Nothing is published: a person reads the draft and publishes it.
#
#     tools/ci_release.sh          # GITHUB_REF_NAME: the tag; GITHUB_REPOSITORY and GH_TOKEN: set by the workflow
#
# What the other machines made is in packaging/out/others/packages-macos and …/packages-windows, as the workflow brings
# it: each folder holds its packages, their `SHA256SUMS` and its feed's file.
#
# Before anything is built, the repository the draft goes to must be the one product.json's `repository` names (the
# feed inside the packages points there; letter case aside): else the script stops. packaging/build.py refuses a
# release while product.json holds a placeholder (an empty repository among them) or a repository of another form;
# the script then stops at that line.
set -eu

cd "$(dirname -- "$0")/.."                                   # the checkout's root
tag=${GITHUB_REF_NAME:?the tag this release is built for}    # set by the workflow on a tag
target=${GITHUB_REPOSITORY:?the repository}                  # where the draft goes, `owner/name`
named=$(python3 tools/product.py repository)                 # `owner/name` of product.json's repository, or refused
lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }  # GitHub's names ignore letter case
if [ "$(lower "$named")" != "$(lower "$target")" ]; then     # the feed would point elsewhere than the draft
    echo "ci_release: the draft would go to $target, but product.json's feed names $named: stopped" >&2
    exit 1                                                   # nothing built
fi
others=$PWD/packaging/out/others                             # what the two other machines made
for feed in packages-macos/latest-mac.yml packages-windows/latest.yml; do  # by the names their installed copies ask for
    if [ ! -f "$others/$feed" ]; then                        # a system is missing, or was not built as a release
        echo "ci_release: packaging/out/others/$feed is missing: no draft made" >&2
        exit 1                                               # nothing built
    fi
    (cd "$others/${feed%/*}" && sha256sum --check --strict SHA256SUMS)  # every package as it was built there
done
python3 packaging/build.py all --release                     # the image, the frozen backend, the three packages
python3 packaging/smoke_backend.py                           # first: it makes the interpreter's copy the next uses
python3 packaging/smoke_packages.py deb-jammy deb-noble rpm-fedora appimage-fedora  # each package, as installed
cd packaging/out/packages                                    # the build's output: packages, and its own work files
if [ ! -f latest-linux.yml ]; then                           # the build left no feed file under the name asked
    echo "ci_release: packaging/out/packages/latest-linux.yml is missing: no draft made" >&2
    exit 1                                                   # never a release the installed copies cannot find
fi
for system in macos windows; do                              # beside the first system's own
    from=$others/packages-$system                            # one machine's
    while read -r _sum name; do                              # `<sha256>  <name>`, one package a line
        mv "$from/$name" .                                   # that package
    done < "$from/SHA256SUMS"
    cat "$from/SHA256SUMS" >> SHA256SUMS                     # its line in the one list
done
mv "$others/packages-macos/latest-mac.yml" "$others/packages-windows/latest.yml" .  # what their copies ask for
set -- SHA256SUMS                                            # the checksums file, then each file it names
while read -r _sum name; do                                  # `<sha256>  <name>`, one package a line
    set -- "$@" "$name"                                      # that package, and nothing the builder left beside it
done < SHA256SUMS
set -- "$@" latest-linux.yml latest-mac.yml latest.yml       # the feeds' files, by plain names (never `file#label`)
# A draft release of the tag that already exists, holding the packages, their checksums and the feeds' files
gh release create "$tag" --repo "$target" --draft --verify-tag --title "$tag" "$@"
