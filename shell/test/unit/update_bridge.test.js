'use strict';
// The update's bridge: the preload's two calls (run in a `vm` context with a stand-in `require`, as
// a sandboxed preload runs: `electron` alone) and `shell/update_bridge.js`, the main process's two handlers, on a faked
// `ipcMain` and a faked `updates`. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the scripts, read as text
const path = require('node:path');                                           // their places
const vm = require('node:vm');                                               // the preload, run apart
const bridge = require('../../update_bridge');                               // under test
const words = require('../../words');                                        // the refusal's words

const ROOT = path.join(__dirname, '..', '..');                               // the shell's folder
const ORIGIN = 'http://127.0.0.1:41234';                                     // the page's origin
const NAMES = ['CHECK_CHANNEL', 'INSTALL_CHANNEL', 'EVENT_CHANNEL'];          // written on both sides

/** The preload run as Electron's sandbox runs it, its `ipcRenderer` recording `invoke` and `on`. */
function preloaded() {
  const exposed = {};                                                        // what the page would see
  const invoked = [];                                                        // what reached the main process
  const heard = {};                                                          // channel → the preload's handler
  const electron = {
    contextBridge: { exposeInMainWorld: (name, api) => { exposed[name] = api; } },
    ipcRenderer: {
      invoke: (channel, ...args) => { invoked.push([channel, ...args]); return Promise.resolve({ state: 'off' }); },
      on: (channel, fn) => { heard[channel] = (heard[channel] || 0) + 1; heard.fn = fn; },
    },
  };
  const sandboxRequire = (name) => { if (name !== 'electron') throw new Error(`no ${name}`); return electron; };
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, 'preload.js'), 'utf8'), { require: sandboxRequire });
  return { exposed, invoked, heard };                                        // for the check
}

/** The two handlers installed over fakes; `asked` records what reached `updates`. */
function installed() {
  const handlers = {};                                                       // `ipcMain.handle`'s
  const asked = [];                                                          // the calls of `updates`
  const updates = {
    check: (listener, ...rest) => { asked.push(['check', rest.length]); updates.listener = listener; return Promise.resolve({ state: 'none' }); },
    install: (...rest) => { asked.push(['install', rest.length]); return Promise.resolve({ state: 'page', url: 'https://x.example.org/' }); },
  };
  bridge.install({ ipcMain: { handle: (channel, fn) => { handlers[channel] = fn; } }, origin: ORIGIN, updates });
  const sender = { sent: [], destroyed: false, isDestroyed() { return this.destroyed; }, send(channel, data) { this.sent.push([channel, data]); } };
  const call = (channel, frame = { url: `${ORIGIN}/secret/` }, ...args) => handlers[channel]({ senderFrame: frame, sender }, ...args);
  return { handlers, asked, updates, sender, call };                         // for the check
}

test('the preload exposes exactly thirteen calls and hears the event channel once, at the first check', async () => {
  // Catches: a fourteenth call (the page's reach into the shell grows), or a listener added at each check (they pile up).
  const { exposed, invoked, heard } = preloaded();                           // run
  assert.deepEqual(Object.keys(exposed.adeHost), ['chooseFolder', 'checkForUpdates', 'installUpdate', 'windowState',
    'toggleFullscreen', 'look', 'onWindow', 'filePath', 'onClosing', 'closing', 'onMenu', 'showItem',
    'openItem']);                                                            // the
                                                                             // folder's, the
                                                                             // update's two, the window's four, the
                                                                             // dropped file's, the two of a window that
                                                                             // asks first, the menu's, the shown and the opened file's
  assert.equal(heard[bridge.EVENT_CHANNEL], undefined);                      // nothing heard before a check
  await exposed.adeHost.checkForUpdates(() => {}, 'http://attacker.example/'); // an argument for the feed: dropped
  await exposed.adeHost.checkForUpdates(() => {});                           // again
  await exposed.adeHost.installUpdate('/tmp/evil.AppImage');                 // an argument: dropped
  assert.equal(heard[bridge.EVENT_CHANNEL], 1);                              // heard once
  assert.deepEqual(invoked, [[bridge.CHECK_CHANNEL], [bridge.CHECK_CHANNEL], [bridge.INSTALL_CHANNEL]]);  // no argument
});

