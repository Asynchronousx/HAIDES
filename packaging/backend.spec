# PyInstaller spec of the frozen backend, run inside the build image by
# `packaging/build.py backend` (`python3 -m PyInstaller --distpath /out/dist … /src/packaging/backend.spec`), and on
# another system by `packaging/native.py`, which adds `-- <icon file>` where the program has one of its own.
#
# The result is a FOLDER, `backend`, whose executable is `ade` (the contract with the shell: it starts
# `<resources>/backend/ade --shell`), the bundle's top folder `_internal` beside it. The row of `packaging/systems.py`
# for the system this runs on may name the executable otherwise, and may name files of an installed package that are
# never imported (no analysis finds them): they go to `<package>/` in the bundle. Inside: every module of `ade`,
# the helpers `ade.adapters.self_exec.HELPERS` names (each imported by name at run time, so no analysis finds them),
# and `ade/web` as data at `ade/web` under the top folder, where `ade/api/server.py` looks for the page
# (`Path(__file__).resolve().parent.parent / "web"`). The entry runs `ade.__main__:main`, as the console script does.
# `ade/clis`, the files that describe the coding CLIs, goes the same way (`ade/adapters/descriptions.py`).
# `product.json` and `pyproject.toml` are copied to the top folder, beside the package, where About and `ade about`
# read them (`ade/adapters/product_files.py`: the folder `ade` lies in).
# SPECPATH is set by PyInstaller: this file's folder.
import ast                                                                   # HELPERS, read without importing ade
import importlib.util                                                        # the table and the product, by their path
import sys                                                                   # the search path of the analysis; the icon
from pathlib import Path                                                     # the tree

from PyInstaller.utils.hooks import collect_submodules                      # every module of a package

ROOT = Path(SPECPATH).resolve().parent                                       # the repository's root (/src)
sys.path.insert(0, str(ROOT))                                                # `ade` found by collect_submodules


def by_path(name: str, *parts: str):
    """A script of the repository as a module, never through the search path: what lies there would be found by the
    analysis too."""
    spec = importlib.util.spec_from_file_location(name, ROOT.joinpath(*parts))  # where it is
    module = sys.modules[name] = importlib.util.module_from_spec(spec)       # registered: its dataclasses ask
    spec.loader.exec_module(module)                                          # its functions defined
    return module                                                            # used below


SYSTEM = by_path("haides_systems", "packaging", "systems.py").here()         # this system's row
PRODUCT = by_path("tools_product", "tools", "product.py")                    # the readers of the product's two files
VALUES = PRODUCT.read_product(ROOT / "product.json")                         # its name, its slug


def libraries() -> list[tuple[str, str]]:
    """Each file of a package that the row names, with its folder in the bundle; none on most systems."""
    place = lambda package: Path(importlib.util.find_spec(package).submodule_search_locations[0])  # found, never run
    return [(str(place(package) / file), package) for package, files in SYSTEM.libraries for file in files]


def told():
    """What the program says of itself where the system shows it (its process list, a file's properties), or None on a
    system whose programs carry no such words."""
    if not SYSTEM.own_name:                                                  # nothing to carry it
        return None                                                          # as it is
    from PyInstaller.utils.win32 import versioninfo as info                  # loads on that system alone
    version = PRODUCT.read_version(ROOT / "pyproject.toml")                  # `x.y.z`
    number = tuple(int(part) for part in f"{version}.0".split("."))          # the four numbers it asks for
    words = {"CompanyName": PRODUCT.maintainer_parts(VALUES["maintainer"])[0], "FileDescription": VALUES["name"],
             "FileVersion": version, "InternalName": VALUES["slug"], "LegalCopyright": VALUES["copyright"],
             "OriginalFilename": VALUES["slug"] + SYSTEM.ending, "ProductName": VALUES["name"], "ProductVersion": version}
    table = info.StringTable("040904B0", [info.StringStruct(name, text) for name, text in words.items()])  # English
    return info.VSVersionInfo(ffi=info.FixedFileInfo(filevers=number, prodvers=number),  # a program, released
                              kids=[info.StringFileInfo([table]), info.VarFileInfo([info.VarStruct("Translation", [1033, 1200])])])


def helper_modules() -> list[str]:
    """The modules of `HELPERS` in ade/adapters/self_exec.py, read from its source (a closed literal tuple)."""
    tree = ast.parse((ROOT / "ade" / "adapters" / "self_exec.py").read_text(encoding="utf-8"))  # never imported
    for node in tree.body:                                                   # the module's statements
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "HELPERS":  # `HELPERS: … = (…)`
            return [module for _name, module in ast.literal_eval(node.value)]  # (name, module) pairs
    raise SystemExit("backend.spec: HELPERS not found in ade/adapters/self_exec.py")  # the contract moved


analysis = Analysis(                                                         # what the bundle holds
    [str(ROOT / "packaging" / "entry" / "ade_backend.py")],                  # the entry: `ade.__main__:main`
    pathex=[str(ROOT)],                                                      # `ade` from the worktree
    binaries=libraries(),                                                    # what no analysis finds
    datas=[(str(ROOT / "ade" / "web"), "ade/web"), (str(ROOT / "ade" / "clis"), "ade/clis"),  # the page; the CLIs
           (str(ROOT / "product.json"), "."), (str(ROOT / "pyproject.toml"), ".")],  # the product's two, at `_internal`
    hiddenimports=sorted(set(collect_submodules("ade") + helper_modules())),  # every module; the helpers by name
    excludes=["tkinter"],                                                    # no window toolkit of Python's own
    noarchive=False,                                                         # pure modules in the archive
)
archive = PYZ(analysis.pure)                                                 # the pure modules
program = EXE(archive, analysis.scripts, [], exclude_binaries=True, name=SYSTEM.backend.format(slug=VALUES["slug"]),
              icon=sys.argv[1:2] or None, version=told(),                    # `ade`; elsewhere the row's name, and whose
              console=True, strip=False, upx=False)                          # a console program, nothing rewritten
COLLECT(program, analysis.binaries, analysis.datas, name="backend", strip=False, upx=False)  # the folder `backend`
