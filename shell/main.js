'use strict';
/**
 * The window's life, in this order (proven by a check on a faked `app`):
 *  1. the app's folders (`paths.js`), made 0o700 where missing;
 *  2. Electron's own folders (`userData`, `sessionData`, the logs, the crash dumps) set to `<data>/<slug>/shell`;
 *  3. the single-instance lock (Electron keeps it in `userData`: asked before step 2, its files would land in
 *     `~/.config/<name>`, the backend's own config folder); a second launch quits there, having started nothing;
 *  4. everything else: every session Electron makes gets no spellchecker language (`guard.quietSession`: no dictionary
 *     is downloaded); the window's kept state read (`window_state.js`) and its frame chosen (`frame.js`); the backend
 *     started (`backend.js`), packaged in the app's own data folder; once Electron is ready, the application's menu
 *     (`menu.js`: none but on the second host, so that every key reaches the terminal), the session refusing every
 *     permission, and the ONE window (`window.js`), made at once, before the backend's address, at the kept size and
 *     ground, shown on the launch page (`launch.js`), its state kept from then on (`window_keep.js`); with the
 *     backend's first address, the session guarded for that origin (`guard.js`), the bridge's handlers for it
 *     (`folder.js`, the update's two, `update_bridge.js` over `updates.js`; the page's half is `preload.js`), then the
 *     address loaded in the same window. Nothing loads the updater here: `updates.js` loads it at the page's first
 *     check, and only where the build wrote a feed. The window is made early only when the start is neither failing nor
 *     ending: a second launch, the sandbox refusal and a missing command get none.
 *
 * A second launch focuses the window; with no window yet it brings the message forward when one is up, else nothing.
 * Before a person's own closing ends somebody's work the page asks them (`closing.js`): the window's `close` on the first
 * and the third host, «Quit» on the second, where a closed window is made again for it. A logout, a shutdown or a signal
 * asks nothing and ends in order.
 * How many sessions wait for the person stands on the app's icon (`badge.js`), as the backend says it.
 * Closing the window ends the backend, then the app (code 0); on the second host (`d.host`) both stay, and `activate`,
 * a second launch or a later address make the window again on a fresh address (`bringBack`). An end of the backend
 * the shell did not ask for, a missing command, or a page that cannot be loaded again: the window goes, the plain
 * message (`message.js`, once ready), then a non-zero exit; before the first address, with the window up, the words
 * are said on the launch page instead and closing that window is the end. The window's state is written whenever the
 * app ends (`window_keep.js`'s going: an exit skips the window's own `close`). Started with the browser's sandbox switched off (`sandbox.js`), it starts no backend
 * and loads no page: the message (on standard error too), code 1. There is no client dispatch before step 1: the client for other sessions (`cli.js`)
 * is not built (probed: the app's executable cannot serve a command with no display).
 *
 * Run inside Electron's main process, this module starts by itself; required by a Node check, it only exports `start`.
 */
const path = require('node:path');                                           // the bridge's script
const apart = require('./apart');                                            // the windows of single sessions
const badge = require('./badge');                                            // the number on the app's icon
const { Backend, BOUNDS, command } = require('./backend');                   // the child
const closing = require('./closing');                                        // the question before a person's closing
const { drawsCovered } = require('./covered');                               // a window behind others, on the third host
const folder = require('./folder');                                          // the bridge's main-process half
const frame = require('./frame');                                            // own or the system's
const guard = require('./guard');                                            // what the page may do
const { MACOS, WINDOWS, host } = require('./host');                          // the system's name, read once in live()
const launch = require('./launch');                                          // the launch page
const menu = require('./menu');                                              // the application's menu, or none
const message = require('./message');                                        // the plain message
const paths = require('./paths');                                            // the app's folders
const { readProduct } = require('./product');                                // the product's name and slug
const { sandboxOff } = require('./sandbox');                                 // started unsandboxed, or not
const showItem = require('./show_item');                                     // a file in its folder, on the third host
const openItem = require('./open_item');                                     // one opened by its program, there too
const { createWindow, reloader } = require('./window');                      // the page's window
const updateBridge = require('./update_bridge');                             // the update's two handlers
const updates = require('./updates');                                        // the update check and its install
const windowBridge = require('./window_bridge');                             // the window's calls
const words = require('./words');                                            // every sentence
const windowKeep = require('./window_keep');                                 // what the window's events keep
const windowState = require('./window_state');                               // the window as it was left

