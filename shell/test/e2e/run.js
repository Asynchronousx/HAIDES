'use strict';
/**
 * The end-to-end check: the shell, not packaged, over the fake app, with no display; then the
 * refusal: the same shell started with `--no-sandbox` must start nothing. This runner,
 * never `package.json`, holds the emptied environment, the run's own folders and the two switches:
 *   - the environment replaced whole: a PATH of a failing `claude`'s folder then /usr/bin; HOME, XDG_RUNTIME_DIR (0700),
 *     XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME and TMPDIR in the run's own temporary folder; no display, no bus;
 *     `ADE_SHELL_BACKEND` the fake app's command (`--scene whole --scene parent`) with this tree's interpreter;
 *   - `--ozone-platform=headless --disable-gpu`, and no host name resolving (`--host-resolver-rules`: a request to the
 *     outside, should the app make one, fails here; the check sees it all the same), under `timeout`;
 *   - every pid of the tree recorded from /proc while it runs, each checked gone after the end;
 *   - every path made under the run's folders listed; a file of Electron's outside `<data>/<slug>/shell` fails, but
 *     three per-user stores of the system's libraries that Chromium opens and no setting of Electron moves (named in
 *     `classified`: fontconfig's cache, NSS's certificate store, dconf's runtime file), which are listed and explained.
 * Electron's binary is read from `node_modules/electron/path.txt` (never `require('electron')` from Node, which would
 * download it). Exit code 0 when every check holds; each check's line is printed. Two more runs (a page
 * whose files failed is loaded again), the launch (`launchRun`: the address held back, then a second start over the same
 * folders), the swap (`swapRun`: the window's frames from the launch page through the page, two starts) and an opt-in
 * mode, `E2E_REAL_CHANGE=<n>`, that runs only the real network change (`realChange`), never part of `npm run e2e`.
 * `E2E_RUNS=swap` runs the swap alone (its frames read again after a change, or pictures taken), `E2E_RUNS=asks` the
 * question of a closing window (`asks_run.js`), which is part of the whole as well, `E2E_RUNS=apart`
 * the windows of single sessions (`apart_run.js`), part of it too.
 */
const childProcess = require('node:child_process');                          // Electron, under `timeout`
const fs = require('node:fs');                                               // the run's folders
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // joined
const { apartRuns } = require('./apart_run');                                // the windows of single sessions
const { asksRuns } = require('./asks_run');                                  // the question of a closing window
const { alive, recorder } = require('../proc');                              // the process tree
const { titled } = require('../../window');                                  // the title's three forms (no Electron)

const SHELL = path.resolve(__dirname, '..', '..');                           // the shell's folder
const REPO = path.dirname(SHELL);                                            // the repository's root
const PY = path.join(REPO, '.venv', 'bin', 'python');                        // this tree's own interpreter
const ENTRY = path.join(__dirname, 'entry.js');                              // the check's own main script
const PRODUCT = JSON.parse(fs.readFileSync(path.join(REPO, 'product.json'), 'utf8'));  // the expected name and slug
const NO_CLAUDE = '#!/bin/sh\necho \'a test tried to start claude: refused by the shell checks\' >&2\nexit 97\n';
const FOLDERS = { HOME: 'home', XDG_RUNTIME_DIR: 'run', XDG_CONFIG_HOME: 'config', XDG_DATA_HOME: 'data',
  XDG_CACHE_HOME: 'cache', TMPDIR: 'tmp' };                                  // the run's own
const ADDRESSES = /http:\/\/127\.0\.0\.1:\d+\S*/g;                           // never printed, even from Chromium
const NO_NAMES = '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1';                 // no host name resolves: nothing leaves
const REFUSAL = 'cannot keep the browser\'s sandbox on this system';         // the refusal's words, written out here
const BOUND_S = 150;                                                         // the whole run, at most
const MESSAGE_STATUS = 200;                                                   // the message's `data:` navigation (seen)
const CHANGE_BOUND_S = 90;                                                   // one run of the real change, at most
const HOST_CALLS = 'chooseFolder,checkForUpdates,installUpdate,windowState,toggleFullscreen,look,onWindow,filePath,'
  + 'onClosing,closing,onMenu,showItem,openItem,kept';                       // thirteen
                                                                             // calls and the kept look
