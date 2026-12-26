'use strict';
/**
 * The update check and its install: the ONE module of the shell
 * that names the updater, `electron-updater` 6.8.12, and the app's one request to the outside, made only when the page
 * asks (`update_bridge.js`), carrying nothing that names the person or the installation. Everything it needs is
 * injected (the library's loader, the app, the files, the opener, the environment, the clock), so its checks load
 * nothing and start nothing.
 *
 * - **No feed, no request.** The feed is the file the build writes into the resources, `app-update.yml`: a release
 *   build writes the one its repository derives (`…/releases/latest/download`), a test build its loopback one, any
 *   other build none, and then the answer is `off` at once, the library never loaded. Not packaged: `off` too.
 * - **Only an `https:` feed, or a test build's loopback one** (`feedAccepted`). Before the library is loaded, the
 *   feed file is read and the one top-level `url:` line of its `generic` provider is taken, strictly (a plain value,
 *   or one quoted with nothing to escape); the library is loaded only for an `https:` address, or for the form
 *   `http://127.0.0.1:<port>/…`. Anything else (another provider, no url, two, a comment after it, a file that cannot
 *   be read) answers `error` and loads nothing.
 * - **Which package** (`packageOf`): an AppImage only when `APPIMAGE` and `APPDIR` are absolute and this process's
 *   executable lies inside `APPDIR` (both variables are inherited by anything started under ANY AppImage); otherwise,
 *   packaged, a system package: a deb or an rpm, and every package of the second and the third host. The class is
 *   constructed here: `AppImageUpdater`, or for a package that is only ever CHECKED the one all the library's updaters
 *   share, `AppUpdater`: it asks the feed (`latest-linux.yml`, `latest-mac.yml`, `latest.yml`: the library's names, by
 *   the system) and can install nothing. Never the library's own choice: it reads `package-type`, possibly another
 *   target's, and on the second host it takes hold of the system's own updater, which wants a signature we do not have.
 * - **Its settings**: no automatic download, no install at quit, no downgrade, no pre-release, no differential
 *   download (a plain file server answers no ranges), no logger; the header `x-user-staging-id` is dropped from every
 *   request and no id is made (the library would keep a random one in `<userData>/.updaterId`), proven on a real build
 *   (probed).
 * - **`check(listener)`**: `off`, `none`, `available` with the version (and `page: true` where `install()` would only open
 *   the release's page, so that the line's word promises no more: `pageOnly`), `installed` with the version (the one this
 *   run already installed: never offered again until the app ends), or `error` with words; 30 s with no answer is `error`
 *   (the library's own timeout never fires under Electron) and the next check builds a new updater; a second call while
 *   one runs answers the first's. The listener of the latest check gets the install's `{percent}`.
 * - **`install()`**, only after an `available`: a system package never downloads (installing needs root, which the app
 *   never asks for): the release's page (`releasePage`: the repository's `…/releases/latest` when `product.json` names
 *   a repository, of its one form only; with none, `homepage`, only an `https:` address not under `.invalid`) is
 *   opened and the answer is `page`, whatever the opener does. An AppImage whose file is gone or whose folder is not
 *   writable takes the same path, before any download. Else the library downloads and verifies the file (no progress
 *   for 30 s: cancelled), the file must be the feed's AppImage entry, and the replace is the shell's own
 *   (`replace.js`): never the library's `install` or `quitAndInstall`. After the rename the answer is `installed` with
 *   the version, and nothing else is done: no relaunch, no quit, no change of the environment; the running app goes on
 *   as it was, and the new version runs from the app's next start (a relaunched AppImage
 *   cannot mount itself under FUSE). A second call while one runs answers the first's; one called during a check
 *   waits for it; one for the version already installed downloads nothing.
 */
const fs = require('node:fs');                                               // the feed file, the AppImage
const path = require('node:path');                                           // the resources, the folder
const { repositoryAddresses } = require('./product');                        // the repository's one form
const replace = require('./replace');                                        // the copy and the rename
const words = require('./words');                                            // every sentence said

