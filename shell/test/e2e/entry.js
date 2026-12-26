'use strict';
/**
 * The end-to-end check's own entry: Electron's main script for one run with no display (the runner, `run.js`, gives
 * the emptied environment, the run's folders and the two switches). It requires the product's `main.js` as it is (in
 * Electron's main process the product starts by itself), then reads the page through `webContents` and prints one
 * line `E2E-REPORT <json>` on standard output, then closes the window as a person would. The product's modules hold no
 * probe code: everything that reads is here. No address is put in the report: origins are compared here, in memory.
 * A mode is `E2E_MODE` (the runner's): `refusal`; `files-first`, `files-every` and the opt-in `network`
 * (`meddle`, below); `launch` and `again` (the address held back, then a second start over the same folders); `swap`
 * (the window's frames across the swap from the launch page to the page: `swap.js`); `asks…` (the question of a
 * closing window: `asks.js`, which closes it by itself); `apart-…` (the windows of single
 * sessions: `apart.js`); none is the plain run. The window is made at ready on the launch page (a `data:` page drawing
 * the mark, told from the message's `data:` page by its `<svg`): its own navigation is counted apart, never
 * among `statuses`.
 */
const childProcess = require('node:child_process');                          // `ip`, in the `network` mode only
const { app, BrowserWindow, screen, session } = require('electron');         // Electron's own parts
const apart = require('./apart');                                            // `apart-…`: single sessions' windows
const asks = require('./asks');                                              // `asks…`: the question of a closing window
const swap = require('./swap');                                              // `swap`: the frames across the swap

const BOUND_MS = 60000;                                                      // each wait, at most
const report = { done: false };                                              // what the runner checks
const wait = (ms) => new Promise((done) => setTimeout(done, ms));           // a pause
const ATTACH = `(() => { const s = window.__ade.state(); if (!s.rows.length) return 'no row';
  const send = (name, args) => fetch('command', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, args }) }).then((r) => r.json());
  send('unfold', {}).then(() => send('select', { session: s.rows[Math.min(2, s.rows.length - 1)].key, now: true }));
  return 'asked'; })()`;                                                     // a row attached, as a click does
const OPEN_WINDOW = `fetch('command', { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ name: 'open-window', args: {} }) }).then((r) => r.json()).then((a) => a.ok)`;  // a later ADDRESS
const TERMINAL = '(() => { const t = window.__ade.state().terminal; return t.kind === "attach" && t.alive; })()';
const HOST = '(() => typeof window.adeHost === "object" && window.adeHost !== null && '
  + 'typeof window.adeHost.chooseFolder === "function" && Object.keys(window.adeHost).join(","))()';
const UPDATES = 'window.adeHost.checkForUpdates(() => {}).then((a) => JSON.stringify(a))';  // the check, from source
const STATE = 'document.documentElement.dataset.state || ""';                // the page's own state
const MODE = process.env.E2E_MODE || '';                                     // the runner's choice
const CANCELS = { 'files-first': (load) => (load === 1 ? 12 : 0), 'files-every': () => 1 };  // module files, a load
const CHANGE_AT = 30;                                                        // `network`: the first load's 30th module
const LOOK = { ground: '#112233', accent: '#445566', dim: '#99aabb', bar: 40 };  // `launch`: the look the page gives
const SIZE = [700, 500];                                                     // `launch`: the size the person drags to
const launchPage = (url) => url.startsWith('data:') && decodeURIComponent(url).includes('<svg');  // the mark's page
const INNER = '[innerWidth, innerHeight]';                                   // a document's inner size, in CSS pixels
const NEXT_FRAME = 'new Promise((done) => requestAnimationFrame(() => done([innerWidth, innerHeight])))';  // at a frame
const CARD_MARK = `(e => { if (!e || e.closest('[hidden]')) return null; const r = e.getBoundingClientRect();
  return { x: Math.round(r.left), y: Math.round(r.top), size: Math.round(r.width), w: innerWidth, h: innerHeight }; })(
  document.querySelector('#pane .card-mark-box > :first-child'))`;          // `launch`: the card's mark, as sent