const HOLD_S = 4;                                                            // `launch`: the address held back so long
const SCREEN = '--ozone-override-screen-size=1440,900';                      // `launch`: a display a window fits on
const NAMESPACE = ['/usr/bin/unshare', '--map-current-user', '-n', '--keep-caps', '/usr/bin/sh', '-c',
  '/usr/bin/ip link set lo up && exec "$0" "$@"'];                           // a private network namespace, no root

/** @returns {string} Electron's executable, installed in the shell's folder (never downloaded here) */
function electronBinary() {
  const pkg = path.join(SHELL, 'node_modules', 'electron');                  // `npm ci` put it there
  const file = path.join(pkg, 'dist', fs.readFileSync(path.join(pkg, 'path.txt'), 'utf8'));  // as its own index reads it
  if (!fs.existsSync(file)) throw new Error('Electron\'s binary is missing: fetch it once with `npx install-electron --no`');
  return file;                                                               // started below
}

/** @returns {{root: string, env: Object<string, string>}} the run's folders and its whole environment */
function runEnv() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-e2e-'));       // the run's own
  const env = {};                                                            // nothing inherited
  for (const [name, folder] of Object.entries(FOLDERS)) {                    // each folder
    env[name] = path.join(root, folder);                                     // under the root
    fs.mkdirSync(env[name], { mode: 0o700 });                                // made empty, the owner's
  }
  const bin = path.join(root, 'no-claude');                                  // the failing claude's folder
  fs.mkdirSync(bin);                                                         // made
  fs.writeFileSync(path.join(bin, 'claude'), NO_CLAUDE, { mode: 0o755 });    // a claude that only fails
  env.PATH = `${bin}:/usr/bin`;                                              // it first
  env.ADE_SHELL_BACKEND = JSON.stringify([PY, '-m', 'tests.fakes.app', '--scene', 'whole', '--scene', 'parent']);
  return { root, env };                                                      // for the run
}

/** @returns {string[]} every path under `dir`, relative to `base`, folders ending with `/` */
function listed(dir, base = dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {       // each entry
    const full = path.join(dir, e.name);                                     // its path
    const rel = path.relative(base, full) + (e.isDirectory() ? '/' : '');    // as listed
    return e.isDirectory() ? [rel, ...listed(full, base)] : [rel];           // a folder, then its content
  });
}

/**
 * Each path made under the run's folders, with what it is; `bad` holds every one that is Electron's and not under
 * `<data>/<slug>/shell`.
 * @param {string} root the run's folder
 * @returns {{kinds: Object<string, number>, bad: string[]}} the counts by kind, and the faults
 */
function classified(root) {
  const shellDir = `data/${PRODUCT.slug}/shell/`;                            // Electron's own folder
  const kinds = {};                                                          // kind → count
  const bad = [];                                                            // Electron's files elsewhere
  for (const rel of listed(root)) {                                          // everything made
    const kind = rel === 'no-claude/' || rel.startsWith('no-claude/') ? 'the run\'s failing claude'
      : Object.values(FOLDERS).some((f) => rel === `${f}/`) ? 'a folder the run made'
        : rel === `data/${PRODUCT.slug}/` ? 'the app\'s folder (made by the shell, 0700)'
          : rel.startsWith(shellDir) || rel === shellDir ? 'Electron\'s own, under <data>/<slug>/shell'
            : rel.startsWith('cache/fontconfig/') ? 'fontconfig\'s shared cache (the font library, at the process\'s start)'
              : rel.startsWith('data/pki/') ? 'NSS\'s shared certificate store, $XDG_DATA_HOME/pki/nssdb (the network stack)'
                : rel === 'run/dconf/' || rel === 'run/dconf/user' ? 'dconf\'s runtime file (the toolkit\'s settings)'
              : /^tmp\/ade-fake-app-[^/]+\//.test(rel) ? 'the fake app\'s own temporary folder' : null;
    if (kind === null) bad.push(rel);                                        // anything else is a fault
    else kinds[kind] = (kinds[kind] || 0) + 1;                               // counted
  }
  return { kinds, bad };                                                     // for the report
}

/**
 * One run of Electron over the fake app, every pid of its tree and their command lines recorded while it runs.
 * @param {Object<string, string>} env the run's whole environment
 * @param {string[]} [extra] more switches, before the entry (the refusal's `--no-sandbox`)
 * @param {{bound?: number, inside?: string[]}} [o] its own bound; a command Electron runs inside (the namespace)
 * @returns {Promise<{code: ?number, out: string, err: string, pids: Map, commands: Map}>} what it did
 */
