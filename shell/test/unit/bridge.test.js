'use strict';
// The bridge: `shell/preload.js` (run here in a `vm` context with a stand-in `require`, as a sandboxed preload is: a
// classic script that can load `electron` alone) and `shell/folder.js` (the main process's handler, on a faked
// `dialog` and `ipcMain`). Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the two scripts, read as text
const path = require('node:path');                                           // their places
const vm = require('node:vm');                                               // the preload, run apart
const words = require('../../words');                                        // the dialog's words
const folder = require('../../folder');                                      // under test
const windowBridge = require('../../window_bridge');                         // the window's four channels

const ROOT = path.join(__dirname, '..', '..');                               // the shell's folder
const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const CHANNEL = /const CHANNEL = '([^']+)'/;                                 // how both write it
const THIRTEEN = ['chooseFolder', 'checkForUpdates', 'installUpdate', 'windowState', 'toggleFullscreen', 'look',
  'onWindow', 'filePath', 'onClosing', 'closing', 'onMenu', 'showItem', 'openItem'];  // the bridge's calls

/**
 * The preload run as Electron's sandbox runs it: `require` gives `electron` and nothing else; `proc`, when given, is
 * the sandbox's `process` (its `argv` carries the window's added argument), else there is none.
 */
function preloaded(proc) {
  const exposed = {};                                                        // what the page would see
  const invoked = [];                                                        // what reached the main process
  const heard = {};                                                          // channel → its listeners
  const electron = {                                                         // the three parts a preload uses
    webUtils: { getPathForFile: (file) => { if (!file || !file.place) throw new Error('not a File'); return file.place(); } },
    contextBridge: { exposeInMainWorld: (name, api) => { exposed[name] = api; } },
    ipcRenderer: { invoke: (channel, ...args) => { invoked.push([channel, ...args]); return Promise.resolve({ path: null }); },
      on: (channel, fn) => { (heard[channel] = heard[channel] || []).push(fn); } },
  };
  const required = [];                                                       // every module asked for
  const sandboxRequire = (name) => { required.push(name); if (name !== 'electron') throw new Error(`no ${name}`); return electron; };
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, 'preload.js'), 'utf8'), { require: sandboxRequire,
    ...(proc ? { process: proc } : {}) });                                   // a process, when given
  return { exposed, invoked, required, heard };                              // for the check
}

/** A handler installed over fakes; `open` holds the dialog's pending answer. */
function installed(showOpenDialog) {
  const handlers = {};                                                       // `ipcMain.handle`'s
  const asked = [];                                                          // every dialog opened
  const win = { name: 'the page window' };                                   // its parent
  const picker = folder.install({
    ipcMain: { handle: (channel, fn) => { handlers[channel] = fn; } },
    dialog: { showOpenDialog: (parent, options) => { asked.push([parent, options]); return showOpenDialog(); } },
    window: () => win, origin: ORIGIN, home: '/home/made',
  });
  const call = (start, frame = { url: `${ORIGIN}/secret/` }) => handlers[folder.CHANNEL]({ senderFrame: frame }, start);
  return { picker, call, asked, win, handlers };                             // for the check
}

test('the preload loads electron alone and exposes ONE object, adeHost, with thirteen calls (and no value with no argument)', () => {
  // Catches: a preload that requires another module (a sandboxed preload cannot: the bridge would be missing), or a
  // bridge named `shell` (the page's drawer), or a call more than the folder's, the update's two, the window's four, the
  // dropped file's, the two of a window that asks before it closes, the menu's and the shown file's.
  const { exposed, required } = preloaded();                                 // run, with no process at all
  assert.deepEqual(required, ['electron']);                                  // nothing else
  assert.deepEqual(Object.keys(exposed), ['adeHost']);                       // one object
  assert.deepEqual(Object.keys(exposed.adeHost), THIRTEEN);                    // thirteen calls, no `kept`
});