const CARD_BLOCK = `(() => { const box = (q) => { const e = document.querySelector(q), r = e && e.getBoundingClientRect();
  return r && r.width > 0 ? [r.left, r.top, r.right, r.bottom] : null; };
  return { card: box('#pane .pane-card'), cell: box('#term'), pane: box('#pane') }; })()`;  // `launch`: the start card
                                                                             // and the cell it must stay inside
const LAUNCH_MARK = `(r => ({ mark: [r.left, r.top, r.width, r.height].map(Math.round),
  inner: [innerWidth, innerHeight] }))(document.querySelector('.mark').getBoundingClientRect())`;  // `again`: as drawn
const messagePage = (url) => url.startsWith('data:') && !launchPage(url);    // the message's own page

/**
 * @param {function(): Promise<*>} read a reading
 * @returns {Promise<*>} its first truthy value within the bound, or null
 */
async function until(read) {
  const end = Date.now() + BOUND_MS;                                         // bounded
  while (Date.now() < end) {                                                 // not yet
    const value = await read().catch(() => null);                            // a page between loads reads nothing
    if (value) return value;                                                 // read
    await wait(200);                                                         // a pause
  }
  return null;                                                               // never
}

/** Every page's loads, failures and console errors, by status and code only (never an address). */
function watchContents() {
  Object.assign(report, { statuses: [], failures: [], gone: [], console: [], launchPages: 0 });  // read when a step fails
  app.on('web-contents-created', (event, contents) => {                      // each page, the message's too
    contents.on('did-navigate', (e, url, status) => {                        // a main-frame load
      if (launchPage(url)) report.launchPages += 1; else report.statuses.push(status);  // the mark's page counted apart
    });
    contents.on('did-fail-load', (e, code, text, url, main) => report.failures.push([code, text, main]));
    contents.on('did-finish-load', () => measureLaunch(contents));           // the launch page's size, once
    contents.on('render-process-gone', (e, details) => report.gone.push(details.reason));  // a renderer died
    contents.on('console-message', (e) => { if ((e.level || '') !== 'info') report.console.push(String(e.message).slice(0, 200)
      .replace(/http:\/\/127\.0\.0\.1:\d+\S*/g, '<an address>')); });     // the page's errors, no address
  });
}

/**
 * The launch page's inner size, read once by a script run in it (its policy is `default-src 'none'`: a refusal is said
 * in the report): when it finished loading, and at the next frame.
 * @param {object} contents a page's web contents
 */
function measureLaunch(contents) {
  if (report.launchInner || !launchPage(contents.getURL())) return;          // the launch page's first load only
  report.launchInner = {};                                                   // under way
  const said = (key) => [(v) => { report.launchInner[key] = v; },          // read
    (e) => { report.launchInner[key] = `refused: ${e.message}`; }];          // or refused, said
  contents.executeJavaScript(INNER).then(...said('loaded'));                 // when it finished loading
  contents.executeJavaScript(NEXT_FRAME).then(...said('frame'));             // at the next frame
}

/**
 * Every session Electron makes (`session-created`) and every partition asked for by name: the updater's own requests go
 * through the partition `electron-updater` (probed), which the default session's watch cannot see.
 */
function watchSessions() {
  Object.assign(report, { partitions: [], volatileSessions: 0 });            // read by the runner
  const asked = session.fromPartition;                                       // Electron's own
  session.fromPartition = function fromPartition(name, options) {            // every partition by its name
    report.partitions.push(String(name));                                    // recorded
    return asked.call(this, name, options);                                  // then made as asked
  };
  app.on('session-created', (made) => { if (!made.isPersistent()) report.volatileSessions += 1; });  // in memory only
}

/**
 * @param {object} details a request
 * @returns {boolean} a module file of the page: a script under its `js/`, never `js/main.js` (the page's own start)
 *   nor a classic script of the head (`first_paint.js`, the start screen's four: no load waits for a second try of one)
 */