function runElectron(env, extra = [], o = {}) {
  const child = childProcess.spawn('/usr/bin/timeout', [String(o.bound || BOUND_S), ...(o.inside || []), electronBinary(),
    '--ozone-platform=headless', '--disable-gpu', NO_NAMES, ...extra, ENTRY], { cwd: REPO, env, stdio: ['ignore', 'pipe', 'pipe'] });
  const tree = recorder(child.pid, 50);                                      // while it runs
  let out = '';                                                              // the report's line
  let err = '';                                                              // Electron's own noise, its end kept
  child.stdout.on('data', (d) => { out += d; });                             // read whole
  child.stderr.on('data', (d) => { err = (err + d).slice(-8000); });         // its end
  return new Promise((done) => child.on('close', (code) => done({ code, out, err, pids: tree.stop(),
    commands: tree.commands })));                                            // after the end
}

/**
 * @param {string} out Electron's standard output
 * @returns {object} the entry's report, or an empty one
 */
function reportOf(out) {
  const line = out.split('\n').find((l) => l.startsWith('E2E-REPORT '));     // the entry's report
  return line ? JSON.parse(line.slice('E2E-REPORT '.length)) : {};           // or nothing
}

/**
 * The page run: the window over the fake app, its page read, the window closed.
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
async function pageRun() {
  const { root, env } = runEnv();                                            // the run's own
  const { code, out, err, pids } = await runElectron(env);                   // Electron, with no display
  await new Promise((done) => setTimeout(done, 1000));                       // reaped
  const report = reportOf(out);                                              // the entry's
  const { kinds, bad } = classified(root);                                   // what was made
  const mode = (rel) => (fs.statSync(path.join(root, rel)).mode & 0o777).toString(8);  // a folder's mode
  const checks = [
    ['electron ended with code 0', code === 0, `code ${code}`],
    ['every step of the entry ran', report.done === true, report.error || ''],
    ['the page reached ready', report.ready === true, ''],
    ['a row attached', report.attached === true, ''],
    ['adeHost is on the page, with its thirteen calls and the kept look (read from the main process)',
      report.host === HOST_CALLS, `${report.host}`],
    ['from source checkForUpdates() answers off', report.updates === '{"state":"off"}', `${report.updates}`],
    ['no session of the updater\'s was made (no partition electron-updater, no session in memory only)',
      Array.isArray(report.partitions) && !report.partitions.includes('electron-updater') && report.volatileSessions === 0,
      JSON.stringify([report.partitions, report.volatileSessions])],
    ['the title is the product\'s name, alone or with the count of what needs you', titled(PRODUCT.name, report.title),
      `${report.title}`],
    ['sandbox on, isolation on, Node off, web security on (read back)', JSON.stringify(report.prefs) === JSON.stringify(
      { sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true }), JSON.stringify(report.prefs)],
    ['spellchecker off: no language, never a dictionary download', report.sessionSpellchecker === false
      && JSON.stringify(report.spellLanguages) === '[]' && !report.spellcheckDownload, JSON.stringify(report.spellLanguages)],
    ['no request outside the page\'s origin', Array.isArray(report.outsideOrigins) && report.outsideOrigins.length === 0,
      JSON.stringify(report.outsideOrigins)],
    ['a later ADDRESS loads nothing new and shows the window', report.openWindowAnswered === true
      && report.laterLoadedNothing === true && report.laterShown === true, ''],
    ['every recorded pid is gone', alive(pids).length === 0, `${pids.size} recorded, alive: ${alive(pids)}`],
    ['no file of Electron\'s outside <data>/<slug>/shell', bad.length === 0, JSON.stringify(bad)],
    ['<data>/<slug> and its shell folder are 0700', fs.existsSync(path.join(root, 'data', PRODUCT.slug, 'shell'))
      && mode(`data/${PRODUCT.slug}`) === '700' && mode(`data/${PRODUCT.slug}/shell`) === '700', ''],
  ];
  const notes = [`made under the run's folders: ${JSON.stringify(kinds)}`, `the pages: ${JSON.stringify({
    statuses: report.statuses, failures: report.failures, gone: report.gone, console: report.console })}`];
  if (checks.some(([, ok]) => !ok)) notes.push(`the entry's report: ${JSON.stringify(report)}`,
    `electron's standard error, its end:\n${err.replace(ADDRESSES, '<an address>')}`);  // never an address
  return { checks, notes, root };                                            // for `main`
}

/**
 * The refusal run: Electron started with `--no-sandbox`, as electron-builder's AppImage
 * launcher does where user namespaces are refused. The shell must start no backend, load no page, say why (on
 * standard error too) and end with code 1, leaving nothing running.
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
async function refusalRun() {
  const { root, env } = runEnv();                                            // the run's own
  const { code, out, err, pids, commands } = await runElectron({ ...env, E2E_MODE: 'refusal' }, ['--no-sandbox']);
  await new Promise((done) => setTimeout(done, 1000));                       // reaped
  const report = reportOf(out);                                              // the entry's
  const { kinds, bad } = classified(root);                                   // what was made
  const backends = [...commands.values()].filter((c) => c.includes('tests.fakes.app')).length;  // fake apps started
  const checks = [
    ['refusal: electron ended with code 1', code === 1, `code ${code}`],
    ['refusal: no backend started (no process of the fake app in the tree)', backends === 0 && pids.size > 0,
      `${backends} of ${pids.size}`],
    ['refusal: its words on standard error', err.includes(REFUSAL), ''],
    ['refusal: one window, the message, no page', report.windows === 1 && report.message === true, JSON.stringify(report)],
    ['refusal: every recorded pid is gone', alive(pids).length === 0, `alive: ${alive(pids)}`],
    ['refusal: no file of Electron\'s outside <data>/<slug>/shell', bad.length === 0, JSON.stringify(bad)],
  ];
  return { checks, notes: [`refusal, made under the run's folders: ${JSON.stringify(kinds)}`], root };
}

/**
 * One run of a mode of the entry: Electron over the fake app with `E2E_MODE` set, its checks named with
 * `label`; the entry's report and Electron's standard error printed when one fails (never an address).
 * @param {string} mode the entry's mode
 * @param {string} label the checks' prefix
 * @param {function({code: ?number, report: object, pids: Map}): Array} checksOf its checks
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
async function modeRun(mode, label, checksOf) {
  const { root, env } = runEnv();                                            // the run's own
  const { code, out, err, pids } = await runElectron({ ...env, E2E_MODE: mode });  // Electron, with no display
  await new Promise((done) => setTimeout(done, 1000));                       // reaped
  const report = reportOf(out);                                              // the entry's
  const checks = checksOf({ code, report, pids }).map(([name, ok, detail]) => [`${label}: ${name}`, ok, detail]);
  const notes = [`${label}, the pages: ${JSON.stringify({ statuses: report.statuses, failures: report.failures,
    cancelled: report.cancelled })}`];                                       // what each load did
  if (checks.some(([, ok]) => !ok)) notes.push(`${label}, the entry's report: ${JSON.stringify(report)}`,
    `${label}, electron's standard error, its end:\n${err.replace(ADDRESSES, '<an address>')}`);  // never an address
  return { checks, notes, root };                                            // for `main`
}

/**
 * Scenario 8: the first load loses a dozen module files; the window loads again by itself. The noise
 * floor: on this machine a real network change during a load is now a correct extra navigation (about 0.6% a load,
 * measured), so the loads are «at least two», and no check says that the plain run navigates exactly once.
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
function firstLoadRun() {
  return modeRun('files-first', 'files lost at the first load', ({ code, report, pids }) => [
    ['electron ended with code 0', code === 0, `code ${code}`],
    ['12 module files cancelled at the first load, then loaded again by itself (at least two 200)',
      JSON.stringify(report.cancelled) === '{"1":12}' && (report.statuses || []).filter((s) => s === 200).length >= 2,
      JSON.stringify([report.cancelled, report.statuses])],
    ['the page reached ready', report.done === true && report.ready === true, report.error || ''],
    ['no message window', report.windows === 1 && report.message === false, JSON.stringify([report.windows, report.message])],
    ['every recorded pid is gone', alive(pids).length === 0, `${pids.size} recorded, alive: ${alive(pids)}`],
  ]);
}

/**
 * Scenario 9: every load loses one module file: the first load and three tries, then the message, and
 * the app's early end (code 1). The same noise floor: a real network change that fails a main frame makes a load with
 * no 200 (rare; the check then fails on a correct run).
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
function everyLoadRun() {
  return modeRun('files-every', 'a file lost at every load', ({ code, report, pids }) => [
    ['electron ended with code 1 (an early end, after its message)', code === 1, `code ${code}`],
    ['four loads (the first and three tries), each 200 and each losing a module file, then the message\'s own',
      JSON.stringify(report.statuses) === JSON.stringify([200, 200, 200, 200, MESSAGE_STATUS])
      && JSON.stringify(report.cancelled) === '{"1":1,"2":1,"3":1,"4":1}', JSON.stringify([report.statuses, report.cancelled])],
    ['the page never reached ready', report.done === true && report.ready === false, report.error || ''],
    ['one window, the message', report.windows === 1 && report.message === true, JSON.stringify([report.windows, report.message])],
    ['every recorded pid is gone', alive(pids).length === 0, `${pids.size} recorded, alive: ${alive(pids)}`],
  ]);
}

/**
 * @param {string} root a run's folders
 * @returns {?{mode: string, kept: object}} the window's kept file there, and its mode, or null
 */