const FEED = 'app-update.yml';                                               // written by the build, read by the library
const BOUND_S = 30;                                                          // a check's answer; a download's progress
const STAGING = 'x-user-staging-id';                                         // the library's per-installation header
const APPIMAGE_FILE = /\.appimage$/i;                                        // the feed's AppImage entry, by its name
// The loopback form is what makes a test feed: `packaging/build.py --feed` writes only it, and no other marker of a
// test build exists in the package (a release build carries no feed at all, or an `https:` one)
const TEST_FEED = /^http:\/\/127\.0\.0\.1:([0-9]{1,5})\/[^\s@#?]*$/;  // the build's own `FEED`, to the letter
const VALUE = String.raw` (?:'([^'\s]+)'|"([^"\\\s]+)"|([^'"\s][^\s]*))$`;         // plain, or quoted with nothing to escape

/** @returns {object} the library itself: loaded only when there is a feed, and only here */
function loadLibrary() {
  return require('electron-updater');                                        // the one place it is named
}

/**
 * @param {{packaged: boolean, env: Object<string, string|undefined>, execPath: string}} p how this process runs
 * @returns {string} `source`, `appimage` or `system`
 */
function packageOf({ packaged, env, execPath }) {
  if (!packaged) return 'source';                                            // a development run, the checks
  const dir = env.APPDIR;                                                    // set by an AppImage's runtime
  const { isAbsolute, resolve } = path.posix;                                // an AppImage is the first system's: so are its paths
  const ours = typeof dir === 'string' && isAbsolute(dir) && typeof env.APPIMAGE === 'string'
    && isAbsolute(env.APPIMAGE) && `${resolve(execPath)}/`.startsWith(`${resolve(dir)}/`);
  return ours ? 'appimage' : 'system';                                       // inherited values cannot make it true
}

/**
 * @param {string} url `product.json`'s `homepage`
 * @param {string} [repository] `product.json`'s `repository`
 * @returns {?string} with a repository named: its latest release's page when it is of its one form, else null; with
 *   none: the home page when it is `https:` and not under the reserved `.invalid`, else null
 */
function releasePage(url, repository = '') {
  if (typeof repository === 'string' && repository.trim()) {                 // a repository named: it decides
    const named = repositoryAddresses(repository);                           // its form, or nothing
    return named ? named.page : null;                                        // never the home page in its place
  }
  try {
    const parsed = new URL(url);                                             // an address, or it throws
    const host = parsed.hostname.toLowerCase().replace(/\.$/, '');           // `x.INVALID.` is a placeholder too
    return parsed.protocol === 'https:' && host !== 'invalid' && !host.endsWith('.invalid') ? url : null;
  } catch (error) {
    return null;                                                             // empty or not an address
  }
}

/**
 * @param {object} info the feed's update information
 * @returns {?object} its first AppImage entry (as the library picks it), with a checksum
 */
function appImageEntry(info) {
  const files = Array.isArray(info && info.files) ? info.files : [];         // what the feed lists
  return files.find((f) => f && typeof f.url === 'string' && typeof f.sha512 === 'string'
    && APPIMAGE_FILE.test(fileName(f.url))) || null;                         // by the name it would land under
}

/** @param {string} url a feed entry's address @returns {string} the name it lands under (the library's basename) */
function fileName(url) {
  const last = url.split(/[?#]/)[0].split('/').pop();                        // the path's last segment
  try { return decodeURIComponent(last); } catch (error) { return last; }    // as the library decodes it
}

/**
 * @param {string} text the feed file's text
 * @param {string} key a top-level key (`provider`, `url`)
 * @returns {?string} its one value; null when the key is absent, given twice, or written in another form
 */
function topValue(text, key) {
  const lines = text.split(/\r?\n/).filter((line) => line.startsWith(`${key}:`));  // at the top level: no indent
  const match = lines.length === 1 ? new RegExp(`^${key}:${VALUE}`).exec(lines[0]) : null;  // the whole line
  return match ? (match[1] || match[2] || match[3]) : null;                 // the value the YAML reader reads
}

/**
 * @param {string} text the feed file's text, as the build wrote it
 * @returns {boolean} its provider is `generic` and its address `https:` or the loopback test form
 */
function feedAccepted(text) {
  const url = topValue(text, 'provider') === 'generic' ? topValue(text, 'url') : null;  // the generic provider's only
  const test = url === null ? null : TEST_FEED.exec(url);                   // a test build's loopback feed
  if (test) return Number(test[1]) >= 1 && Number(test[1]) <= 65535;         // a real port
  try {
    const parsed = new URL(url);                                             // an address, or it throws
    return url.startsWith('https://') && parsed.protocol === 'https:' && parsed.hostname !== ''
      && parsed.username === '' && parsed.password === '';                   // https, a host, no credentials
  } catch (error) {
    return false;                                                            // no url, or not an address
  }
}

/** @param {object} s the state @returns {string} the feed file's text, or nothing when it cannot be read */
function feedText(s) {
  try {
    return String(s.o.fsys.readFileSync(path.join(s.o.resourcesPath, FEED), 'utf8'));  // the resources' copy
  } catch (error) {
    return '';                                                               // refused below, like any other form
  }
}

/** @param {string} text words @returns {{state: string, error: string}} the error answer */
function failed(text) {
  return { state: 'error', error: text };                                    // never a stack, never an address
}

/**
 * The shell's updates.
 * @param {object} o what it needs: `app` (`isPackaged`), `resourcesPath`, `env` (read, never changed), `execPath`,
 *   `homepage`, `repository`, `openExternal(url)`; optionally `load` (the library's loader), `fsys`, `timers`,
 *   `replace`, `boundS`
 * @returns {{check: function(function=): Promise<object>, install: function(): Promise<object>}} the two calls
 */
function create(o) {
  const s = { o: { load: loadLibrary, fsys: fs, timers: { setTimeout, clearTimeout }, replace, boundS: BOUND_S,
    execPath: process.execPath, ...withoutUndefined(o) },                    // a collaborator left out: the default
  updater: null, lib: null, checking: null, installing: null, available: null, installed: null, listener: null,
  onProgress: null };                                                        // `installed`: the version this run put in
  s.kind = packageOf({ packaged: Boolean(s.o.app.isPackaged), env: s.o.env, execPath: s.o.execPath });  // once
  return { check: (listener) => check(s, listener), install: () => install(s) };  // the bridge's two calls
}

/** @param {object} o options @returns {object} those given a value */
function withoutUndefined(o) {
  return Object.fromEntries(Object.entries(o).filter(([, value]) => value !== undefined));  // an absent one: the default
}

/**
 * @param {object} s the state
 * @param {function=} listener the page's listener for the install's progress (the latest check's is kept)
 * @returns {Promise<object>} `off`, `none`, `available` or `error`
 */
function check(s, listener) {
  if (typeof listener === 'function') s.listener = listener;                 // the latest check's
  if (!s.checking) s.checking = asked(s).finally(() => { s.checking = null; });  // one at a time
  return s.checking;                                                         // a second call: the first's
}

/** @param {object} s the state @returns {Promise<object>} one check's answer */
async function asked(s) {
  if (s.kind === 'source' || !s.o.fsys.existsSync(path.join(s.o.resourcesPath, FEED))) return { state: 'off' };
  let updater = null;                                                        // made at the first check
  try { updater = made(s); } catch (error) { return failed(words.UPDATE_UNREACHABLE); }  // a broken install
  s.available = null;                                                        // until this check says so
  const answer = await bounded(s, () => updater.checkForUpdates());          // 30 s at most
  if (answer.late) { s.updater = null; return failed(words.updateNoAnswer(s.o.boundS)); }  // a new one next time
  if (answer.error) return failed(words.UPDATE_UNREACHABLE);                 // whatever the cause: never its text
  const result = answer.value;                                               // the library's
  if (!result || !result.updateInfo) return { state: 'off' };                // the library is not active here
  if (!result.isUpdateAvailable) return { state: 'none' };                   // nothing newer
  s.available = result.updateInfo;                                           // for the install
  const version = String(result.updateInfo.version);                         // a semver the library parsed
  if (version === s.installed) return { state: 'installed', version };       // never offered twice
  return { state: 'available', version, ...(pageOnly(s) ? { page: true } : {}) };  // what a press would do, told before it
}

/**
 * @param {object} s the state
 * @returns {boolean} this package installs nothing itself, it opens the release's page: every one but an AppImage that can
 *   be replaced where it lies (a system package needs root; the app replaces nothing on the two other systems)
 */
function pageOnly(s) {
  return s.kind !== 'appimage' || !replaceable(s.o.fsys, s.o.env.APPIMAGE);  // the one rule of the check and the install
}

/**
 * The updater, constructed once for this package, with its settings.
 * @param {object} s the state
 * @returns {object} the updater
 */
function made(s) {
  if (s.updater) return s.updater;                                           // already made
  if (!feedAccepted(feedText(s))) throw new Error('the feed is neither https: nor the loopback test form');  // unloaded
  const lib = s.o.load();                                                    // only now, with an accepted feed
  const updater = s.kind === 'appimage' ? new lib.AppImageUpdater() : new lib.AppUpdater();  // never the automatic one
  updater.logger = null;                                                     // nothing logged
  updater.autoDownload = false;                                              // the check only checks
  updater.autoInstallOnAppQuit = false;                                      // never at quit
  updater.allowDowngrade = false;                                            // never older
  updater.allowPrerelease = false;                                           // set from the version by the library
  updater.disableDifferentialDownload = true;                                // one plain download
  const merged = updater.computeFinalHeaders.bind(updater);                  // the library's own merge
  updater.computeFinalHeaders = (headers) => { const out = merged(headers); delete out[STAGING]; return out; };
  updater.stagingUserIdPromise = { value: Promise.resolve(null) };           // no id read or written
  updater.isUserWithinRollout = () => true;                                  // a staged release never asks for one
  updater.on('download-progress', (p) => progress(s, p));                    // the install's progress
  s.lib = lib;                                                               // its token class
  s.updater = updater;                                                       // kept
  return updater;                                                            // for the check
}

/**
 * @param {object} s the state
 * @param {function(): Promise} start the library's call
 * @returns {Promise<{value?: *, error?: *, late?: boolean}>} its result, its failure, or the bound passed
 */
function bounded(s, start) {
  return new Promise((done) => {
    const timer = s.o.timers.setTimeout(() => done({ late: true }), s.o.boundS * 1000);  // the bound
    Promise.resolve().then(start).then((value) => { s.o.timers.clearTimeout(timer); done({ value }); },
      (error) => { s.o.timers.clearTimeout(timer); done({ error }); });      // never an unhandled rejection
  });
}

/** @param {object} s the state @param {object} p the library's progress: the watch reset, the page told */
function progress(s, p) {
  if (s.onProgress) s.onProgress();                                          // the stall's clock starts again
  if (!s.listener) return;                                                   // no page asked
  try { s.listener({ percent: Math.floor(Number(p && p.percent) || 0) }); } catch (error) { /* a page gone */ }
}

/** @param {object} s the state @returns {Promise<object>} the install's answer; a second call while one runs: the first's */
function install(s) {
  if (!s.installing) {                                                       // none under way
    s.installing = installing(s).finally(() => { s.installing = null; });   // one at a time, then free again
  }
  return s.installing;                                                       // the first's
}

/** @param {object} s the state @returns {Promise<object>} `error`, `page` or `installed` with the version */
async function installing(s) {
  if (s.checking) await s.checking;                                          // a check under way first
  const info = s.available;                                                  // the latest check's
  if (!info) return failed(words.UPDATE_NOT_CHECKED);                        // never without one
  const version = String(info.version);                                      // the one offered
  if (version === s.installed) return { state: 'installed', version };       // already in place: nothing fetched
  if (pageOnly(s)) return page(s);                                           // asked again: a folder may have changed since
  const target = s.o.env.APPIMAGE;                                           // the file this app runs from
  const entry = appImageEntry(info);                                         // the feed's AppImage
  if (!entry) return failed(words.UPDATE_NOT_ENTRY);                         // nothing to download
  const got = await downloaded(s);                                           // verified by the library
  if (got.error) return failed(got.error);                                   // stalled or failed
  if (fileName(got.file || '') !== fileName(entry.url)) return failed(words.UPDATE_NOT_ENTRY);  // another file
  try {
    await s.o.replace.replaceVerified({ source: got.file, target, sha512: entry.sha512 });  // copied, compared, renamed
  } catch (error) {
    return failed(words.UPDATE_NOT_REPLACED);                                // the running app goes on whole
  }
  s.installed = version;                                                     // in place for the next start
  return { state: 'installed', version };                                    // and nothing else is done
}

/**
 * @param {object} fsys the file system
 * @param {string} file `APPIMAGE`
 * @returns {boolean} the file is there and its folder writable (a rename needs the folder only)
 */
function replaceable(fsys, file) {
  try {
    if (!fsys.statSync(file).isFile()) return false;                         // moved, or never a file
    fsys.accessSync(path.dirname(file), fs.constants.W_OK);                  // the folder takes a new entry
    return true;                                                             // replaceable
  } catch (error) {
    return false;                                                            // gone or read-only
  }
}

/**
 * The release's page in the desktop's browser, when this build names one.
 * @param {object} s the state
 * @returns {object} `page` with the address, or `error`
 */
function page(s) {
  const url = releasePage(s.o.homepage, s.o.repository);                     // the repository's, or the home page
  if (!url) return failed(words.UPDATE_NO_PAGE);                             // never opened
  Promise.resolve().then(() => s.o.openExternal(url)).catch(() => {});       // whatever the opener does
  return { state: 'page', url };                                             // said to the page
}

/**
 * The library's download, its progress watched: no progress for the bound cancels it.
 * @param {object} s the state
 * @returns {Promise<{file?: string, error?: string}>} the downloaded file, or the words
 */
function downloaded(s) {
  const token = new s.lib.CancellationToken();                               // the library's
  const { setTimeout: later, clearTimeout: clear } = s.o.timers;             // the clock
  return new Promise((done) => {
    let watch = null;                                                        // the stall's timer
    const end = (answer) => { clear(watch); s.onProgress = null; done(answer); };  // once
    s.onProgress = () => { clear(watch); watch = later(stalled, s.o.boundS * 1000); };  // armed again
    const stalled = () => { end({ error: words.UPDATE_STALLED }); token.cancel(); };  // said, then stopped
    s.onProgress();                                                          // armed at the start
    Promise.resolve().then(() => s.updater.downloadUpdate(token)).then(      // verified by its sha512
      (files) => end({ file: Array.isArray(files) ? files[0] : null }),      // the AppImage's path
      () => end({ error: token.cancelled ? words.UPDATE_STALLED : words.UPDATE_DOWNLOAD_FAILED }));
  });
}

module.exports = { BOUND_S, FEED, appImageEntry, create, feedAccepted, packageOf, releasePage };  // main.js, the checks
