'use strict';
// What a line of the screen offers for a click (`ade/web/js/links.js`, `candidates`), asked in Node with no browser: in
// a tool's line the path between the brackets, never the word before them. The backend's own reading of the same texts
// is `tests/unit/model/test_paths.py`'s. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

/**
 * The candidates of a line, each one's columns checked against its text.
 * @param {string} line a row of the screen
 * @param {string|null} [on] the system the state names; null: none yet
 * @returns {Promise<string[]>} their texts, left to right
 */
async function offered(line, on = null) {
  (await pageModule('store.js')).setState(on && { host: on });               // as a push leaves it
  const found = (await pageModule('links.js')).candidates(line);             // the page's rule
  for (const { start, end, text } of found) assert.equal(line.slice(start, end), text, line);  // its own cells
  return found.map((c) => c.text);                                           // what a click would send
}

test('a tool\'s line offers the path between its brackets, its position kept', async () => {
  // Catches: `Update(books/invoice.py)` underlined whole, its word a part of the link, or sent whole to a backend
  // asked for a file of that name.
  const lines = { '\u25cf Update(books/invoice.py)': ['books/invoice.py'], '  Read(src/a.py:12:3)': ['src/a.py:12:3'],
    'Read(src/a.py \u00b7 lines 1-40)': ['src/a.py'], '(Write(notes/b.md)).': ['notes/b.md'],  // cut off; in a sentence
    '`read_file(src/a.py)`, then': ['src/a.py'], '\u00c9crire(\u00e9t\u00e9.py)': ['\u00e9t\u00e9.py'],  // any word
    'Fetch(https://example.com/a_(b)).': ['https://example.com/a_(b)'], 'Read(src/a(b).py)': ['src/a(b).py'] };
  for (const [line, texts] of Object.entries(lines)) assert.deepEqual(await offered(line), texts, line);  // each
});

test('a name with brackets of its own is offered whole', async () => {
  // Catches: a file really named `a(b).py` cut at its bracket, so that a click asks for another one.
  const lines = { 'a(b).py:3': ['a(b).py:3'], 'src/a(b).py': ['src/a(b).py'], 'src(old)/notes(v2)': ['src(old)/notes(v2)'],
    'app/(auth)/page.tsx': ['app/(auth)/page.tsx'], 'os.path(x)': ['os.path(x)'], '(README.md),': ['(README.md),'] };
  for (const [line, texts] of Object.entries(lines)) assert.deepEqual(await offered(line), texts, line);  // as printed
});

test('a word with nothing like a path between its brackets offers nothing', async () => {
  // Catches: every call in a line of code asked of the backend as the pointer passes.
  assert.deepEqual(await offered('main() foo(bar) Bash(ls) Read(Makefile)'), []);  // no slash, no extension
});

test('the same where a backslash stands between names', async () => {
  // Catches: the third system's tool lines left out, or a word with a backslash between brackets taken for a path on
  // the first two.
  const line = 'Update(books\\invoice) Read(C:\\made\\app\\a.py:12)';        // as a session prints them there
  assert.deepEqual(await offered(line, 'windows'), ['books\\invoice', 'C:\\made\\app\\a.py:12']);  // both
  for (const on of [null, 'macos']) assert.deepEqual(await offered(line, on), ['C:\\made\\app\\a.py:12'], on);  // one
});