function keptFile(root) {
  const file = path.join(root, 'data', PRODUCT.slug, 'shell', 'window.json');  // the shell's folder
  if (!fs.existsSync(file)) return null;                                     // never written
  return { mode: (fs.statSync(file).mode & 0o777).toString(8), kept: JSON.parse(fs.readFileSync(file, 'utf8')) };
}

/**
 * The launch: the backend's command sleeps `HOLD_S` first, so the address is held back: the window must be there
 * already, shown, on the launch page; then the page in it, the thirteen calls, the title's rule, a look and a size
 * written (the page's mark kept through the run's look without one); then a second start over the SAME folders, held
 * back the same way, opens at that size, on that ground, its launch page drawing the mark in the window's middle at
 * the kept size (no media rule; read in the launch page itself). 700 x 500 is short enough for the start card to rise
 * (its block kept whole inside its pane), so there the card's mark and the launch's are not one rectangle by design;
 * the swap's run compares them in a window where they are. Both starts get a display of
 * 1440 x 900 (`SCREEN`): headless Chromium's own is 1 x 1, and a new window is made no larger than the display's work
 * area (measured: a window made 700 x 500 read 1 x 1), so the size made could not be read otherwise.
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
async function launchRun() {
  const { root, env } = runEnv();                                            // the run's own, for both starts
  const held = heldBack(env);                                                // the backend, its address held back
  const one = await runElectron({ ...env, ADE_SHELL_BACKEND: held, E2E_MODE: 'launch' }, [SCREEN]);  // the first start
  const first = reportOf(one.out);                                           // its report
  const file = keptFile(root);                                               // what it left
  const two = await runElectron({ ...env, ADE_SHELL_BACKEND: held, E2E_MODE: 'again' }, [SCREEN]);  // the second
                                                                             // start, same folders, held back too
  await new Promise((done) => setTimeout(done, 1000));                       // reaped
  const second = reportOf(two.out);                                          // its report
  const name = PRODUCT.name;                                                 // the title's forms
  const checks = launchChecks({ one, first, file, two, second, name, bad: classified(root).bad });
  const notes = [`launch, the pages: ${JSON.stringify({ launchPages: first.launchPages, statuses: first.statuses })}`,
    `launch, the inner sizes: ${JSON.stringify({ launch: first.launchInner, page: first.pageInner,
      window: first.windowSizes, again: second.launchInner })}`,              // the launch page's and the page's
    `launch, the mark: ${JSON.stringify({ card: first.cardMark, kept: file && file.kept.mark,
      drawn: second.launchMark })}`];                                         // the page's, the file's, the next start's
  if (checks.some(([, ok]) => !ok)) notes.push(`launch, the reports: ${JSON.stringify([first, second, file])}`,
    `launch, electron's standard error, its end:\n${(one.err + two.err).replace(ADDRESSES, '<an address>')}`);
  return { checks, notes, root };                                            // for `main`
}

/** @param {object} r the two starts, their reports and the file between @returns {Array} the launch's checks */
function launchChecks(r) {
  const { one, first, file, two, second, name } = r;                         // read
  const kept = file ? file.kept : {};                                        // the file's fields
  return [
    ['launch: electron ended with code 0, twice', one.code === 0 && two.code === 0, `codes ${one.code} ${two.code}`],
    ['launch: while the address is held back, ONE window, shown, on the launch page, no page loaded',
      first.launchShown === true && first.heldBack === true, JSON.stringify([first.launchShown, first.heldBack])],
    ['launch: its first frame on the default ground', first.launchGround === '#20282a', `${first.launchGround}`],
    ['launch: then the page, ready, in that same window', first.ready === true && first.sameWindow === true, ''],
    ['launch: adeHost has its thirteen calls and the kept look', first.host === HOST_CALLS, `${first.host}`],
    ['launch: windowState answers the system frame (no display), not fullscreen',
      first.windowState === '{"frame":"system","fullscreen":false}', `${first.windowState}`],
    ['launch: a good look is kept', first.look === true, `${first.look}`],
    ['launch: the title takes «<name>, 2 need you», refuses an address, takes the name back',
      JSON.stringify(first.titles) === JSON.stringify([name, `${name}, 2 need you`, `${name}, 2 need you`, name]),
      JSON.stringify(first.titles)],
    ['launch: window.json, mode 600, holds the size dragged to and the look',
      Boolean(file) && file.mode === '600' && kept.width === 700 && kept.height === 500 && kept.ground === '#112233'
      && kept.bar === 40, JSON.stringify([file && file.mode, kept])],
    ['launch: the next start opens at that size, on that ground', JSON.stringify(second.size) === '[700,500]'
      && second.launchGround === '#112233', JSON.stringify([second.size, second.launchGround, second.area])],
    ...markChecks(first, kept, second),                                      // the page's mark, kept and drawn again
    ['launch: every recorded pid is gone, both starts', alive(one.pids).length === 0 && alive(two.pids).length === 0, ''],
    ['launch: no file of Electron\'s outside <data>/<slug>/shell', r.bad.length === 0, JSON.stringify(r.bad)],
  ];
}