function moduleFile(details) {
  try {
    const module = /^\/[^/]+\/js\/(?!main\.js$|first_paint\.js$|start_(mist|gate|scene)\.js$)/;  // no classic script
    return details.resourceType === 'script' && module.test(new URL(details.url).pathname);
  } catch (error) {
    return false;                                                            // unreadable: not the page's
  }
}

/**
 * The file-failing modes, inside the ONE `onBeforeRequest` (Electron keeps one listener an event a session: never a
 * second). A load is `report.statuses.length` (1 is the first: the code and its redirect are one navigation).
 * `files-first` and `files-every` cancel their count of module files each load (`net::ERR_BLOCKED_BY_CLIENT`);
 * `network` cancels nothing and, at the first load's 30th module request (of about 51), adds ONE address to the
 * loopback of the run's private network namespace (the runner's `unshare`): a real network change. At the 1st to the
 * 13th, the 20th and the 25th it failed no file (one run each: the loopback had served the waiting files when the
 * change took effect); at the 30th, 35th and 40th it did in 5 runs of 5 each.
 * @param {object} details the request
 * @returns {boolean} whether it is cancelled
 */
function meddle(details) {
  if (!moduleFile(details)) return false;                                    // only the page's modules
  const load = report.statuses.length;                                       // the current load
  if (MODE === 'network') {                                                  // the real change: once
    report.modules += load === 1 ? 1 : 0;                                    // the first load's modules seen
    if (load === 1 && report.modules === CHANGE_AT) addAddress();            // during that load
    return false;                                                            // nothing cancelled
  }
  const done = report.cancelled[load] || 0;                                  // cancelled in this load so far
  if (done >= (CANCELS[MODE] || (() => 0))(load)) return false;              // the mode's count reached
  report.cancelled[load] = done + 1;                                         // counted
  return true;                                                               // cancelled
}

let changer = null;                                                          // `network`: `ip`, ready before the load

/**
 * `network`: `ip` started in batch mode before the page loads, so that the change is one line written to it, about
 * 1 ms after its module request (a freshly started `ip` answered 17 to 27 ms after it).
 */
function prepareChange() {
  changer = childProcess.spawn('/usr/bin/ip', ['-batch', '-'], { stdio: ['pipe', 'ignore', 'pipe'] });  // waiting
  let said = '';                                                             // its standard error
  changer.stderr.on('data', (d) => { said = (said + d).slice(-160); });      // its end
  changer.on('exit', (code) => { report.change = code === 0 ? 'added' : `refused (${code}): ${said}`; });
}

/** `network`: ONE address added to the namespace's loopback; what `ip` said goes in the report. */
function addAddress() {
  report.change = 'asked';                                                   // under way
  changer.stdin.end('addr add 10.9.9.9/32 dev lo\n');                       // the change, then its end
}

/** Watch the session: every request's origin, and any spellchecker download; the modes' meddling. */
function watchSession() {
  const origins = new Set();                                                 // every origin asked
  Object.assign(report, { cancelled: {}, modules: 0 });                      // the modes' counts
  session.defaultSession.webRequest.onBeforeRequest((details, answer) => {   // before it goes out
    try { origins.add(new URL(details.url).origin); } catch (error) { origins.add('unreadable'); }  // its origin only
    answer(meddle(details) ? { cancel: true } : {});                         // unchanged, unless a mode cancels it
  });
  session.defaultSession.on('spellcheck-dictionary-download-begin', () => { report.spellcheckDownload = true; });
  return origins;                                                            // read at the end
}

/**
 * @param {string} origin a request's origin
 * @param {string} host the page's host and port
 * @returns {boolean} the page's own backend: its page (http) or its sockets (ws)
 */
function ownHost(origin, host) {
  try {
    const url = new URL(origin);                                             // parsed
    return url.host === host && (url.protocol === 'http:' || url.protocol === 'ws:');  // the same backend
  } catch (error) {
    return false;                                                            // unreadable: not the page's
  }
}