test('kept: the window\'s added argument through plain(), frozen; a bad mark dropped; none without a readable argument', () => {
  // Catches: the page's first paint drawn from another look than the launch page's, a field more than plain()'s
  // reaching the page, a look the page could change, or a bridge that throws (and so is missing) without the argument.
  const look = { ground: '#112233', accent: '#445566', dim: '#778899', bar: 40, path: '/home/made',
    mark: { x: 1, y: 2, size: 64, w: 800, h: 600, extra: 'x' } };           // a field more, and one in the mark
  const arg = (v) => `--ade-kept=${encodeURIComponent(JSON.stringify(v))}`;  // as window.js writes it
  const { exposed } = preloaded({ argv: ['/x/electron', '--type=renderer', arg(look), '--other'] });  // a renderer's
  assert.deepEqual(Object.keys(exposed.adeHost), [...THIRTEEN, 'kept']);       // the thirteen calls and one value
  const kept = exposed.adeHost.kept;                                         // as the page reads it
  assert.deepEqual(JSON.parse(JSON.stringify(kept)), { ground: '#112233', accent: '#445566', dim: '#778899', bar: 40,
    mark: { x: 1, y: 2, size: 64, w: 800, h: 600 } });                       // plain()'s five fields alone
  assert.ok(Object.isFrozen(kept) && Object.isFrozen(kept.mark));           // a value, never changed
  const bad = preloaded({ argv: [arg({ ...look, mark: 'nonsense' })] }).exposed.adeHost.kept;  // a mark that is no box
  assert.deepEqual(JSON.parse(JSON.stringify(bad)), { ground: '#112233', accent: '#445566', dim: '#778899', bar: 40 });
  for (const proc of [{ argv: [] }, {}, { argv: ['--ade-kept=%E0%A4%A'] }, { argv: ['--ade-kept={not json'] }]) {
    assert.deepEqual(Object.keys(preloaded(proc).exposed.adeHost), THIRTEEN, JSON.stringify(proc));  // none, never thrown
  }
});

test('kept: the moment the start screen\'s picture began, one number and nothing else of it', () => {
  // Catches: a page that cannot go on from the launch page's moment, or a field of the argument passed on unread.
  const arg = (scene) => `--ade-kept=${encodeURIComponent(JSON.stringify({ ground: '#112233', accent: '#445566', dim: '#778899', scene }))}`;
  const kept = (scene) => preloaded({ argv: [arg(scene)] }).exposed.adeHost.kept;  // as the page reads it
  assert.deepEqual(JSON.parse(JSON.stringify(kept({ began: 1765543212345, path: '/home/made' }).scene)), { began: 1765543212345 });
  assert.ok(Object.isFrozen(kept({ began: 5 }).scene));                      // a value, never changed
  for (const none of [undefined, null, {}, { began: 'x' }, { began: -1 }]) assert.equal('scene' in kept(none), false);
});

test('the window\'s four channels are named alike in the preload and in window_bridge.js', () => {
  // Catches: the two halves drifting apart (the preload cannot share a module with the main process).
  const both = ['preload.js', 'window_bridge.js'].map((f) => fs.readFileSync(path.join(ROOT, f), 'utf8'));
  for (const name of ['STATE_CHANNEL', 'TOGGLE_CHANNEL', 'LOOK_CHANNEL', 'WINDOW_CHANNEL']) {  // each channel
    const found = both.map((text) => new RegExp(`const ${name} = '([^']+)'`).exec(text));  // in each file
    assert.ok(found[0] && found[1], name);                                   // written in both
    assert.equal(found[0][1], found[1][1], name);                            // the same
    assert.equal(found[1][1], windowBridge[name], name);                     // and the exported one
  }
  assert.deepEqual([windowBridge.STATE_CHANNEL, windowBridge.TOGGLE_CHANNEL, windowBridge.LOOK_CHANNEL,
    windowBridge.WINDOW_CHANNEL], ['ade-host:window-state', 'ade-host:toggle-fullscreen', 'ade-host:look',
    'ade-host:window-event']);                                               // the names of the bridge's text
});