const ELECTRON_PATHS = ['userData', 'sessionData', 'logs', 'crashDumps'];    // all of Electron's own files
const FAILED = 1;                                                            // the exit code of every early end
const SIGNALS = ['SIGTERM', 'SIGINT', 'SIGHUP'];                             // how a program is asked to end

/**
 * Start the app.
 * @param {object} d Electron's parts and the process's facts (a check gives fakes): `app`, `BrowserWindow`, `Menu`,
 *   `session`, `shell`, `ipcMain`, `dialog`, `nativeImage` (the third host's), `env`,
 *   `resourcesPath`, and optionally `spawn`, `paths`, `stderr`,
 *   `execPath` (the update's package rule; this process's when left out), `host` (`host.js`; none: the first),
 *   `screen` (the display's work area, read once ready), `files` (the kept file's) and `timers` (its, the backend's and
 *   the question's; Node's own); on the second host `powerMonitor` and `signals` (the process)
 * @returns {?object} the app's state, or null for a second launch
 */
function start(d) {
  const folderRule = d.paths || paths;                                       // the app's folders' rule
  const product = readProduct({ packaged: d.app.isPackaged, resourcesPath: d.resourcesPath });  // name and slug
  const folders = folderRule.appFolders(d.env, product.slug, undefined, d.host);  // `<data>/<slug>` and its `shell`
  folderRule.makeFolders(folders);                                           // 1. made where missing
  for (const name of ELECTRON_PATHS) d.app.setPath(name, folders.shell);    // 2. Electron's files, all there
  if (!d.app.requestSingleInstanceLock()) {                                  // 3. another launch holds it
    d.app.quit();                                                            // it was focused; nothing started here
    return null;                                                             // the second launch ends
  }
  const s = { d, product, win: null, backend: null, picker: null, quitting: false, failing: false, lost: null,  // 4.
    leaving: false,                                                          // the desktop ends, the second host's
    origin: null, making: null };                                           // every window's origin; a window coming
  s.closing = closing.create({ losing: () => Boolean(s.backend) && s.backend.losing(), ask: () => put(s),
    timers: d.timers });                                                     // asked before work is ended
  s.apart = windowsOf(s);                                                    // none yet
  s.badge = badge.create({ app: d.app, host: d.host, nativeImage: d.nativeImage, window: () => s.win });  // who waits
  d.app.on('session-created', (made) => guard.quietSession(made));          // before ready: no dictionary download
  d.app.on('second-instance', () => secondLaunch(s));                        // a launch while this one runs
  d.app.on('window-all-closed', () => { if (d.host !== MACOS) quit(s); });  // the window closed: the app ends (the first host)
  if (d.host === MACOS) staysRunning(s);                                     // the second host: no window, still running
  d.app.on('before-quit', (event) => beforeQuit(s, event));                  // the backend first
  if (d.host === WINDOWS) third(d.app, product);                             // what is said to the third host alone
  const press = (word) => chosen(s, word);                                   // an entry of the app's own in the menu
  d.app.whenReady().then(() => menu.install(d.Menu, d.host, product.name, press));  // none, or the second host's
  if (sandboxOff(d.app.commandLine)) return refuse(s, words.noSandbox(product.name, d.host));  // never run unsandboxed
  const { argv } = command({ packaged: d.app.isPackaged, resourcesPath: d.resourcesPath, env: d.env, host: d.host,
    slug: product.slug });                                                   // from source, the variable's words
  if (!argv) { fail(s, words.noCommand(product.name)); return s; }           // nothing started: said
  Object.assign(s, { folder: folders.shell, kept: windowState.read(folders.shell, d.files),
    frame: frame.chosen(d.env, d.app.commandLine) });                        // the window as it was left; its frame
  s.made = d.app.whenReady().then(() => early(s));                           // the window, once ready
  s.made.catch(() => fail(s, words.noWindow(product.name)));                 // a making that throws: said
  const cwd = d.app.isPackaged ? folders.app : undefined;                    // made at step 1: no folder of a stranger's
  s.backend = new Backend({ argv, env: d.env, cwd, spawn: d.spawn, timers: d.timers, say: () => {},  // nothing logged
    onFirst: (url, origin) => opened(s, url, origin).catch(() => fail(s, words.noWindow(product.name))),  // the load
    onApart: (list) => { if (!s.quitting) s.apart.tell(list); },             // opened, named, closed
    onRaise: (id) => { if (id) s.apart.raise(id); else show(s); },           // one of them, or the main one
    onNeedYou: (n) => s.badge.tell(n),                                       // on the icon, with the window closed too
    onShow: () => show(s), onEnd: (end) => { if (!s.closing.lost()) ended(s, end); } });  // a later address; an end,
                                                                             // said unless it was to end anyway
  s.backend.start();                                                         // spawned
  return s;                                                                  // for the checks
}