/** @param {object} win the page's window: its title, preferences and spellchecker, read back */
function readSettings(win) {
  const prefs = win.webContents.getLastWebPreferences();                     // as the page runs
  report.title = win.getTitle();                                             // the product's name
  report.prefs = { sandbox: prefs.sandbox, contextIsolation: prefs.contextIsolation,
    nodeIntegration: prefs.nodeIntegration, webSecurity: prefs.webSecurity, spellcheck: prefs.spellcheck };  // as read
  report.sessionSpellchecker = session.defaultSession.isSpellCheckerEnabled();  // the session's own switch
  report.spellLanguages = session.defaultSession.getSpellCheckerLanguages();  // none: no dictionary to fetch
  report.visible = win.isVisible();                                          // shown once painted
}

/** @param {object} win the page's window: a later address (the fake app's `open-window`) loads nothing new */
async function laterAddress(win) {
  const contents = win.webContents;                                          // the page
  let navigations = 0;                                                       // main-frame loads from now on
  contents.on('did-navigate', () => { navigations += 1; });                  // counted
  const before = contents.getURL();                                          // compared in memory only
  win.hide();                                                                // hidden: a later address shows it
  report.openWindowAnswered = await contents.executeJavaScript(OPEN_WINDOW); // the backend writes an ADDRESS line
  await wait(2000);                                                          // read by the shell meanwhile
  report.laterLoadedNothing = navigations === 0 && contents.getURL() === before;  // nothing new loaded
  report.laterShown = win.isVisible();                                       // but shown
}

/** The run: the page ready, a row attached, the bridge, the settings, a later address, then the window closed. */
async function run() {
  const origins = watchSession();                                            // before the page loads
  const win = await until(async () => BrowserWindow.getAllWindows()[0]);     // the window, made at ready
  if (!win) return;                                                          // said by `report.ready` missing
  const contents = win.webContents;                                          // the page
  await until(async () => contents.getURL().startsWith('http:'));            // past the launch page: the address came
  report.ready = Boolean(await until(async () => (await contents.executeJavaScript(
    'document.documentElement.dataset.state || ""')) === 'ready'));          // the page's own state
  report.host = await contents.executeJavaScript(HOST);                      // the bridge's names, or false
  report.updates = await contents.executeJavaScript(UPDATES);                // the check's answer, from source
  await contents.executeJavaScript(ATTACH);                                  // a row selected and attached
  report.attached = Boolean(await until(async () => contents.executeJavaScript(TERMINAL)));
  readSettings(win);                                                         // title, preferences, spellchecker
  await laterAddress(win);                                                   // a later ADDRESS
  const own = new URL(contents.getURL()).host;                               // the page's host and port, in memory
  report.outsideOrigins = [...origins].filter((o) => o !== 'null' && !ownHost(o, own));  // anything else asked
  report.done = true;                                                        // every step ran
}

watchContents();                                                             // before the product makes a page
watchSessions();                                                             // before the product makes a session
require('../../main');                                                       // the product, started by itself

/** The refusal run: one window, the message's (a `data:` page), no page of the backend; then it is closed. */
async function refusal() {
  const win = await until(async () => BrowserWindow.getAllWindows()[0]);     // the message, once ready
  await wait(500);                                                           // anything else that would come
  report.windows = BrowserWindow.getAllWindows().length;                     // how many
  report.message = Boolean(win) && messagePage(win.webContents.getURL());    // the message's own page
  report.done = true;                                                        // every step ran
}

/**
 * @param {object} win a window
 * @returns {Promise<string>} its page's state, or '' when not read within 1 s: a read on a page that the shell
 *   destroys meanwhile (the message replacing it) never settles (seen in scenario 9's first build)
 */
function stateOf(win) {
  return Promise.race([win.webContents.executeJavaScript(STATE), wait(1000).then(() => '')]);  // bounded
}

/**
 * `files-first` and `network`: the window loads again by itself (or never needed to) and the page says `ready`, with
 * no message window.
 */
