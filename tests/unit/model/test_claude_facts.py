"""Claude Code's own facts have one home, `model/claude/`, and one path: no other module of the model hands them on, and
the row's names are one object wherever they are named. Would catch: a copy left behind, whose class an `except` or an
`isinstance` would miss; a second path that comes back and is written against again.
"""
import importlib                                                             # each module of the model
import pkgutil                                                               # their names

from ade import model                                                        # the package
from ade.model import row, session                                           # the row's home; what a row means

CLAUDES = "ade.model.claude"                                                 # the one home


def test_no_other_module_of_the_model_hands_on_what_is_claude_codes():
    """Every class and every function such a module gives is its own, or another neutral one's."""
    names = [m.name for m in pkgutil.iter_modules(model.__path__) if not m.ispkg]  # each module beside the packages
    neutral = [importlib.import_module(f"ade.model.{name}") for name in names]  # loaded
    handed = [f"{m.__name__}.{name}" for m in neutral for name, value in vars(m).items()  # what each one gives
              if str(getattr(value, "__module__", None) or getattr(value, "__name__", "")).startswith(CLAUDES)]
    assert len(neutral) > 40 and handed == []                                # every module looked at; none hands one on


def test_the_rows_names_are_the_same_objects_under_both_paths():
    """`model/session`, which says what a row means, names the row and the error of an entry that is none."""
    assert all(getattr(session, n) is getattr(row, n) for n in ("Row", "EntryShapeError", "STATES"))