/** @param {object} app Electron's @param {object} product its names: what the third host is told before any window */
function third(app, product) {
  app.setAppUserModelId(product.appId);                                      // the installed shortcut's own id: one app
  drawsCovered(app.commandLine);                                             // no window stays empty
}

/**
 * Refuse to run, before any backend: the words on standard error (read with no display), then the message, code 1.
 * @param {object} s the app's state
 * @param {string} text the message
 * @returns {object} the state
 */
function refuse(s, text) {
  (s.d.stderr || process.stderr).write(`${text}\n`);                         // for a run with no display
  fail(s, text);                                                             // the message, then the end
  return s;                                                                  // for the checks
}

/**
 * Once Electron is ready, the start neither failing nor ending: the session refusing every permission, then the ONE
 * window on the launch page.
 * @param {object} s the app's state
 * @returns {?object} the window, or null when none is made
 */
function early(s) {
  if (s.failing || s.quitting) return null;                                  // ended before ready: the message's
  guard.guardSession(s.d.session.defaultSession, null);                      // nothing granted before the address
  return makeWindow(s);                                                      // on the launch page
}

/**
 * The backend's first address: the window awaited (made at ready), what is set up once (the session guarded for the
 * origin, the bridge's handlers), then the address loaded in the window.
 * @param {object} s the app's state
 * @param {string} url the first address (checked by the backend's module)
 * @param {string} origin its origin
 */
async function opened(s, url, origin) {
  const d = s.d;                                                             // Electron's parts
  const win = await s.made;                                                  // made at ready; a making that threw: said
  if (s.quitting || !win) return;                                            // ended meanwhile
  guard.guardSession(d.session.defaultSession, origin);                      // permissions and devices, this origin
  s.origin = origin;                                                         // every window's
  s.picker = folder.install({ ipcMain: d.ipcMain, dialog: d.dialog, window: () => s.win, origin,
    home: paths.homeOf(d.env, undefined, d.host) });                         // `adeHost.chooseFolder`, for this origin
  s.updates = updates.create({ app: d.app, resourcesPath: d.resourcesPath, env: d.env, execPath: d.execPath,
    homepage: s.product.homepage, repository: s.product.repository,          // the release's page, from these two
    openExternal: (u) => d.shell.openExternal(u) });                         // no relaunch, no quit
  updateBridge.install({ ipcMain: d.ipcMain, origin, updates: s.updates });  // `checkForUpdates`, `installUpdate`
  showItem.install({ ipcMain: d.ipcMain, origin, shell: d.shell });          // `showItem`: a file in its folder
  openItem.install({ ipcMain: d.ipcMain, origin, shell: d.shell });          // `openItem`: one that is only shown
  const its = (contents) => s.apart.of(contents);                            // a session's own window, if its page asks
  windowBridge.install({ ipcMain: d.ipcMain, origin, frame: s.frame, host: d.host,  // the overlay's repaint too
    window: (contents) => (its(contents) ? its(contents).win : s.win),
    keeper: (contents) => (its(contents) ? apart.keeper(its(contents)) : s.keep),
    heard: (word, contents) => (its(contents) ? its(contents).asking : s.closing).heard(word) });  // that window's
  load(s, url);                                                              // the first address, in the window
}

