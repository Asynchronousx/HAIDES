"""The native build's scripts for the checks: they import each other by name from `packaging/`, as they do when one of
them is run, so that folder is on the search path while they load and not after. No check: the modules, once.
"""
import sys                                                                   # the search path
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PACKAGING = REPO / "packaging"                                               # where the scripts are

sys.path.insert(0, str(PACKAGING))                                           # as a script's own folder is
try:                                                                         # loaded once
    import icon_files                                                        # noqa: E402,F401  the icon's file
    import native                                                            # noqa: E402,F401  the entry
    import native_config                                                     # noqa: E402,F401  the builder's configuration
    import native_inspect                                                    # noqa: E402,F401  what the app must hold
    import native_tools                                                      # noqa: E402,F401  the tools
    import systems                                                           # noqa: E402,F401  the table
finally:                                                                     # whatever happened
    sys.path.remove(str(PACKAGING))                                          # the other checks' path is as it was
VALUES = {"name": "Orchard", "slug": "orchard", "appId": "dev.example.orchard", "version": "1.2.3",  # made up
          "homepage": "https://orchard.example.org", "maintainer": "Orchard team <team@orchard.example.org>",
          "repository": "", "copyright": "Copyright 2026 The Orchard team", "description": "An orchard.", "licence": "MIT"}
