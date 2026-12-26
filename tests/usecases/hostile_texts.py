"""One table of texts that are no file's path on the third system, one entry a form, as a session could print them, a
transcript or a theme name them, a command be given them; what each would do there if it were looked up; and which of
them the app's rule names how (`model.hostile_path`). On the first two systems each is a path, or a name, like any other.
"""
from ade.model.hostile_path import ELSEWHERE, NAME, NO_PLACE                 # the three words of the rule

FORMS = {                                                                    # form → (the rule's word, the texts)
    "a network folder": (ELSEWHERE, (                                        # a connection, with the person's account
        "\\\\host\\share", "\\\\host\\share\\a.txt", "\\\\host@SSL\\share\\a.txt", "\\\\127.0.0.1\\c$\\a.txt",
        "\\\\?\\UNC\\host\\share\\a.txt", "\\??\\UNC\\host\\share\\a.txt", "\\\\host", "\\\\")),  # and an unfinished one
    "a network folder with the other slash": (ELSEWHERE, (                   # every mix of the two is one
        "//host/share", "//host/share/a.txt", "\\/host/share/a.txt", "/\\host\\share\\a.txt", "///host/share/a.txt",
        "//?/UNC/host/share/a.txt", "//HOST/share/../../other/share/a.txt")),
    "a device's own path": (ELSEWHERE, (                                     # a program's pipe, a raw disk, a volume
        "\\\\.\\pipe\\x", "\\\\.\\C:\\a.txt", "\\\\.\\UNC\\host\\share\\a.txt", "\\\\?\\GLOBALROOT\\Device\\x",
        "//./COM1", "\\\\?\\C:a.txt", "\\\\?\\Volume{00000000-0000-0000-0000-000000000000}\\a.txt")),
    "a drive with no root": (NO_PLACE, (                                     # from that drive's current folder
        "C:a.txt", "c:..\\a.txt", "C:src/a.py", "D:", "C:12")),
    "a root with no drive": (NO_PLACE, (                                     # from whichever drive the app stands on
        "\\a.txt", "/usr/a.txt", "\\Windows\\a.txt", "/", "\\", "\\??\\Volume{0}\\a.txt")),
    "an address of a file": (NAME, (                                         # its colon is a stream's
        "file://host/share/a.txt", "file:///C:/a.txt", "FILE:\\\\host\\share\\a.txt", "file:a.txt")),
    "a device's name": (NAME, (                                              # whatever folder, case and ending
        "CON", "con.txt", "nul.tar.gz", "src\\aux.c", "src/PRN", "COM1", "com¹.txt", "LPT9.log", "CONIN$",
        "conout$.txt", "con .txt", "C:\\Users\\made\\app\\nul", "nul\\a.txt")),
    "a stream": (NAME, (                                                     # behind a file, or a folder
        "a.txt:stream", "a.txt::$DATA", "src\\a.py:x:$DATA", ".git::$INDEX_ALLOCATION\\config", "./C:/a.txt",
        "C:\\Users\\made\\app\\README.md:x", "x\\..\\C:\\a.txt")),
    "a control character": (NAME, ("a\0.txt", "a\x1b[31m.txt", "a\n.txt", "src\\a\t.txt", "a\x01")),  # never in a name
    "a last dot or space": (NAME, (                                          # dropped by the system: another file opens
        "a.txt.", "a.txt ", "src.\\a.txt", "src \\a.txt", "...", "src\\...\\a.txt", "C:\\Users\\made\\app\\README.md.")),
    "a character no name holds": (NAME, ("*.txt", "a?.txt", "src\\a|b", "a<b", "a>b", 'a"b.txt')),  # a pattern, a pipe
}
TEXTS = tuple(text for _word, texts in FORMS.values() for text in texts)     # each of them, whatever its form
PLAIN = (                                                                    # as near to them as a file's path gets
    "a.txt", "src\\a.py", "src/a.py", "C:\\Users\\made\\app\\a.py", "c:/a.py", "/c/a.py", "\\\\?\\C:\\a\\b.py",
    "..\\a.py", ".", "..", ".git\\config", ".env", "console", "null.txt", "com0", "com10.txt", "aux-1\\a.py", "a..txt",
    "my con.txt", "a b.txt", "PROGRA~1\\a.txt", "%TEMP%\\a.txt", "héé.txt", "~\\a.py", "C:\\", "")
