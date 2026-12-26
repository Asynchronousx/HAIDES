"""`model/markdown.parse`: what each form of a Markdown file becomes, written out as lines (`markdown_rig`). What the parser
does not know, and what may not be followed, must stay in the text as it was written."""
import pytest                                                                # one case a form

from ade.model.markdown import parse                                         # under test
from tests.fakes.scenes.file_pane import DOC, DOC_TEXT                       # a page with every form
from tests.unit.model.markdown_rig import drawn                              # `parse`, its answer as lines

PAGE = """\
h1 Writing a page #writing-a-page
p A page answers b(one question), in the words of the person who asks it. The i(order) of the pages is in \
{c(guide/pages.py)|file guide/pages.py}; the tone is in {the style page|file docs/style.md}.
h2 Before you start #before-you-start
ol 1
  - p Read the page as it is.
  - p Write down what a reader must be able to do.
  - p Then change the text.
    ul
      - p one change at a time
      - p the example first
ul
  [x] p the example runs
  [ ] p the links open
  [ ] p s(a glossary) (left out: nobody asked)
quote
  p A page that needs a second page to be understood is half a page. Join them.
h2 The example #the-example
code code.py
  def page(name: str) -> str:
      \"\"\"One page, as text.\"\"\"
      return (ROOT / f"{name}.md").read_text()  # as written
table left,left,right
  part | what it holds | length
  head | the question | 1
  body | the answer | 20
  end | what is next | 3
p {The window with a page open|picture docs/images/window.png}
rule
p More in {the public guide|web https://example.com/guide}. A tag such as <kbd>Esc</kbd> stays as it is written."""


def test_a_page_with_every_form_the_pane_draws():
    """The fake app's page, whole. Would catch: a form that is lost, one that swallows the next, a link read from the
    checkout instead of the file's folder."""
    assert drawn(DOC_TEXT, DOC) == PAGE.split("\n")                          # line by line


@pytest.mark.parametrize("text, want", [
    ("**a** *b* ***c*** ~~d~~ `e`", "p b(a) i(b) bi(c) s(d) c(e)"),          # each look
    ("**a *b* c** _d __e__ f_", "p b(a )bi(b)b( c) i(d )bi(e)i( f)"),        # one inside the other
    ("*_a_* **_b_** *a**b**c*", "p i(a) bi(b) i(a)bi(b)i(c)"),               # two signs side by side
    ("snake_case_name and __init__.py", "p snake_case_name and b(init).py"),  # an underline inside a word is one
    ("2 * 3 * 4, ~/folder, a ~ b, **", "p 2 * 3 * 4, ~/folder, a ~ b, **"),  # signs that mean nothing
    ("**never closed and *neither", "p **never closed and *neither"),        # left as written
    ("_a b* c_ *d* x ~~~e~~ ~f~", "p i(a b* c) i(d) x ~~~e~~ ~f~"),          # one that closes nothing; other numbers of `~`
    ("`` a ` b `` and `**not bold**`", "p c(a ` b) and c(**not bold**)"),    # nothing is read in code
    ("`never closed", "p `never closed"),                                    # nor lost
    (r"\*not\* \`code\` \\ \a", r"p *not* `code` \ \a"),                     # freed by a backslash
    ("a  \nb\\\nc\nd<br>e", "p a/b/c d/e"),                                  # three ways to end a line; a line's end is a space
    ("&lt;b&gt; &amp; &egrave; &#169; &nope; &#8238;", "p <b> & è © &nope; &#8238;"),  # by name; a hidden one is seen
])
def test_a_texts_looks(text, want):
    """Would catch: a sign that is lost, one that turns half a page bold, code whose signs are read."""
    assert drawn(text) == [want]                                             # one paragraph


@pytest.mark.parametrize("text, want", [
    ("# One\n###### Six ##\n####### Seven\n#Not", ["h1 One #one", "h6 Six #six", "p ####### Seven #Not"]),
    ("One\n===\nTwo\nlines\n---\n", ["h1 One #one", "h2 Two lines #two-lines"]),  # underlined
    ("# A b\n# A b\n# `c` & D!\n#", ["h1 A b #a-b", "h1 A b #a-b-1", "h1 c(c) & D! #c--d", "h1  #"]),  # as GitHub names them
    ("***\n* * *\n___\n--", ["rule", "rule", "rule", "p --"]),               # three at least
    ("a\n# b\nc\n\nd", ["p a", "h1 b #b", "p c", "p d"]),                    # a heading ends a paragraph
    ("---\ntitle: a\n---\nb", ["code code.yaml", "  title: a", "p b"]),      # a front matter is shown
    ("---\nno key\n---", ["rule", "h2 no key #no-key"]),                     # this is none
    ("\ufeff# a\r\nb\rc", ["h1 a #a", "p b c"]),                             # another system's line ends, a first mark
    ("", []),                                                                # an empty file
])
def test_headings_rules_and_what_starts_a_file(text, want):
    """Would catch: a year or a sign at a line's start read as a block, a front matter drawn as a heading, `\\r` drawn."""
    assert drawn(text) == want


def test_each_block_says_the_line_it_starts_on():
    """The file's own numbers, a front matter counted: the page goes to the same place in the text. Would catch: a
    number counted from the front matter's end, a blank line not counted, an inner block with one."""
    blocks = parse("---\na: b\n---\n\n# c\nd\n\n\n- e\n\n  f\n> g\n", "a.md")["blocks"]  # five blocks
    assert [block["line"] for block in blocks] == [1, 5, 6, 9, 12]           # from 1
    assert "line" not in blocks[3]["items"][0]["blocks"][0]                  # an item's is not one of the file's


