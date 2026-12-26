'use strict';
// The page's module for the system served (`ade/web/js/host.js`), asked in Node with no browser: which system a pushed
// state names, a path as that system writes it (the table the backend's copy reads too,
// `tests/fixtures/path_forms.json`), a listed path that stands alone, and what `js/links.js` takes for a path there.
// Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the shared table
const path = require('node:path');                                           // its place
const shell = require('../../host');                                         // the systems' names, as the shell has them
const { pageModule } = require('../page_rig');                               // a module of the page

const SHARED = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'path_forms.json'),
  'utf8'));                                                                  // the cases both copies read

/**
 * The page's module once a state was pushed.
 * @param {object|null} state the pushed state; null: none yet
 * @returns {Promise<object>} the exports of `js/host.js`
 */
async function served(state) {
  (await pageModule('store.js')).setState(state);                            // as a push leaves it
  return pageModule('host.js');                                              // read at each call
}

test('the system is the one the state names, and the first one until then', async () => {
  // Catches: a page that reads the machine it is drawn on, or one that fails before the first push.
  for (const state of [null, {}, { host: 'linux' }]) assert.equal((await served(state)).host(), 'linux');
  assert.equal((await served({ host: 'windows' })).host(), 'windows');       // named
  assert.equal((await served({ host: 'macos' })).host(), 'macos');           // named
});

test('the names are the shell\'s', async () => {
  // Catches: a system named one way in the window and another on the page, so that the page falls back to the first.
  const page = await served(null);                                           // its constants
  const names = Object.entries(shell).filter(([name, value]) => /^[A-Z]+$/.test(name) && typeof value === 'string');
  assert.ok(names.length >= 2);                                              // two at least
  for (const [name, value] of names) assert.equal(page[name], value, name);  // each, the same word
  assert.deepEqual([page.LINUX, page.MACOS, page.WINDOWS], ['linux', 'macos', 'windows']);  // the backend's
});

test('a path as each system writes it: the table the backend reads too', async () => {
  // Catches: the two copies of the turning apart: a path copied from Files that another program cannot open.
  for (const { host, inner, native } of SHARED.cases) {                      // each made-up path
    assert.equal((await served({ host })).native(inner), native, `${host} ${inner}`);  // the system served
    assert.equal((await served(null)).native(inner, host), native);          // or the one asked for
  }
  assert.ok(SHARED.cases.length >= 11);                                      // none dropped
});

test('what shows a person\'s files is called what the system calls it', async () => {
  // Catches: «Show in the file manager» on a Mac, where nothing is called that; or a program's name on the first
  // system, where it may be any of them.
  for (const [host, name] of [['macos', 'Finder'], ['windows', 'File Explorer'], ['linux', 'the file manager']]) {
    assert.equal((await served({ host })).fileManager(), name, host);        // as the menu's «Show in …» says it
  }
  assert.equal((await served(null)).fileManager(), 'the file manager');      // before the first push
});

test('a listed path that stands alone', async () => {
  // Catches: a file of another drive or machine listed as one of the checkout's, so that a press on it asks for a file
  // that is not there; or, on the first two, a name with a colon taken for a drive's.
  const alone = { linux: ['/etc/hosts', '//a/b'], macos: ['/etc/hosts'],     // from the one root
    windows: ['D:/other/a.py', '//files/people/a', '/usr/x'] };                // a drive, a machine, the current drive
  for (const [host, names] of Object.entries(alone)) {                       // each system
    const page = await served({ host });                                     // served
    for (const name of names) assert.equal(page.standsAlone(name), true, `${host} ${name}`);  // outside
    for (const name of ['src/a.py', 'a.py', '', 'ab:/c']) assert.equal(page.standsAlone(name), false, `${host} ${name}`);
  }
  assert.equal((await served(null)).standsAlone('C:/a.py'), false);          // a name with a colon, on the first
  assert.equal((await served({ host: 'macos' })).standsAlone('C:/a.py'), false);  // and on the second
});

test('a name after a backslash is a path where the backslash stands between names, and only there', async () => {
  // Catches: `src\Makefile`, printed by a session, that no click opens on the third system; or a word with a backslash
  // (a pattern, an escape) underlined on the first two.
  const { candidates } = await pageModule('links.js');                       // what a line offers
  const line = 'see src\\Makefile, C:\\made\\app and \\\\files\\people but not words';  // as a program prints it there
  const named = [['src\\Makefile,', 4], ['C:\\made\\app', 18], ['\\\\files\\people', 34]];  // each with its column
  await served({ host: 'windows' });                                         // the third system
  assert.deepEqual(candidates(line).map((c) => [c.text, c.start]), named);   // the backend decides what each one is
  for (const c of candidates(line)) assert.equal(line.slice(c.start, c.end), c.text);  // its own columns
  for (const state of [{ host: 'macos' }, null]) {                           // the first two
    await served(state);                                                     // served
    assert.deepEqual(candidates(line), []);                                  // no slash, no extension: no path
  }
});
