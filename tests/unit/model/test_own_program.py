"""How a session runs `haides` (`ade/model/own_program.py`): the path in a command, asked of a real `sh`."""
import shlex                                                                 # how a shell of sh's kind reads a line
import subprocess                                                            # a real one

import pytest                                                                # each path

from ade.model.own_program import NAME, Program, command, place

MAC = "/Users/one/Library/Application Support/haides/bin/haides"             # as every Mac has it


@pytest.mark.parametrize("path", ["/opt/haides", MAC, "/home/o'neil/$HOME `x` \"y\"/haides", "/home/josé/haides"])
def test_a_shell_reads_the_whole_path_as_one_word(path):
    # Catches: `/Users/one/Library/Application: no such file or directory`, as a real Mac said on 25 December 2026.
    line = f"{command(Program(path))} lead"
    assert shlex.split(line) == [path, "lead"]
    said = subprocess.run(["/bin/sh", "-c", f"printf '%s\\n' {line}"], capture_output=True, check=True).stdout
    assert said.decode() == f"{path}\nlead\n"


def test_the_third_host_quotes_its_own_way():
    # Catches: single quotes, which its `cmd` takes for letters; quotation marks where nobody needs them.
    assert command(Program(r"C:\Users\one\AppData\Local\haides\bin\haides.exe", True)) == \
        "C:/Users/one/AppData/Local/haides/bin/haides.exe"
    assert command(Program(r"C:\Users\Jo Doe\haides.exe", True)) == '"C:/Users/Jo Doe/haides.exe"'
    assert command(Program(r"C:\Users\a&b\haides.exe", True)) == '"C:/Users/a&b/haides.exe"'


def test_a_shell_of_shs_kind_on_the_third_host_reads_the_path_whole():
    # Catches: `C:UsersoneAppData…haides.exe: command not found` in Git Bash, where Claude Code runs its commands there.
    path = r"C:\Users\one\AppData\haides.exe"
    line = f"printf '%s' {command(Program(path, True))}"
    assert subprocess.run(["/bin/sh", "-c", line], capture_output=True, check=True).stdout == b"C:/Users/one/AppData/haides.exe"
    assert place(Program(path, True)).endswith("it is the program C:/Users/one/AppData/haides.exe")


def test_in_words_the_path_stands_as_it_is():
    # Catches: a shell's sign in a sentence, which another shell would read otherwise; a place that nobody knows, told.
    assert place(Program(MAC)).endswith(f"it is the program {MAC}") and place(Program()) == ""
    assert command(Program()) == NAME