/**
 * The mark: kept through a later look without one, with its viewport (the record unchanged); the next launch page
 * places it in the window's middle at the kept size, with no media rule; at that size its mark box IS that middle; and
 * the start card the first start drew there stood whole inside its cell (the terminal's place) and its pane.
 * @param {object} first the first start's report @param {object} kept the file's fields @param {object} second the
 *   second start's report
 * @returns {Array} the four checks
 */
function markChecks(first, kept, second) {
  const card = first.cardMark || {};                                         // the mark the page drew at 700 x 500
  const m = kept.mark || {};                                                 // as kept
  const half = m.size / 2;                                                   // around the middle
  const place = `.mark{position:absolute;overflow:visible;left:calc(50% - ${half}px);top:calc(50% - ${half}px);`
    + `width:${m.size}px;height:${m.size}px}`;                               // the one place, at the kept size
  const style = second.launchStyle || '';                                    // the next launch page's rules
  const drawn = second.launchMark || {};                                     // its mark's box, as drawn there
  const middle = drawn.inner ? [drawn.inner[0] / 2 - half, drawn.inner[1] / 2 - half, m.size, m.size].map(Math.round)
    : null;                                                                  // the window's middle at the kept size
  const block = first.cardBlock || {};                                       // the start card at 700 x 500
  const inside = (a, b) => Boolean(a && b) && a[0] >= b[0] - 0.5 && a[1] >= b[1] - 0.5 && a[2] <= b[2] + 0.5
    && a[3] <= b[3] + 0.5;                                                   // whole inside, 0.5 px each side
  return [
    ['launch: after the page\'s look with the card\'s mark and the run\'s look without one, window.json holds the mark '
      + 'with its viewport', Number.isInteger(m.w) && Number.isInteger(m.h) && JSON.stringify(m) === JSON.stringify(card),
    JSON.stringify([card, kept.mark])],
    ['launch: the next launch page places the mark in the window\'s middle at the kept size, with no media rule',
      Number.isInteger(m.size) && style.includes(place) && !style.includes('@media (min-width'),
      JSON.stringify([place, style])],
    ['launch: in a window of that size the launch page\'s mark box IS the window\'s middle at the kept size',
      JSON.stringify(drawn.inner) === JSON.stringify([m.w, m.h]) && JSON.stringify(drawn.mark) === JSON.stringify(middle),
      JSON.stringify([drawn, middle])],
    ['launch: at 700 x 500 the start card stood whole inside its cell and its pane',
      inside(block.card, block.cell) && inside(block.cell, block.pane), JSON.stringify(block)],
  ];
}

