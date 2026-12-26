'use strict';
/**
 * Stand-ins for the update checks: a library with the two classes `updates.js` constructs, whose
 * instances record what was asked and answer what the check tells them; an `app` and a `quit` that record any call
 * (none may come); a file system of four facts (the feed file's text among them: an `https:` feed of the generic
 * provider unless a check gives another); a replace that records its call. The real `electron-updater` is never loaded
 * here (its constructor reaches Electron, which from plain Node downloads a binary).
 */
const { EventEmitter } = require('node:events');                             // the library's events
const { FakeClock, slashed } = require('./fakes');                           // a clock moved by the check; a path as a made-up disk writes it

const APPDIR = '/tmp/.mount_adeX1';                                          // the AppImage's mount, made up
const APPIMAGE = '/home/made/Apps/ade-0.1.0-x86_64.AppImage';               // the file it runs from, made up
const RESOURCES = `${APPDIR}/resources`;                                     // its resources
const FEED = `${RESOURCES}/app-update.yml`;                                  // the feed file
const ENTRY = { url: 'ade-0.1.1-x86_64.AppImage', sha512: 'bmV3', size: 9 };  // the feed's AppImage entry
const INFO = { version: '0.1.1', files: [ENTRY, { url: 'ade_0.1.1_amd64.deb', sha512: 'ZGVi', size: 8 }] };
const DOWNLOADED = '/home/made/.cache/ade-updater/pending/ade-0.1.1-x86_64.AppImage';  // where the library puts it
const FEED_TEXT = 'provider: generic\nurl: https://releases.example.org/ade/\nupdaterCacheDirName: ade-updater\n';  // as built

/** A cancellation token as the library's: `cancel()` fires its handlers. */
class FakeToken extends EventEmitter {
  constructor() { super(); this.cancelled = false; }                         // not yet
  cancel() { this.cancelled = true; this.emit('cancel'); }                   // the download stops
  onCancel(fn) { if (this.cancelled) fn(); else this.once('cancel', fn); }  // as builder-util-runtime's
}

/**
 * A library whose updaters answer from `answers`: `check(updater)` and `download(updater, token)` return promises.
 * @param {object} [answers] `{check, download}`; defaults: an update available; the download done
 * @returns {object} the library, with `made`, `calls` and `loads`
 */
function fakeLibrary(answers = {}) {
  const lib = { made: [], calls: [], loads: 0, CancellationToken: FakeToken };  // what the check reads
  const check = answers.check || (() => Promise.resolve({ isUpdateAvailable: true, updateInfo: INFO }));
  const download = answers.download || (() => Promise.resolve([DOWNLOADED]));
  class Updater extends EventEmitter {
    constructor(kind) {
      super();
      this.kind = kind;                                                      // which class
      this.requestHeaders = null;                                            // as the library's
      this.allowPrerelease = true;                                           // the library sets it from the version
      lib.made.push(this);                                                   // for the check
    }

    set logger(value) { this.loggerSet = value; }                            // recorded
    computeFinalHeaders(headers) { return Object.assign(headers, this.requestHeaders || {}); }  // the library's own
    checkForUpdates() { lib.calls.push(['check', this.kind]); return check(this); }
    downloadUpdate(token) { lib.calls.push(['download', this.kind]); return download(this, token); }
    install() { lib.calls.push(['install']); throw new Error('the library\'s install was called'); }
    quitAndInstall() { lib.calls.push(['quitAndInstall']); throw new Error('quitAndInstall was called'); }
  }
  lib.AppImageUpdater = class extends Updater { constructor() { super('appimage'); } };
  lib.AppUpdater = class extends Updater { constructor() { super('common'); } };  // what all of them share
  for (const own of ['DebUpdater', 'RpmUpdater', 'MacUpdater', 'NsisUpdater']) {  // each would install in its way
    lib[own] = class { constructor() { throw new Error(`${own} was made`); } };
  }
  Object.defineProperty(lib, 'autoUpdater', { get: () => { throw new Error('the automatic choice was asked'); } });
  return lib;                                                                // given through `load`
}

/**
 * The options `updates.create` takes, every collaborator a stand-in that records into `calls`.
 * @param {object} [over] what a check changes: `packaged`, `env`, `execPath`, `files`, `writable`, `homepage`,
 *   `repository`, `lib`, `feed` (the feed file's text; null: it cannot be read)
 * @returns {object} `{o, lib, calls, clock, opened, env, reads}`
 */
function rig(over = {}) {
  const calls = [];                                                          // every step, in order
  const lib = over.lib || fakeLibrary();                                     // the library
  const clock = new FakeClock();                                             // moved by the check
  const files = new Set(over.files || [FEED, APPIMAGE]);                     // what exists
  const writable = over.writable !== false;                                  // the AppImage's folder
  const env = over.env || { APPIMAGE, APPDIR, PATH: `${APPDIR}:${APPDIR}/usr/sbin:/usr/bin` };  // as AppRun sets it
  const opened = [];                                                         // the desktop's browser
  const feed = 'feed' in over ? over.feed : FEED_TEXT;                       // the feed file's text, or unreadable
  const reads = [];                                                          // every file read, in order
  const o = {
    app: { isPackaged: over.packaged !== false, relaunch: (options) => calls.push(['relaunch', options]) },
    resourcesPath: RESOURCES, env, execPath: over.execPath || `${APPDIR}/ade`,
    homepage: 'homepage' in over ? over.homepage : 'https://releases.example.org/ade',
    repository: 'repository' in over ? over.repository : '',                 // none named: the home page's rule
    openExternal: (url) => { opened.push(url); return over.openFails ? Promise.reject(new Error('no browser')) : Promise.resolve(); },
    quit: () => calls.push(['quit']),
    load: () => { lib.loads += 1; calls.push(['load']); return lib; },
    timers: { setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout },
    fsys: {
      existsSync: (file) => files.has(slashed(file)),
      statSync: (file) => { if (!files.has(slashed(file))) throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' }); return { isFile: () => true }; },
      accessSync: () => { if (!writable) throw Object.assign(new Error('EACCES'), { code: 'EACCES' }); },
      readFileSync: (file, encoding) => {                                    // the feed file, wherever it is asked
        reads.push([slashed(file), encoding]);                               // recorded
        if (feed === null || !slashed(file).endsWith('/app-update.yml')) throw Object.assign(new Error('ENOENT'), { code: 'ENOENT' });
        return feed;                                                         // its text
      },
    },
    replace: {
      replaceVerified: async (r) => { calls.push(['replace', r]); if (over.replaceFails) throw new Error('made up'); },
    },
  };
  return { o, lib, calls, clock, opened, env, reads };                       // for the check
}

/** Let every pending promise run. */
async function settle() { for (let i = 0; i < 10; i += 1) await new Promise((done) => setImmediate(done)); }

module.exports = { APPDIR, APPIMAGE, DOWNLOADED, ENTRY, FEED, FEED_TEXT, INFO, RESOURCES, fakeLibrary, rig, settle };