/** @param {object} s the app's state: the ONE window made, shown on the launch page, kept @returns {object} it */
function makeWindow(s) {
  const d = s.d;                                                             // Electron's parts
  s.lost = reloader({ ask: () => s.backend.ask(), load: (fresh) => load(s, fresh),
    giveUp: (tries) => fail(s, words.pageLost(s.product.name, tries)) });    // three tries, then the message
  const kept = s.keep ? s.keep.state() : s.kept;                             // the last window's, or the file's
  const now = Date.now(), alone = kept.style === 'minimal';                  // the mark and the name, no picture
  const art = alone ? null : launch.pictures({ packaged: d.app.isPackaged, resourcesPath: d.resourcesPath });
  const scene = art && kept.ground ? { began: now } : undefined;             // one moment for the launch page and the page
  s.win = createWindow({ BrowserWindow: d.BrowserWindow, title: s.product.name, preload: path.join(__dirname, 'preload.js'),
    origin: () => s.origin, openExternal: (u) => d.shell.openExternal(u), isQuitting: () => s.quitting,
    onLost: () => { if (!s.closing.lost()) s.lost.lost(); },                 // it closes, or is loaded again
    onLoaded: () => { s.shown = true; s.lost.loaded(); s.closing.loaded(); }, icon: iconOf(d),
    kept: { ...kept, ...windowState.sized(kept, workArea(d)), scene }, frame: s.frame, host: d.host });  // the ONE window
  s.badge.made(s.win);                                                       // its button in the taskbar
  hearClose(s);                                                              // before what a close writes
  s.keep = windowKeep.keep({ win: s.win, folder: s.folder, kept, timers: d.timers, files: d.files });  // kept from now
  windowBridge.tell(s.win, { frame: s.frame, origin: () => s.origin });      // its fullscreen, told to the page
  s.win.loadURL(launch.page({ name: s.product.name, look: kept, now, art, scene })).catch(() => {});  // its first page,
                                                                             // breathing in the clock's phase
  return s.win;                                                              // for the address
}

/** @param {object} s the app's state @returns {object} the windows of single sessions (`apart.js`), none yet */
function windowsOf(s) {
  const d = s.d;                                                             // Electron's parts
  return apart.create({ BrowserWindow: d.BrowserWindow, preload: path.join(__dirname, 'preload.js'),
    icon: () => iconOf(d), frame: () => s.frame, host: d.host,
    openExternal: (u) => d.shell.openExternal(u), origin: () => s.origin,
    address: () => (s.win && !s.win.isDestroyed() ? s.win.webContents.getURL() : ''),  // the main window's
    look: () => s.keep.state(), area: () => workArea(d), closed: (id) => s.backend.gone(id),  // told to the backend
    hide: (id) => s.backend.hide(id), ask: (win) => windowBridge.ask(win, s.origin), timers: d.timers,  // its person's
    ending: () => s.quitting || s.leaving,
    made: (win) => windowBridge.tell(win, { frame: s.frame, origin: () => s.origin }) });  // its fullscreen
}

/** @param {object} s the app's state: a close of its new window, held back when it has to be asked about first */
function hearClose(s) {
  const win = s.win;                                                         // this one
  if (s.d.host !== MACOS) win.on('close', (event) => {                       // on the second host nothing ends with it
    if (!s.closing.may(() => { if (!win.isDestroyed()) win.close(); })) event.preventDefault();  // held
  });
  if (s.d.host === WINDOWS) win.on('session-end', () => quit(s));            // a logout: in order, with no question
  win.on('closed', () => {                                                   // with it the question that stood in it
    s.apart.closeAll(s.d.host === MACOS);                                    // every session's own window too
    s.closing.lost();
  });
}

/** @param {object} s the app's state @returns {number} how long the page has to show the question it is asked now: the
 *  window in front, or made again where it had been closed (its page is asked once it is there) */