/** @param {Object<string, string>} env a run's environment @returns {string} its backend's command, asleep `HOLD_S` first */
function heldBack(env) {
  return JSON.stringify(['/usr/bin/sh', '-c', `sleep ${HOLD_S}; exec "$0" "$@"`, ...JSON.parse(env.ADE_SHELL_BACKEND)]);
}

/**
 * The swap: two starts over the same folders, each address held back, the window's frames recorded from the launch
 * page through the page (`entry.js`'s `swap`, `swap.js`): the first with no kept mark (the launch page's mark in the
 * window's middle at 64 px), the second in a window of the size the first kept its card's mark in (the launch page's
 * mark in the middle at the kept size; that window is large enough for the card's mark to stand there too). Every
 * frame the page paints holds the mark; with the kept mark at its size it stands at one place in the
 * launch page, the page's layer and the card. What the window shows between the two documents (the frames before the
 * page's first paint), the first start's move to the card and each start's runs of frames are printed, never gating.
 * `E2E_FRAMES_DIR=<folder>` writes four frames of each start there; `E2E_FRAMES_HOW=poll` records by `capturePage`.
 * @returns {Promise<{checks: Array, notes: string[], root: string}>} its checks and what to print
 */
async function swapRun() {
  const { root, env } = runEnv();                                            // the run's own, for both starts
  const pass = Object.fromEntries(['E2E_FRAMES_DIR', 'E2E_FRAMES_HOW'].filter((n) => process.env[n])
    .map((n) => [n, process.env[n]]));                                       // a picture run's, given through
  const start = (tag) => runElectron({ ...env, ...pass, ADE_SHELL_BACKEND: heldBack(env), E2E_MODE: 'swap',
    E2E_FRAMES_TAG: tag }, [SCREEN]);                                        // one start, its address held back
  const one = await start('first');                                          // no kept mark
  const two = await start('again');                                          // the first's mark, at its size
  await new Promise((done) => setTimeout(done, 1000));                       // reaped
  const [first, second] = [reportOf(one.out), reportOf(two.out)];            // their reports
  const checks = swapChecks(one, first, two, second);                        // N5
  const said = (name, r) => `swap, ${name}: ${JSON.stringify({ launch: r.launchMark, card: r.cardMark, layer: r.layer,
    ...(r.swap || {}), error: r.error })}`;                                  // what the window showed
  const notes = [said('no kept mark', first), said('the kept mark at its size', second)];
  if (checks.some(([, ok]) => !ok)) notes.push(`swap, electron's standard error, its end:\n${(one.err + two.err)
    .replace(ADDRESSES, '<an address>')}`);                                  // never an address
  return { checks, notes, root };                                            // for `main`
}