test('the window\'s calls: no argument of the page\'s for the state and the toggle; look sends seven', async () => {
  // Catches: the page's objects passed through (a getter, a prototype, a field more), or the toggle steered by the page.
  const { exposed, invoked } = preloaded();                                  // run
  await exposed.adeHost.windowState('anything');                             // an argument: dropped
  await exposed.adeHost.toggleFullscreen(true);                              // an argument: dropped
  await exposed.adeHost.look({ ground: '#112233', accent: '#445566', dim: '#778899', bar: 36,
    mark: { x: 1, y: 2, size: 64, extra: 'x' }, path: '/home/made' });       // a field more: dropped
  await exposed.adeHost.look({ ground: '#112233', accent: '#445566', dim: '#778899', bar: 36 });  // no mark
  await exposed.adeHost.look('not an object');                               // nothing usable
  await exposed.adeHost.look({ ground: '#112233', accent: '#445566', dim: '#778899', bar: 36, style: 'minimal',
    text: '#99aabb' });                                                      // the signs' style, the name's colour
  await exposed.adeHost.look({ ground: '#112233', accent: '#445566', dim: '#778899', bar: 36,
    mark: { x: 1, y: 2, size: 64, w: 1440, h: 868, extra: 'x' } });          // the viewport given: copied
  const sent = JSON.parse(JSON.stringify(invoked, (k, v) => (v === undefined ? null : v)));  // the vm's objects, plain
  assert.deepEqual(sent, [[windowBridge.STATE_CHANNEL], [windowBridge.TOGGLE_CHANNEL],
    [windowBridge.LOOK_CHANNEL, { ground: '#112233', accent: '#445566', dim: '#778899', bar: 36, mark: { x: 1, y: 2, size: 64 } }],
    [windowBridge.LOOK_CHANNEL, { ground: '#112233', accent: '#445566', dim: '#778899', bar: 36 }],
    [windowBridge.LOOK_CHANNEL, { ground: null, accent: null, dim: null, bar: null }],
    [windowBridge.LOOK_CHANNEL, { ground: '#112233', accent: '#445566', dim: '#778899', bar: 36, text: '#99aabb',
      style: 'minimal' }],
    [windowBridge.LOOK_CHANNEL, { ground: '#112233', accent: '#445566', dim: '#778899', bar: 36,
      mark: { x: 1, y: 2, size: 64, w: 1440, h: 868 } }]]);                  // each field absent; w, h only when given
  assert.equal('w' in invoked[2][1].mark || 'h' in invoked[2][1].mark, false);  // absent stays absent, never undefined
});

test('onWindow keeps ONE listener (a later call replaces it), hears its channel once, and hands a plain object', () => {
  // Catches: listeners piling up at each call, or the IPC event (and with it the renderer's ipc) handed to the page.
  const { exposed, heard } = preloaded();                                    // run
  const got = { one: [], two: [] };                                          // what each listener was given
  exposed.adeHost.onWindow((v) => got.one.push(v));                          // the first
  exposed.adeHost.onWindow((v) => got.two.push(v));                          // the second replaces it
  assert.equal(heard[windowBridge.WINDOW_CHANNEL].length, 1);                // heard once
  heard[windowBridge.WINDOW_CHANNEL][0]({ sender: 'the ipc' }, { frame: 'own', fullscreen: 1, extra: 'x' });  // a change
  assert.deepEqual(JSON.parse(JSON.stringify(got)), { one: [], two: [{ frame: 'own', fullscreen: true }] });  // the latest
  assert.deepEqual(Object.keys(got.two[0]), ['frame', 'fullscreen']);        // two plain fields, nothing of the event
});

test('onClosing: a wish that came before the page listened is told once it does, and once; closing sends one word', async () => {
  // Catches: a window that closes over somebody's work because it asked while its page was starting; the IPC event, or
  // anything but a word, handed over the bridge.
  const { exposed, heard, invoked } = preloaded();                           // run
  const told = [];                                                           // what the page's listener was given
  heard[windowBridge.CLOSING_CHANNEL][0]({ sender: 'the ipc' });             // before the page listens
  exposed.adeHost.onClosing((...given) => told.push(given.length));
  assert.deepEqual(told, [0]);                                               // at once, with nothing in it
  exposed.adeHost.onClosing((...given) => told.push(given.length));          // it listens again: nothing is wished now
  heard[windowBridge.CLOSING_CHANNEL][0]({ sender: 'the ipc' });
  assert.deepEqual([told, heard[windowBridge.CLOSING_CHANNEL].length], [[0, 0], 1]);
  await exposed.adeHost.closing('stay'); await exposed.adeHost.closing({ toString: () => 'go' });
  assert.deepEqual(JSON.parse(JSON.stringify(invoked)), [[windowBridge.ANSWER_CHANNEL, 'stay'], [windowBridge.ANSWER_CHANNEL, 'go']]);
});

test('filePath answers a dropped file\'s place at once, as text; "" for what is no file of the disk', () => {
  // Catches: a bridge that throws into the page's drop, an object handed to it, or a question sent to the main process.
  const { exposed, invoked } = preloaded();                                  // run
  const ask = exposed.adeHost.filePath;                                      // as the page calls it
  assert.equal(ask({ place: () => '/home/made/a plan.pdf' }), '/home/made/a plan.pdf');  // a dropped one
  assert.equal(ask({ place: () => '' }), '');                                // one the page made: on no disk
  for (const other of [undefined, null, 'a.png', {}, 7]) assert.equal(ask(other), '');  // no file: Electron throws
  assert.deepEqual(invoked, []);                                             // nothing left the page's sandbox
});

