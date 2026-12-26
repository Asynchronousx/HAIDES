"""`adapters/own_command`: where the program is that a session is told to run."""
import sys                                                                   # the interpreter of this run

from ade.adapters.env import APP_NAME, Env                                   # the command's name
from ade.adapters.own_command import finds, own_command                      # under test
from ade.model.own_program import Program
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # whose shells


def test_the_one_beside_the_interpreter_then_the_one_on_the_path(tmp_path, monkeypatch):
    # Catches: the bare name, which on a computer with two HAIDES reaches the other one.
    for folder in ("beside", "path"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / APP_NAME).write_text("#!/bin/sh\n")
        (tmp_path / folder / APP_NAME).chmod(0o755)
    beside, path = tmp_path / "beside", tmp_path / "path"

    def said(names, interpreter, host=LINUX):
        monkeypatch.setattr(sys, "executable", str(interpreter / "python"))
        return tuple(own_command(Env({"HOME": str(tmp_path), "PATH": ":".join(map(str, names))}), host))
    assert said([path], beside) == (str(beside / APP_NAME), False) == said([], beside)
    assert said([tmp_path, path], tmp_path, WINDOWS) == (str(path / APP_NAME), True)
    assert said([], tmp_path) == (APP_NAME, False)                           # nobody knows of any


def has(folder, name=APP_NAME) -> str:
    """The folder, with a program of that name in it."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("#!/bin/sh\n"), (folder / name).chmod(0o755)
    return str(folder)


def test_whether_the_name_reaches_it_in_a_session(tmp_path):
    # Catches: `haides` said to a session whose shell has none, or has the other HAIDES of this computer; the whole path
    # in the first words of every session that HAIDES began itself.
    env = lambda *path: Env({"HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "data"), "PATH": ":".join(path)})
    ours, other = has(env().app_dirs().data / "bin"), has(tmp_path / "other")
    program = Program(f"{ours}/{APP_NAME}")
    (tmp_path / "link").mkdir(), (tmp_path / "link" / APP_NAME).symlink_to(program.path)
    link = str(tmp_path / "link")
    here, there = (lambda *path: finds(env(*path), program, LINUX, False)), (lambda *path: finds(env(*path), program, LINUX, True))
    assert here(ours, "/usr/bin") and here(ours, other) and not here(other, ours) and not here("/usr/bin") and not here()
    assert not there(ours, "/usr/bin") and there(ours, link) and not there(other, link) and not there()


def test_the_folder_of_the_program_itself_is_not_the_persons(tmp_path):
    # Catches: Windows, where the packaged program's own folder stands first on the `PATH` of HAIDES, and nowhere else.
    backend = has(tmp_path / "resources" / "backend", f"{APP_NAME}.exe")
    env, program = Env({"HOME": str(tmp_path), "PATH": f"{backend}:/usr/bin"}), Program(f"{backend}/{APP_NAME}.exe", True)
    assert finds(env, program, WINDOWS, False) and not finds(env, program, WINDOWS, True)


def test_on_a_mac_it_is_always_the_whole_path(tmp_path):
    # Catches: the bare name there before anybody saw that a session's shell keeps the `PATH`.
    env, program = Env({"HOME": str(tmp_path), "PATH": has(tmp_path / "bin")}), Program(f"{tmp_path}/bin/{APP_NAME}")
    assert finds(env, program, LINUX, False) and not any(finds(env, program, MACOS, one) for one in (False, True))