/** @param {object} one the first start @param {object} first its report @param {object} two the second start
 *  @param {object} second its report @returns {Array} the swap's checks */
function swapChecks(one, first, two, second) {
  const [a, b] = [first.swap || {}, second.swap || {}];                      // the two summaries
  const m = (second.launchMark || {}).mark || [];                            // the launch page's mark, as drawn
  const layer = second.layer || {};                                          // the page's layer's place
  const [launch, drawn] = [{ x: m[0], y: m[1], size: m[2] }, { x: parseFloat(layer.x), y: parseFloat(layer.y),
    size: parseFloat(layer.size) }];                                         // in CSS px
  const near = (p, q) => Boolean(p && q) && ['x', 'y', 'size'].every((k) => Math.abs(p[k] - q[k]) <= 1);  // ±1 px
  const recorded = (s) => Boolean(s.pre && s.page) && s.before > 0 && s.page.frames > 0;  // both sides of the swap
  const onePlace = recorded(b) && JSON.stringify(b.page.at) === '["both"]'
    && b.pre.at.every((at) => at === 'both' || at === 'none');               // never elsewhere
  return [
    ['swap: electron ended with code 0, twice', one.code === 0 && two.code === 0, `codes ${one.code} ${two.code}`],
    ['swap: frames recorded before the navigation and from the page\'s first paint, both starts',
      recorded(a) && recorded(b), JSON.stringify([a.count, a.page, b.count, b.page, first.error, second.error])],
    ['swap: no kept mark: no frame of the page without the mark', recorded(a) && a.page.none === 0, JSON.stringify(a.page)],
    ['swap: the kept mark at its size: no frame of the page without the mark', recorded(b) && b.page.none === 0,
      JSON.stringify(b.page)],
    ['swap: the kept mark at its size: one place in the launch page, the page\'s layer and the card (±1 px), every '
      + 'frame\'s mark there', near(launch, second.cardMark) && near(drawn, second.cardMark) && onePlace,
    JSON.stringify([launch, drawn, second.cardMark, b.pre && b.pre.at, b.page && b.page.at])],
  ];
}