async function reloaded() {
  watchSession();                                                            // the ONE onBeforeRequest: the mode's
  const win = await until(async () => BrowserWindow.getAllWindows()[0]);     // the page's window
  if (!win) return;                                                          // said by `report.ready` missing
  report.ready = Boolean(await until(async () => (await stateOf(win)) === 'ready'));  // the page's own state
  report.windows = BrowserWindow.getAllWindows().length;                     // the page's alone
  report.message = BrowserWindow.getAllWindows().some((w) => messagePage(w.webContents.getURL()));
  report.done = true;                                                        // every step ran
}

/**
 * `files-every`: every load loses a module file; the first window is the page's, so the message is waited for by its
 * own address (`data:`), and the page's state is read meanwhile: it must never say `ready`.
 */
async function givenUp() {
  watchSession();                                                            // the ONE onBeforeRequest: the mode's
  report.ready = false;                                                      // until read otherwise
  const message = await until(async () => {                                  // the message's window, once it comes
    const all = BrowserWindow.getAllWindows();                               // the page's, then the message's
    const shown = all.find((w) => messagePage(w.webContents.getURL()));      // the message's own page
    if (shown) return shown;                                                 // come
    const pages = all.filter((w) => w.webContents.getURL().startsWith('http:'));  // never the message: no script runs there
    for (const w of pages) if ((await stateOf(w)) === 'ready') report.ready = true;  // it must never say so
    return null;                                                             // not yet
  });
  await wait(500);                                                           // its own navigation, recorded
  report.message = Boolean(message);                                         // it came
  report.windows = BrowserWindow.getAllWindows().length;                     // the message's alone
  report.done = true;                                                        // every step ran
}

/** `network` (opt-in): `ip` made ready, then as `files-first`: the page ready, no message. */
async function changed() {
  prepareChange();                                                           // before the page loads
  await reloaded();                                                          // the rest
}

/**
 * `launch`: while the address is held back (the runner's command sleeps first), the one window, shown, on the launch
 * page; then the page in that same window, the bridge's eight calls, the window's state, the title's rule, the
 * window dragged to `SIZE`, the card's mark as the page then draws it (with its inner size), and a look given LAST,
 * before it is closed (the runner reads the file written). The page gives its own look at each change of it
 * (`js/window_look`: a drag moves the empty pane's mark), and the shell keeps the last one given: this run's look comes
 * after the page's, so the file and the next start hold its colours, and the page's mark (this run's look has none).
 */
async function launchSeen() {
  const win = await until(async () => BrowserWindow.getAllWindows()[0]);     // made at ready
  if (!win) return;                                                          // said by `report.ready` missing
  const contents = win.webContents;                                          // its page
  report.launchShown = Boolean(await until(async () => launchPage(contents.getURL()) && win.isVisible()));  // drawn
  report.heldBack = report.statuses.length === 0 && BrowserWindow.getAllWindows().length === 1;  // no page, one window
  report.launchGround = win.getBackgroundColor().toLowerCase();              // the first frame's colour
  await until(async () => contents.getURL().startsWith('http:'));            // the address came
  report.ready = Boolean(await until(async () => (await stateOf(win)) === 'ready'));  // the page's own state
  report.sameWindow = BrowserWindow.getAllWindows().length === 1 && BrowserWindow.getAllWindows()[0] === win;
  report.pageInner = await contents.executeJavaScript(INNER);                // the page's inner size, same window
  report.windowSizes = { outer: win.getSize(), content: win.getContentSize() };  // as the window says
  report.host = await contents.executeJavaScript(HOST);                      // the bridge's names
  report.windowState = await contents.executeJavaScript('window.adeHost.windowState().then((a) => JSON.stringify(a))');
  report.titles = await titles(win);                                         // the title's rule
  win.setSize(...SIZE);                                                      // dragged
  await wait(800);                                                           // the keeper's wait and the page's own look, past
  report.size = win.getSize();                                               // as the window says
  report.cardMark = await contents.executeJavaScript(CARD_MARK);             // the mark the page sent last, its viewport
  report.cardBlock = await contents.executeJavaScript(CARD_BLOCK);           // the start card's block at that size
  report.look = await contents.executeJavaScript(`window.adeHost.look(${JSON.stringify(LOOK)})`);  // kept or not
  await wait(800);                                                           // the keeper's wait again: the file holds it
  report.done = true;                                                        // every step ran
}

