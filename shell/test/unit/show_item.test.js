'use strict';
// `shell/show_item.js`: a file shown in its folder by the window's process, on a faked `ipcMain` and `shell`, and its
// channel's name in the preload. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the preload, read as text
const path = require('node:path');                                           // its place
const showItem = require('../../show_item');                                 // under test

const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const PAGE = { url: `${ORIGIN}/secret/` };                                   // its frame

/** A handler installed over fakes; `show` stands for `shell.showItemInFolder`. */
function installed(show = () => {}) {
  const handlers = {};                                                       // `ipcMain.handle`'s
  const shown = [];                                                          // what the file manager was asked for
  showItem.install({ ipcMain: { handle: (channel, fn) => { handlers[channel] = fn; } }, origin: ORIGIN,
    shell: { showItemInFolder: (place) => { shown.push(place); show(); } } });
  return { ask: (place, frame = PAGE) => handlers[showItem.CHANNEL]({ senderFrame: frame }, place), shown };
}

test('a path of this computer is shown once, as it is, and nothing is opened', () => {
  // Catches: a path changed on its way (a space, an `&`, another alphabet), or a second window for one click.
  const { ask, shown } = installed();                                        // run
  for (const place of ['C:\\Users\\made up\\a & b.md', 'd:/work/caffè.txt']) assert.equal(ask(place), true, place);
  assert.deepEqual(shown, ['C:\\Users\\made up\\a & b.md', 'd:/work/caffè.txt']);  // both, in order
});

test('what is no path of this computer is not asked for', () => {
  // Catches: a share, where the person would be signed in; a device; a path that is read from some folder; another
  // host's path, which its backend shows; an object handed on.
  const { ask, shown } = installed();                                        // run
  for (const place of ['\\\\server\\share\\a.md', '//server/share/a.md', '\\\\?\\C:\\a.md', '\\\\.\\pipe\\x', 'C:a.md', 'a.md',
    '..\\a.md', '/home/made/a.md', 'file:///C:/a.md', '', undefined, null, 7, { toString: () => 'C:\\a.md' }]) {
    assert.equal(ask(place), false, String(place));                          // refused
  }
  assert.deepEqual(shown, []);                                               // nobody was asked
});

test('only the page is answered, and a file manager that breaks is said', () => {
  // Catches: another origin's frame (or one that is gone) steering the desktop; an error that leaves the page waiting.
  const { ask, shown } = installed();                                        // run
  for (const frame of [null, { url: 'http://127.0.0.1:1/secret/' }, { url: 'https://example.com/' }]) {
    assert.equal(ask('C:\\a.md', frame), false);                             // not the page
  }
  assert.deepEqual(shown, []);                                               // nobody was asked
  assert.equal(installed(() => { throw new Error('made up'); }).ask('C:\\a.md'), false);  // the backend shows it then
});

test('the channel\'s name is the same in the preload', () => {
  // Catches: the two halves drifting apart (the preload cannot share a module with the main process).
  const text = fs.readFileSync(path.join(__dirname, '..', '..', 'preload.js'), 'utf8');  // as it is run
  assert.equal(/const SHOW_CHANNEL = '([^']+)'/.exec(text)[1], showItem.CHANNEL);  // the same
});