/**
 * The real change, opt-in, NOT gating: `E2E_REAL_CHANGE=<n> node test/e2e/run.js` runs it n times and
 * nothing else. Each run starts the whole app (the shell and the fake app, its child) inside a private network
 * namespace (`unshare --map-current-user -n`, no root), where the entry adds ONE address to the loopback at the first
 * load's 30th module request (`entry.js`, `CHANGE_AT`): a real `net::ERR_NETWORK_CHANGED`, nothing cancelled; each
 * run under its own bound. The page's console does not show the failed files, and the entry may not set a second
 * listener: «the shell loaded again» (a second load) is the sign that a file of the page failed.
 * It prints each run, then in how many the shell loaded again (a file failed) and in how many the page ended ready.
 * @param {number} n the runs
 * @returns {Promise<number>} 0 when every run ended ready
 */
async function realChange(n) {
  const rows = [];                                                           // one a run
  for (let i = 1; i <= n; i += 1) {                                          // one after the other
    const { root, env } = runEnv();                                          // the run's own
    const { code, out, pids } = await runElectron({ ...env, E2E_MODE: 'network' }, [], { bound: CHANGE_BOUND_S,
      inside: NAMESPACE });                                                  // inside its namespace
    await new Promise((done) => setTimeout(done, 1000));                     // reaped
    const report = reportOf(out);                                            // the entry's
    rows.push({ again: (report.statuses || []).length >= 2, ready: report.ready === true });  // the two counts
    console.log(`run ${i}: code ${code}, the address ${report.change || 'never asked'}, the first load's module requests `
      + `${report.modules}, the loads ${JSON.stringify(report.statuses)}, main frames failed `
      + `${JSON.stringify(report.failures)}, renderers gone ${JSON.stringify(report.gone)}, ready ${report.ready === true}, `
      + `alive ${alive(pids).length}`);                                      // what the run showed
    fs.rmSync(root, { recursive: true, force: true });                       // the run's folders go
  }
  const again = rows.filter((r) => r.again).length;                          // the shell loaded again
  const ready = rows.filter((r) => r.ready).length;                          // the page ended ready
  console.log(`real change: ${n} runs; a file failed and the shell loaded again in ${again}; the page ended ready in ${ready}`);
  return ready === n ? 0 : 1;                                                // informative, never a verifier
}

/** Every run, their checks, their lines; the exit code. `E2E_REAL_CHANGE` runs the real change alone. */
async function main() {
  if (!fs.existsSync(PY)) throw new Error(`this tree's interpreter is missing: ${PY}`);  // the fake app needs it
  if (process.env.E2E_REAL_CHANGE) return realChange(Number(process.env.E2E_REAL_CHANGE) || 10);  // opt-in only
  const part = process.env.E2E_RUNS, tools = { PY, SCREEN, alive, reportOf, runElectron, runEnv };
  const runs = part === 'swap' ? [await swapRun()] : part === 'asks' ? await asksRuns(tools)  // one alone
    : part === 'apart' ? await apartRuns(tools)
    : [await pageRun(), await refusalRun(), await firstLoadRun(), await everyLoadRun(), await launchRun(), await swapRun(),
      ...await asksRuns(tools), ...await apartRuns(tools)];
  const checks = runs.flatMap((r) => r.checks);                              // every check
  for (const [name, ok, detail] of checks) console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok ? '' : `: ${detail}`}`);
  for (const run of runs) for (const note of run.notes) console.log(note);   // what each run made and loaded
  for (const run of runs) fs.rmSync(run.root, { recursive: true, force: true });  // the runs' folders go
  const failed = checks.filter(([, ok]) => !ok).length;                      // how many
  console.log(failed ? `e2e: ${failed} of ${checks.length} checks failed` : `e2e: all ${checks.length} checks passed`);
  return failed ? 1 : 0;                                                     // the exit code
}

main().then((code) => { process.exitCode = code; }, (error) => { console.error(error.message); process.exitCode = 2; });