function put(s) {
  const open = Boolean(s.win) && !s.win.isDestroyed();                       // else only the second host can come here
  show(s);                                                                   // out of the dock, or made again
  if (open) windowBridge.ask(s.win, s.origin);                               // its page
  return open ? closing.PAGE_MS : closing.MADE_MS;                           // a start takes its time
}

/** @param {object} s the app's state @param {string} word the app's own entry chosen in the application's menu: the
 *  window's page is told, and the window comes in front; a closed window is made again, and that is all */
function chosen(s, word) {
  const open = Boolean(s.win) && !s.win.isDestroyed();                       // a page that can be told
  show(s);                                                                   // out of the dock, or made again
  if (open) windowBridge.press(s.win, s.origin, word);                       // its page does what its own key does
}

/** @param {object} d Electron's parts @returns {?{width: number, height: number}} the primary display's work area */
function workArea(d) {
  try {
    return d.screen ? d.screen.getPrimaryDisplay().workAreaSize : null;      // read once ready
  } catch (error) {
    return null;                                                             // no display read: no limit
  }
}

/** @param {object} d Electron's parts @returns {string|undefined} the package's icon, when its resources hold one */
function iconOf(d) {
  const file = path.join(d.resourcesPath, 'icon.png');                       // the resources' copy of the 256 px icon
  return d.exists(file) ? file : undefined;                                  // a source run has none
}

/** @param {object} s the app's state @param {string} url an address of the page's origin, loaded */
function load(s, url) {
  if (!s.win || s.win.isDestroyed()) return;                                 // no window any more
  s.win.loadURL(url).catch(() => {});                                        // its events tell what happened
}

/** @param {object} s the app's state: the window shown and in front, when there is one (closed: `bringBack`) */
function show(s) {
  if (!s.win || s.win.isDestroyed()) return bringBack(s);                    // none yet, or gone
  if (s.win.isMinimized()) s.win.restore();                                  // out of the dock
  s.win.show();                                                              // shown
  s.win.focus();                                                             // in front
}

/** @param {object} s the app's state: a second launch focuses the window, else brings it back, or the message */
function secondLaunch(s) {
  if (s.win && !s.win.isDestroyed()) return show(s);                         // the window
  bringBack(s);                                                              // closed on the second host: made again
  message.bringForward();                                                    // the message, or nothing
}

/** @param {object} s the app's state: on the second host, a closed window made again on a fresh address (the first
 *  was spent); never on the first host, before the first address, while one is open or coming, or while ending */
function bringBack(s) {
  const closed = s.win !== null && s.win.isDestroyed();                      // made once, closed since
  if (s.d.host !== MACOS || !closed || !s.origin || s.quitting || s.making) return;  // nothing to bring back now
  s.making = remade(s).catch(() => fail(s, words.noWindow(s.product.name)))  // a window that cannot be made: said
    .finally(() => { s.making = null; });                                    // then another may come
}

/** @param {object} s the app's state: the window made at once on the launch page, then a fresh address loaded */
async function remade(s) {
  makeWindow(s);                                                             // the same making as the first
  const url = await s.backend.ask();                                         // its next own address, or none in 5 s
  if (s.quitting) return;                                                    // the app ended meanwhile
  if (url) load(s, url); else s.lost.lost();                                 // loaded, or the reloader's tries
}

/** @param {object} s the app's state: on the second host, once ready, `activate` brings a closed window back, and what
 *  ends the app from outside is told from a person's «Quit» (each comes as a quit): the desktop's end is announced, and
 *  a signal is taken here, in Electron's place */
function staysRunning(s) {
  s.d.app.whenReady().then(() => {                                           // listened to only after ready
    s.d.app.on('activate', () => bringBack(s));                              // its icon in the dock
    s.d.powerMonitor.on('shutdown', () => { s.leaving = true; });            // a logout too: the quit comes next
    for (const name of SIGNALS) s.d.signals.on(name, () => quit(s));         // in order, with no question
  });
}

/** @param {object} s the app's state @param {object} event Electron's: it quits. On the second host that is how a person
 *  ends the app, so it may have to be asked about; on the other two only a signal comes here */
