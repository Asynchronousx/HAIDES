'use strict';
/**
 * The page's own rules asked in Node, with no browser: a module of `ade/web/js` loads behind stand-ins for the
 * browser's names, and its pure functions answer. What the first host's page answers today for a key and for a line of
 * the terminal is kept in `tests/fixtures/linux-page.json`; this writes it again:
 *
 *     node shell/test/page_rig.js
 *
 * only in a change that means to change what this host does.
 */
const fs = require('node:fs');                                               // the file
const path = require('node:path');                                           // its place
const { pathToFileURL } = require('node:url');                               // a module's address

const ROOT = path.join(__dirname, '..', '..');                               // the repository
const GOLDEN = path.join(ROOT, 'tests', 'fixtures', 'linux-page.json');      // committed
const BROWSER = ['window', 'document', 'localStorage', 'sessionStorage', 'location', 'ResizeObserver', 'MutationObserver',
  'IntersectionObserver', 'requestAnimationFrame', 'getComputedStyle', 'HTMLElement', 'Element', 'Node', 'Image', 'Audio',
  'AudioContext', 'Notification', 'CSS', 'FontFace', 'KeyboardEvent', 'matchMedia', 'addEventListener'];  // what a module reads as it loads

/** Anything: every property of it, its call and its construction are itself again, and nothing is kept. */
const ANYTHING = new Proxy(function anything() {}, {
  get: (_target, name) => (name === Symbol.toPrimitive ? () => '' : name === 'then' ? undefined : ANYTHING),
  apply: () => ANYTHING, construct: () => ANYTHING, set: () => true, has: () => true,
});

const KEYS = ['n', 'N', 's', 'S', 'q', '0', '+', '=', '-', '_', '`', '~', '?', '/', ',', '@', '\u00e9', '\u00c9', '\u00df',
  '\u2248', ' ', 'Dead', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'Enter', 'Tab', 'Escape', 'Backspace', 'Delete', 'F11',
  'Shift', 'Control', 'Alt', 'Meta', 'OS', 'AltGraph', 'CapsLock', 'Process', 'Unidentified'];  // what an event may name
const HELD = [...Array(16).keys()].map((n) => ({                             // every combination of the four
  ctrlKey: !!(n & 1), altKey: !!(n & 2), shiftKey: !!(n & 4), metaKey: !!(n & 8) }));  // modifiers
const LINES = ['', 'two words, no path', 'see src/a.py:12:3 and (README.md), then `./b/c`', '/etc/hosts ~/x.md ../y',
  'https://example.com/a?b=c#d <http://x.y/>. mailto:x@example.com', 'C:\\Users\\made\\proj C:/a/b.py c:\\x\\y.txt',
  '\\\\host\\share \\\\host\\share\\a.txt //host/share', 'src\\Makefile Makefile a.txt:stream file://host/share/a',
  '\u25cf Update(books/invoice.py:12)', 'Read(src/a.py \u00b7 lines 1-40) a(b).py:3 src(old)/notes(v2) main() os.path(x)',
  '\u2502 M  src/\u00e9t\u00e9.py \u2502  +3 -1', '\t/tab/led\tpath  "quoted/one"', '/ // /c/a/b'];  // rows of a screen

/**
 * A module of the page, loaded behind the stand-ins (the ones this Node lacks).
 * @param {string} name its file in `ade/web/js`
 * @returns {Promise<object>} its exports
 */
function pageModule(name) {
  for (const word of BROWSER) if (!(word in globalThis)) globalThis[word] = ANYTHING;  // only what is missing
  return import(pathToFileURL(path.join(ROOT, 'ade', 'web', 'js', name)).href);  // an ES module, as the page loads it
}

/**
 * The page's answers: each key with every combination of modifiers (in `HELD`'s order), a dead key's two places, and
 * the candidates of each line.
 * @returns {Promise<{chords: Object<string, string[]>, candidates: Object<string, object[]>}>} as the file holds them
 */
async function answers() {
  const { chordOf } = await pageModule('keys.js');                           // a key's name in the key map
  const { candidates } = await pageModule('links.js');                       // the paths and addresses of a line
  const named = (event) => HELD.map((held) => chordOf({ ...event, ...held }));  // under each combination
  const chords = Object.fromEntries(KEYS.map((key) => [key, named({ key, code: key === 'Dead' ? 'Quote' : '' })]));
  chords['Dead, the backquote\'s key'] = named({ key: 'Dead', code: 'Backquote' });  // the other dead key
  return { chords, candidates: Object.fromEntries(LINES.map((line) => [line, candidates(line)])) };  // both rules
}

/** Write the file from the tree as it is, one key or line a line. */
async function main() {
  const now = await answers();                                               // asked
  const part = (held) => Object.entries(held).map(([k, v]) => `${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n');
  fs.writeFileSync(GOLDEN, `{"chords": {\n${part(now.chords)}\n},\n"candidates": {\n${part(now.candidates)}\n}}\n`);
  console.log(`wrote ${Object.keys(now.chords).length} keys, ${LINES.length} lines into ${path.basename(GOLDEN)}`);
}

module.exports = { GOLDEN, HELD, KEYS, LINES, answers, pageModule };         // read by the checks

if (require.main === module) main();                                         // run by itself: writes the file