/**
 * @param {object} win the page's window
 * @returns {Promise<string[]>} the window's title after the page sets: its name, a count of two, an address, its
 *   name again. The page writes the title itself (`js/title`: the name, and a count while sessions need you), so the
 *   name is the title's part before the count, and each of the four is a title this run sets.
 */
async function titles(win) {
  const shown = await win.webContents.executeJavaScript('document.title');   // the page's own: the name, a count or not
  const name = shown.split(', ')[0];                                         // the product's name alone
  const set = async (title) => {                                             // one title of the page's
    await win.webContents.executeJavaScript(`document.title = ${JSON.stringify(title)}; true`);  // set
    await wait(300);                                                         // its event, past
    return win.getTitle();                                                   // the window's
  };
  return [await set(name), await set(`${name}, 2 need you`), await set('https://other.example/'), await set(name)];
}

/**
 * `again`: the second start over the same folders, its address held back as the first's: the window's first size and
 * ground once its first page drew; the launch page's style (from its address, decoded) and its mark's box as drawn (a
 * script run in it); then the page, ready.
 */
async function again() {
  const win = await until(async () => BrowserWindow.getAllWindows()[0]);     // made at ready
  if (!win) return;                                                          // said by `report.size` missing
  const contents = win.webContents;                                          // its page
  await until(async () => report.launchPages + report.statuses.length > 0);  // its first page committed
  report.area = screen.getPrimaryDisplay().workAreaSize;                     // the display it was made on
  report.size = win.getSize();                                               // as made
  report.launchGround = win.getBackgroundColor().toLowerCase();              // the first frame's colour
  report.launchShown = Boolean(await until(async () => launchPage(contents.getURL())));  // the launch page, held
  const style = /<style>(.*?)<\/style>/.exec(decodeURIComponent(contents.getURL()));  // its rules, in memory
  report.launchStyle = style ? style[1] : null;                              // colours and places only
  report.launchMark = await contents.executeJavaScript(LAUNCH_MARK).catch((e) => `refused: ${e.message}`);  // as drawn
  await until(async () => contents.getURL().startsWith('http:'));            // the address came
  report.ready = Boolean(await until(async () => (await stateOf(win)) === 'ready'));  // the page's own state
  report.done = true;                                                        // every step ran
}

/** `apart-…`: the steps of `apart.js`. */
function apartSeen() {
  return apart.seen({ report, until, wait, stateOf, mode: MODE });
}

const STEPS = { refusal, 'files-first': reloaded, 'files-every': givenUp, network: changed, launch: launchSeen, again,
  'apart-two': apartSeen, 'apart-files': apartSeen, 'apart-drag': apartSeen,
  swap: () => swap.seen({ report, BrowserWindow, until, wait, stateOf, launchPage, LAUNCH_MARK, CARD_MARK }) };

/** The report, for the runner. */
const tell = () => process.stdout.write(`E2E-REPORT ${JSON.stringify(report)}\n`);

app.whenReady().then(async () => {
  if (MODE.startsWith('asks')) return asks.seen({ report, tell, until, wait, stateOf, mode: MODE });  // it ends there
  const steps = STEPS[MODE] || run;                                          // the runner's choice
  try { await steps(); } catch (error) { report.error = String(error && error.message); }  // said, not thrown
  tell();                                                                    // for the runner
  const win = BrowserWindow.getAllWindows().sort((a, b) => a.id - b.id)[0];  // the page's window: the first made
  if (win) win.close(); else app.exit(2);                                    // as a person closes it
});