function beforeQuit(s, event) {
  if (s.quitting) return;                                                    // ending already
  event.preventDefault();                                                    // the backend first
  if (s.d.host !== MACOS || s.leaving || s.closing.may(() => quit(s))) quit(s);  // now, or once it is answered
}

/**
 * The backend ended on its own: its kind said in plain words.
 * @param {object} s the app's state
 * @param {object} end `{kind, code, signal, error, stderr}`
 */
function ended(s, end) {
  const name = s.product.name;                                               // every sentence names it
  if (end.kind === 'another') return fail(s, words.anotherRuns(name));       // code 3 before an address
  if (end.kind === 'no-address') return fail(s, words.noAddress(name, BOUNDS.firstS, end.stderr));  // 60 s
  if (end.kind === 'bad-address') return fail(s, words.badAddress(name, end.stderr));  // not its own page
  return fail(s, words.ended(name, { ...end, windowShown: Boolean(s.shown) }));  // after a good load: «open»
}

/**
 * An early end: the window goes, the backend is ended, the message is shown once ready, then a non-zero exit. Before
 * the first address with the window up: the words on the launch page instead (`saidOnLaunch`).
 * @param {object} s the app's state
 * @param {string} text the message
 */
async function fail(s, text) {
  if (s.failing) return;                                                     // one message
  s.failing = s.quitting = true;                                             // no other end from now on
  if (s.picker) s.picker.cancel();                                           // an open folder dialog answers null
  if (s.keep) s.keep.going();                                                // the window's state, before it goes
  s.apart.closeAll();                                                        // no session's window without the app
  const up = s.win !== null && s.win !== undefined && !s.win.isDestroyed();  // a window on screen
  if (up && !s.origin) return saidOnLaunch(s, text);                         // the first age: said on it
  if (up) s.win.destroy();                                                   // the page's window goes
  if (s.backend) await s.backend.stop();                                     // no child left
  await message.show({ app: s.d.app, BrowserWindow: s.d.BrowserWindow }, s.product.name, text);  // read and closed
  s.d.app.exit(FAILED);                                                      // then the end
}

/**
 * A failure before the first address, the launch window up: the backend ended as by `fail`, the words on the launch
 * page (the square still), and the app's end when the person closes that window (on both hosts: no other event ends
 * a failed start, `quit` returning early while failing), once the backend's stop has settled.
 * @param {object} s the app's state
 * @param {string} text the message
 */
function saidOnLaunch(s, text) {
  const stopped = s.backend ? s.backend.stop() : Promise.resolve();          // no child left
  s.win.once('closed', () => { stopped.then(() => s.d.app.exit(FAILED)); }); // the one way out, once
  s.win.loadURL(launch.page({ name: s.product.name, look: s.keep.state(), words: text })).catch(() => {});  // said
}

/** @param {object} s the app's state: the window closed, the backend ended, then the app (code 0) */
async function quit(s) {
  if (s.quitting) return;                                                    // ending already, or failing
  s.quitting = true;                                                         // once
  if (s.keep) s.keep.going();                                                // the window's state, before the exit
  if (s.picker) s.picker.cancel();                                           // an open folder dialog answers null
  if (s.backend) await s.backend.stop();                                     // its polite end, then the signals
  s.d.app.exit(0);                                                           // then the app
}

/** @returns {object} Electron's own parts, read only inside Electron's main process */
function live() {
  const electron = require('electron');                                      // Electron's built-in module
  return { app: electron.app, BrowserWindow: electron.BrowserWindow, Menu: electron.Menu, session: electron.session,
    shell: electron.shell, ipcMain: electron.ipcMain, dialog: electron.dialog,
    nativeImage: electron.nativeImage, env: process.env, resourcesPath: process.resourcesPath, stderr: process.stderr, execPath: process.execPath,
    exists: require('node:fs').existsSync, host: host(),                     // whether a file is there; the system
    screen: { getPrimaryDisplay: () => electron.screen.getPrimaryDisplay() },  // read only once ready
    powerMonitor: { on: (name, fn) => electron.powerMonitor.on(name, fn) }, signals: process };  // the same
}

if (process.type === 'browser') start(live());                               // Electron's main process: the app runs

module.exports = { ELECTRON_PATHS, start };                                  // for the checks
