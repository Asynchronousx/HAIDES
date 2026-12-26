'use strict';
// `shell/open_item.js`: a file opened by the window's process with the program that shows its kind, on a faked `ipcMain`
// and `shell` (nothing is ever opened here), its list beside the backend's, and its channel's name in the preload. Each
// test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the preload and the list, read as text
const path = require('node:path');                                           // their places
const openItem = require('../../open_item');                                 // under test

const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const PAGE = { url: `${ORIGIN}/secret/` };                                   // its frame
const RUNS = ('exe msi bat cmd ps1 vbs vbe js jse mjs wsf wsh scr com hta reg lnk url pif cpl jar jnlp app command workflow pkg '
  + 'dmg iso img desktop appimage deb rpm sh py pyw docm xlsm pptm doc xls ppt chm msc appref-ms application website '
  + 'library-ms search-ms scf inf gadget settingcontent-ms').split(' ');     // starts something, on one system or another

/** A handler installed over fakes; `open` stands for `shell.openPath`. */
function installed(open = () => '') {
  const handlers = {};                                                       // `ipcMain.handle`'s
  const asked = [];                                                          // what the system was asked to open
  openItem.install({ ipcMain: { handle: (channel, fn) => { handlers[channel] = fn; } }, origin: ORIGIN,
    shell: { openPath: async (place) => { asked.push(place); return open(); } } });
  return { ask: (place, frame = PAGE) => handlers[openItem.CHANNEL]({ senderFrame: frame }, place), asked };
}

test('a file of the list is opened once, by its path as it is', async () => {
  // Catches: a path changed on its way (a space, an `&`, another alphabet, a dot at the front), an ending in capitals
  // refused, two programs for one press.
  const { ask, asked } = installed();                                        // run
  const places = ['C:\\Users\\made up\\a & b.mp4', 'd:/work/caffè.PDF', 'C:\\w\\.hidden\\a.tar.gz', 'C:\\film.webm',
    `C:\\w\\${'x'.repeat(300)}.pdf`, 'C:\\w\\-rf.zip', "C:\\w\\it's %TEMP% ^&.docx"];  // odd names, all of them files
  for (const place of places) assert.equal(await ask(place), true, place);   // each
  assert.deepEqual(asked, places);                                           // in order, unchanged
});

test('nothing that runs is ever handed on, whatever its name looks like', async () => {
  // Catches: a program started by a press: by its own ending, in capitals, behind a film's name, with the dot, the space
  // or the stream that the system drops from a name, or with no ending at all.
  const { ask, asked } = installed();                                        // run
  for (const ending of RUNS) {                                               // each
    for (const name of [`a.${ending}`, `A.${ending.toUpperCase()}`, `film.mp4.${ending}`, `film.${ending}.`, `film.${ending} `,
      `film.${ending}:a.mp4`, `film.${ending}::$DATA`, `film.mp4\u202e.${ending}`, `film.mp4\n.${ending}`]) {
      assert.equal(await ask(`C:\\w\\${name}`), false, JSON.stringify(name));  // refused
    }
  }
  for (const name of ['a', 'mp4', 'a.', 'a.mp4.', 'a.mp4 ', 'a.mp4\n', 'a\n.mp4', 'a.mp4:b', 'a.mp4/', 'a.mp4\\', 'a.exe\0.mp4',
    '..\\', 'a.mp4"', '..\\..\\a.exe', 'a."mp4']) assert.equal(await ask(`C:\\w\\${name}`), false, JSON.stringify(name));
  assert.deepEqual(asked, []);                                               // the system was never asked
});

test('what is no path of this computer is not opened', async () => {
  // Catches: a share, where the person would be signed in; a device; a path read from some folder; another host's path,
  // which its backend opens; an address; an object handed on.
  const { ask, asked } = installed();                                        // run
  for (const place of ['\\\\server\\share\\a.pdf', '//server/share/a.pdf', '\\\\?\\C:\\a.pdf', '\\\\.\\pipe\\a.pdf', 'C:a.pdf',
    'a.pdf', '..\\a.pdf', '/home/made/a.pdf', 'file:///C:/a.pdf', 'https://example.com/a.pdf', '', undefined, null, 7,
    { toString: () => 'C:\\a.pdf' }]) assert.equal(await ask(place), false, String(place));  // refused
  assert.deepEqual(asked, []);                                               // nobody was asked
});

test('only the page is answered, and what the system refuses is said', async () => {
  // Catches: another origin's frame (or one that is gone) opening files; a refusal told as done, a page left waiting.
  const { ask, asked } = installed();                                        // run
  for (const frame of [null, { url: 'http://127.0.0.1:1/secret/' }, { url: 'about:srcdoc' }, { url: 'https://example.com/' }]) {
    assert.equal(await ask('C:\\a.pdf', frame), false);                      // not the page
  }
  assert.deepEqual(asked, []);                                               // nobody was asked
  assert.equal(await installed(() => 'No application is associated').ask('C:\\a.pdf'), false);  // its words: not opened
  assert.equal(await installed(() => { throw new Error('made up'); }).ask('C:\\a.pdf'), false);  // broken: likewise
});

test('the list is the backend\'s, and nothing in it runs', () => {
  // Catches: the two lists drifting apart, an ending added to one that starts a program.
  const told = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'opened-outside.json'), 'utf8'));
  assert.deepEqual([...openItem.ENDINGS].sort(), told.sort());               // one for one (the backend's own test too)
  assert.deepEqual(RUNS.filter((ending) => openItem.ENDINGS.has(ending)), []);  // none
});

test('the channel\'s name is the same in the preload', () => {
  // Catches: the two halves drifting apart (the preload cannot share a module with the main process).
  const text = fs.readFileSync(path.join(__dirname, '..', '..', 'preload.js'), 'utf8');  // as it is run
  assert.equal(/const OPEN_CHANNEL = '([^']+)'/.exec(text)[1], openItem.CHANNEL);  // the same
});