test('the preload keeps ONE listener: a new check replaces it; a progress event reaches the latest, as a percent only', async () => {
  // Catches: progress shown by an older check's line, or an object of the main process handed to the page whole.
  const { exposed, heard } = preloaded();                                    // run
  const first = [];                                                          // the first check's
  const latest = [];                                                         // the second's
  await exposed.adeHost.checkForUpdates((e) => first.push(e));               // the first
  await exposed.adeHost.checkForUpdates((e) => latest.push(e));              // the latest
  heard.fn({ sender: 'the main process' }, { percent: 37, secret: 'x' });    // the main process sends
  const plain = JSON.parse(JSON.stringify([first, latest]));                // made in the preload's own context
  assert.deepEqual(plain, [[], [{ percent: 37 }]]);                          // the latest, the percent alone
});

test('each channel\'s name is the same in the preload and in update_bridge.js', () => {
  // Catches: the two halves drifting apart (the preload cannot share a module with the main process).
  const preload = fs.readFileSync(path.join(ROOT, 'preload.js'), 'utf8');    // the page's half
  const main = fs.readFileSync(path.join(ROOT, 'update_bridge.js'), 'utf8'); // the main process's
  for (const name of NAMES) {                                                // each channel
    const read = (text) => (new RegExp(`const ${name} = '([^']+)'`).exec(text) || [])[1];  // as both write it
    assert.ok(read(preload) && read(main), name);                            // in both
    assert.equal(read(preload), read(main), name);                           // the same
    assert.equal(read(main), bridge[name], name);                            // and the exported one
  }
});

test('both handlers ignore an argument and answer what updates answers', async () => {
  // Catches: the page steering the feed or the file (the feed is fixed in the read-only resources).
  const { call, asked } = installed();                                       // installed
  assert.deepEqual(await call(bridge.CHECK_CHANNEL, undefined, 'http://attacker.example/'), { state: 'none' });
  assert.deepEqual(await call(bridge.INSTALL_CHANNEL, undefined, '/tmp/evil.AppImage'), { state: 'page', url: 'https://x.example.org/' });
  assert.deepEqual(asked, [['check', 0], ['install', 0]]);                   // nothing passed on
});

test('a null frame and a sender of another origin are refused by both, with nothing asked', async () => {
  // Catches: a page of another origin (or a frame gone) asking the outside or replacing the app's file.
  const { call, asked } = installed();                                       // installed
  const refused = { state: 'error', error: words.UPDATE_REFUSED };           // the answer
  for (const channel of [bridge.CHECK_CHANNEL, bridge.INSTALL_CHANNEL]) {    // both
    assert.deepEqual(await call(channel, null), refused, channel);           // the frame is gone
    for (const url of ['https://other.example/', 'http://127.0.0.1:41235/', 'http://127.0.0.1:41234@x.example/']) {
      assert.deepEqual(await call(channel, { url }), refused, url);          // another origin
    }
  }
  assert.deepEqual(asked, []);                                               // nothing reached `updates`
});

test('progress goes to the page that asked, on the event channel, and never to a destroyed one', async () => {
  // Catches: a send to a page that is gone (Electron throws), or progress sent elsewhere.
  const { call, updates, sender } = installed();                             // installed
  await call(bridge.CHECK_CHANNEL);                                          // the page asks
  updates.listener({ percent: 5 });                                          // the install's progress
  sender.destroyed = true;                                                   // the page goes
  updates.listener({ percent: 6 });                                          // nothing sent, nothing thrown
  assert.deepEqual(sender.sent, [[bridge.EVENT_CHANNEL, { percent: 5 }]]);   // the one
});
