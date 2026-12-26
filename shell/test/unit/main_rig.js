'use strict';
/**
 * The start of `shell/main.js` over fakes, shared by its checks: a faked Electron (`electron_fakes.js`), a faked spawn
 * and child (`fakes.js`), the app's folders under `/data/<slug>`, the window's kept file in a file system in memory,
 * and a primary display of the work area given. Nothing here starts Electron or a process.
 */
const { EventEmitter } = require('node:events');                             // what tells of a logout and of a signal
const fs = require('node:fs');                                               // the product's file, read by the check
const path = require('node:path');                                           // joined
const main = require('../../main');                                          // under test
const { FakeApp, FakeFiles, FakeSession, fakeScreen, fakeWindowClass } = require('./electron_fakes');  // Electron's
const { FakeChild, fakeSpawn, slashed } = require('./fakes');                // the child's; a path as the made-up disk writes it

const ROOT = path.join(__dirname, '..', '..', '..');                         // the repository
const PRODUCT = JSON.parse(fs.readFileSync(path.join(ROOT, 'product.json'), 'utf8'));  // its own file
const NAME = PRODUCT.name;                                                   // every sentence's
const GOOD = 'http://127.0.0.1:41234/one-time-code';                         // the backend's first address
const KEPT = '/data/haides/shell/window.json';                               // the window's kept file, in the fakes
const AREA = { width: 1920, height: 1080 };                                  // the display's work area by default
const text = (url) => decodeURIComponent(url).replace(/&#39;/g, '\'');     // a data: page, as read
const timers = { clearTimeout, setTimeout: (fn, ms) => setTimeout(fn, ms).unref() };  // a bound of a minute holds no check
const settle = async () => { for (let i = 0; i < 5; i += 1) await new Promise((d) => setImmediate(d)); };
const pages = (win) => win.webContents.loaded.filter((u) => !u.startsWith('data:'));  // the page's loads alone
const launched = (url) => url.startsWith('data:') && text(url).includes('<svg');  // the launch page (the mark)

/**
 * A start over fakes.
 * @param {object} [o] `env` the shell's environment; `lock` the single-instance lock's answer; `switches` the process's;
 *   `icon` whether the resources hold one; `host` the system's name (none: the first host); `kept` the kept file's
 *   content (an object, written as JSON; none: no file); `area` the display's work area; `packaged` a package, its
 *   resources the repository's root, which holds the product's file as they do; `clock` the timers (Node's own)
 * @returns {object} the fakes and the state, for the check
 */
function rig({ env = { ADE_SHELL_BACKEND: '["/made/up/backend","--scene","parent"]' }, lock = true, switches = [],
  icon = false, host, kept, area = AREA, packaged = false, clock = timers } = {}) {
  const calls = [];                                                          // every call, in order
  const app = new FakeApp({ calls, lock, switches, packaged });              // recorded
  const stderr = [];                                                         // what the shell wrote there
  const child = new FakeChild();                                             // the backend
  const spawn = fakeSpawn(child);                                            // recorded
  const paths = {                                                            // the real rule, its making recorded
    appFolders: (e, slug) => ({ app: `/data/${slug}`, shell: `/data/${slug}/shell` }),
    makeFolders: (folders) => calls.push(['makeFolders', folders.app, folders.shell]),
  };
  const recordedSpawn = (...args) => { calls.push(['spawn']); return spawn(...args); };
  const handlers = {};                                                       // `ipcMain.handle`'s
  const dialogs = [];                                                        // every folder dialog opened
  const defaultSession = new FakeSession(calls);                             // the page's session
  const request = defaultSession.setPermissionRequestHandler.bind(defaultSession);  // its own setter
  defaultSession.setPermissionRequestHandler = (fn) => { calls.push(['guardSession']); request(fn); };  // recorded
  const files = new FakeFiles(kept ? { [KEPT]: JSON.stringify(kept) } : {});  // the kept file, or none
  const Menu = { buildFromTemplate: (entries) => ({ entries }), setApplicationMenu: (m) => calls.push(['menu', m]) };
  const d = { app, BrowserWindow: fakeWindowClass(calls), Menu,
    ipcMain: { handle: (channel, fn) => { if (handlers[channel]) throw new Error(`${channel}: handled twice`); handlers[channel] = fn; } },
    dialog: { showOpenDialog: (parent, options) => { dialogs.push([parent, options]); return new Promise(() => {}); } },
    session: { defaultSession }, shell: { openExternal: () => Promise.resolve() },
    nativeImage: { createFromBuffer: (png) => ({ png }) },                   // a picture is its bytes
    env, resourcesPath: packaged ? ROOT : '/opt/x/resources', spawn: recordedSpawn, paths, stderr: { write: (t) => stderr.push(t) },
    exists: (p) => icon && slashed(p) === '/opt/x/resources/icon.png', host, files, timers: clock,
    powerMonitor: new EventEmitter(), signals: new EventEmitter(),           // the desktop's end; the process's signals
    screen: fakeScreen(area) };
  const s = main.start(d);                                                   // the start
  return { app, child, calls, d, s, spawn, windows: d.BrowserWindow.made, handlers, dialogs, stderr, files };
}

module.exports = { AREA, GOOD, KEPT, NAME, PRODUCT, launched, pages, rig, settle, text };  // read by main's checks