test('chooseFolder sends the start on the channel; a start that is not text is sent empty', async () => {
  // Catches: a bridge that passes the page's objects through, or sends on a channel the main process does not hear.
  const { exposed, invoked } = preloaded();                                  // run
  await exposed.adeHost.chooseFolder('/home/made/work');                     // asked
  await exposed.adeHost.chooseFolder({ toString: () => '/etc' });            // not text
  assert.deepEqual(invoked, [[folder.CHANNEL, '/home/made/work'], [folder.CHANNEL, '']]);
});

test('the channel\'s name is the same in the preload and in folder.js', () => {
  // Catches: the two halves drifting apart (the preload cannot share a module with the main process).
  const inPreload = CHANNEL.exec(fs.readFileSync(path.join(ROOT, 'preload.js'), 'utf8'));
  const inFolder = CHANNEL.exec(fs.readFileSync(path.join(ROOT, 'folder.js'), 'utf8'));
  assert.ok(inPreload && inFolder, 'both write `const CHANNEL = \'…\'`');    // found in both
  assert.equal(inPreload[1], inFolder[1]);                                   // the same
  assert.equal(inFolder[1], folder.CHANNEL);                                 // and the exported one
});

test('a chosen folder: the dialog, a child of the window, opened at the start, its folder answered', async () => {
  // Catches: a dialog with no parent (behind the window), opened elsewhere, or that may pick files.
  const { call, asked, win } = installed(async () => ({ canceled: false, filePaths: ['/home/made/work'] }));
  assert.deepEqual(await call('/home/made'), { path: '/home/made/work' });   // the folder
  assert.deepEqual(asked, [[win, { defaultPath: '/home/made', properties: ['openDirectory', 'createDirectory'] }]]);
});

test('a start that is empty or not absolute opens the dialog at the home', async () => {
  // Catches: `~/x` given to a dialog that does not read `~`, or a relative start read from the app's own folder.
  const { call, asked } = installed(async () => ({ canceled: true, filePaths: [] }));
  await call('');                                                            // empty
  await call('~/work');                                                      // not absolute
  assert.deepEqual(asked.map(([, o]) => o.defaultPath), ['/home/made', '/home/made']);
});

test('a cancel answers null', async () => {
  // Catches: a cancel said as a failure, or answered with a folder.
  const { call } = installed(async () => ({ canceled: true, filePaths: [] }));
  assert.deepEqual(await call('/home/made'), { path: null });                // nothing chosen
});

test('a second call while one is open answers the backend\'s «already open» words', async () => {
  // Catches: two dialogs at once.
  let release = null;                                                        // the first dialog, open
  const { call, asked } = installed(() => new Promise((done) => { release = done; }));
  const first = call('/home/made');                                          // open
  assert.deepEqual(await call('/home/made'), { error: words.FOLDER_OPEN });  // refused meanwhile
  release({ canceled: false, filePaths: ['/x'] });                           // the first answers
  assert.deepEqual(await first, { path: '/x' });                             // its folder
  assert.equal(asked.length, 1);                                             // one dialog only
});

test('a dialog that throws answers its «could not open» words', async () => {
  // Catches: an unhandled rejection in the main process, or a failure said as a cancel.
  const { call } = installed(async () => { throw new Error('no portal'); });
  assert.deepEqual(await call('/home/made'), { error: words.FOLDER_FAILED });  // said
  const again = installed(async () => ({ canceled: true, filePaths: [] }));  // and the next one opens
  assert.deepEqual(await again.call('/home/made'), { path: null });
});

test('a null sender frame and a sender of another origin are refused, with no dialog', async () => {
  // Catches: a page of another origin (or a frame gone) opening the person's folder dialog.
  const { call, asked } = installed(async () => ({ canceled: false, filePaths: ['/x'] }));
  assert.deepEqual(await call('/home/made', null), { error: words.FOLDER_REFUSED });  // the frame is gone
  for (const url of ['https://other.example/', `http://127.0.0.1:41235/`, `http://127.0.0.1:41234@x.example/`]) {
    assert.deepEqual(await call('/home/made', { url }), { error: words.FOLDER_REFUSED }, url);
  }
  assert.deepEqual(asked, []);                                               // no dialog
});

test('a quit while the dialog is open answers null', async () => {
  // Catches: a quit that waits for the person to close a dialog, or answers a folder nobody chose.
  const { call, picker } = installed(() => new Promise(() => {}));           // never closes by itself
  const pending = call('/home/made');                                        // open
  picker.cancel();                                                           // the app quits
  assert.deepEqual(await pending, { path: null });                           // answered
});