@pytest.mark.parametrize("text, want", [
    ("- a\n- b\n+ c", ["ul", "  - p a", "  - p b", "ul", "  - p c"]),        # another sign, another list
    ("3. a\n4. b\n1) c", ["ol 3", "  - p a", "  - p b", "ol 1", "  - p c"]),  # its first number
    ("- a\n\n- b", ["ul loose", "  - p a", "  - p b"]),                      # apart
    ("- a\n\n  b\n- c", ["ul loose", "  - p a", "    p b", "  - p c"]),      # two paragraphs in one
    ("- a\ngoes on\n  - in\n- b", ["ul", "  - p a goes on", "    ul", "      - p in", "  - p b"]),  # without its spaces
    ("- a\n\nb", ["ul", "  - p a", "p b"]),                                  # out of it
    ("-\n- a", ["ul", "  - ", "  - p a"]),                                   # an empty one
    ("- [ ] a\n- [X] b\n- [x]\n- [y] c", ["ul", "  [ ] p a", "  [x] p b", "  - p [x]", "  - p [y] c"]),  # a box and words
    ("- ```sh\n  ls\n  ```\n-     x", ["ul", "  - code code.sh", "      ls", "  - code code", "      x"]),  # code in an item
    ("In\n1990. a year\n2. two", ["p In 1990. a year 2. two"]),              # no list in a paragraph's middle
    ("- - - a", ["ul", "  - ul", "      - ul", "          - p a"]),          # lists in one line
    ("> a\nb\n> > c\n\n> d", ["quote", "  p a b", "  quote", "    p c", "quote", "  p d"]),  # a quote in a quote
    ("> - a\n> - b\n\nc", ["quote", "  ul", "    - p a", "    - p b", "p c"]),  # a list in one
])
def test_lists_tasks_and_quotes(text, want):
    """Would catch: a list that ends at each line, a paragraph that joins it, a task's box left in its words."""
    assert drawn(text) == want


@pytest.mark.parametrize("text, want", [
    ("```python title=x\na\n\n  b\n```\nc", ["code code.py", "  a", "  ", "    b", "p c"]),  # its first word alone
    ("~~~\n```\n~~~", ["code code", "  ```"]),                               # the other sign inside
    ("````\n```\n````", ["code code", "  ```"]),                             # fewer of one inside
    ("```\nnever closed\n# a", ["code code", "  never closed", "  # a"]),    # to the end
    ("a\n```\nb\n```", ["p a", "code code", "  b"]),                         # ends a paragraph
    ("    a\n\n      b\n\nc", ["code code", "  a", "  ", "    b", "p c"]),   # four columns in
    ("a\n    b", ["p a b"]),                                                 # not in a paragraph's middle
    ("```a`b\n", ["p ```a`b"]),                                              # no fence
])
def test_code_as_it_is_written(text, want):
    """Would catch: a blank line of code lost, a comment in code read as a heading, an open fence that hides the rest."""
    assert drawn(text) == want


@pytest.mark.parametrize("text, want", [
    ("| a | b |\n|:-:|--:|\n| 1 | 2 |", ["table center,right", "  a | b", "  1 | 2"]),  # its sides
    ("a | b\n--|--\n1\nend\n\nafter", ["table ,", "  a | b", "  1 | ", "  end | ", "p after"]),  # fewer than the head
    ("a|b\n-|-\n1|2|3\n1|`x|y`|", ["table ,", "  a | b", "  1 | 2|3", "  1 | c(x|y)"]),  # more: nothing is hidden
    ("| a |\n|--|\n| x \\| `y \\| z` |", ["table ", "  a", "  x | c(y | z)"]),  # the sign itself, in code too
    ("words\n| a | b |\n|---|---|\n# c", ["p words", "table ,", "  a | b", "h1 c #c"]),  # between two others
    ("| a | b |\n|---|", ["p | a | b | |---|"]),                             # the rule has fewer cells: none
    ("|" * 42 + "\n" + "|-" * 41 + "|", ["p " + "|" * 42 + " " + "|-" * 41 + "|"]),  # too wide: none
])
def test_tables(text, want):
    """Would catch: a cell too many dropped, as GitHub does, a row without its last cells, a line of dashes that eats
    the line above."""
    assert drawn(text) == want


@pytest.mark.parametrize("text, want", [
    ("<div align=center>\n**a**\n</div>\n\n**b**", ["raw", "  <div align=center>", "  **a**", "  </div>", "p b(b)"]),
    ("<script>\n\nalert(1)\n</script>\nb", ["raw", "  <script>", "  ", "  alert(1)", "  </script>", "p b"]),  # to its end
    ("<!-- a\n\nb --> c\nd", ["raw", "  <!-- a", "  ", "  b --> c", "p d"]),  # a comment is seen
    ("a <b onclick=\"x()\">*b*</b> <!-- c --> d", ["p a <b onclick=\"x()\">i(b)</b> <!-- c --> d"]),  # inside a text
    ("<img src=x onerror=alert(1)>", ["raw", "  <img src=x onerror=alert(1)>"]),  # alone on its line
    ("a <b title=\"*x*\"> *y*", ["p a <b title=\"*x*\"> i(y)"]),             # no sign is read in a tag
    ("a <3 b < c > d", ["p a <3 b < c > d"]),                                # signs that are no tag
    ("[a]\n\n[a]: b.md 't'\n", ["p {a|file docs/b.md}", "raw", "  [a]: b.md 't'"]),  # and where a reference leads
])
def test_html_and_references_stay_text(text, want):
    """Never read and never hidden. Would catch: a tag that vanishes, a comment only an agent would read, a script's
    text drawn as a page."""
    assert drawn(text) == want
