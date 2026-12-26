"""`packaging/backend.spec`: the frozen backend carries the page, the files that describe the coding CLIs, and the
product's two files (`product.json`, `pyproject.toml`) beside its package, at the bundle's top folder, so that About and
`ade about` read their copies there. The spec is read with `ast` (it is never run here: no packaging command runs in the tests).
"""
import ast                                                                   # the spec, parsed
from pathlib import Path                                                     # the repository

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root


def parts(node: ast.AST) -> "tuple[str, ...]":
    """`ROOT / "a" / "b"` as ("ROOT", "a", "b"); the names and strings of a chain of `/`."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):         # left / right
        return parts(node.left) + parts(node.right)                          # in order
    if isinstance(node, ast.Name):                                           # ROOT
        return (node.id,)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):       # a part of the path
        return (node.value,)
    raise AssertionError(f"not a path of ROOT: {ast.unparse(node)}")         # another form


def datas() -> "list[tuple[tuple[str, ...], str]]":
    """The `datas` of the spec's `Analysis(…)`, each as (the source's path parts, the place in the bundle)."""
    tree = ast.parse((REPO / "packaging" / "backend.spec").read_text(encoding="utf-8"))  # never run
    call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Analysis")
    listed = next(k.value for k in call.keywords if k.arg == "datas")        # the list literal
    out = []                                                                 # in the spec's order
    for item in listed.elts:                                                 # `(str(ROOT / …), "<place>")`
        source, place = item.elts                                            # the pair
        assert isinstance(source, ast.Call) and source.func.id == "str", ast.unparse(item)  # `str(…)` of a path
        out.append((parts(source.args[0]), place.value))                     # its parts, its place
    return out


def test_the_frozen_backend_carries_the_page_the_clis_and_the_two_product_files():
    """The page at `ade/web`, the CLIs' files at `ade/clis`, `product.json` and `pyproject.toml` at the bundle's top."""
    # Catches: a frozen app whose About can only say a file is missing, or that knows no CLI but Claude Code (the
    # copies left out of the bundle).
    assert datas() == [(("ROOT", "ade", "web"), "ade/web"), (("ROOT", "ade", "clis"), "ade/clis"),
                       (("ROOT", "product.json"), "."), (("ROOT", "pyproject.toml"), ".")]
