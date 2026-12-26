'use strict';
/**
 * Stand-ins for Electron's parts in the shell's Node checks: an `app` that records its calls in order, windows and
 * web contents that record what was asked of them and let a check fire their events. Nothing here starts Electron.
 */
const { EventEmitter } = require('node:events');                             // the events a check fires
const { slashed } = require('./fakes');                                      // a path as a made-up disk writes it

/** An `app` that records every call, in order, in `calls` (shared with the other fakes of one check). */
class FakeApp extends EventEmitter {
  /** @param {{calls?: Array, lock?: boolean, packaged?: boolean, switches?: string[]}} [o] the shared record; the
   *   lock's answer; packaged or not; the switches the process was started with, each `name` or `name=value` */
  constructor(o = {}) {
    super();
    this.calls = o.calls || [];                                              // every call, in order
    this.lock = o.lock !== false;                                            // the single-instance lock's answer
    this.isPackaged = Boolean(o.packaged);                                   // run from source by default
    this.readyNow = null;                                                    // resolves `whenReady`
    this.ready = new Promise((done) => { this.readyNow = done; });          // until the check says so
    this.exits = [];                                                         // codes given to `exit`
    this.badges = [];                                                        // numbers given to `setBadgeCount`
    const switches = new Map((o.switches || []).map((s) => [s.split('=')[0], s.split('=').slice(1).join('=')]));
    this.commandLine = { hasSwitch: (name) => switches.has(name),            // as Chromium parsed the command line
      getSwitchValue: (name) => switches.get(name) || '',                    // `name=value`'s value; none: empty
      appendSwitch: (name, value) => { switches.set(name, value); this.calls.push(['appendSwitch', name, value]); } };
  }

  setPath(name, value) { this.calls.push(['setPath', name, value]); }
  setAppUserModelId(id) { this.calls.push(['setAppUserModelId', id]); }
  requestSingleInstanceLock() { this.calls.push(['requestSingleInstanceLock']); return this.lock; }
  whenReady() { this.calls.push(['whenReady']); return this.ready; }
  setBadgeCount(n) { this.badges.push(n); return true; }
  quit() { this.calls.push(['quit']); }
  exit(code) { this.calls.push(['exit', code]); this.exits.push(code); }
  getPath(name) { return `/fake/${name}`; }
}

let lastId = 0;                                                              // Electron numbers its web contents

/** Web contents that record what was asked and keep their handlers. */
class FakeContents extends EventEmitter {
  constructor(calls) {
    super();
    lastId += 1;                                                             // the next number
    this.id = lastId;                                                        // its own: a request names it
    this.calls = calls;                                                      // shared
    this.openHandler = null;                                                 // `setWindowOpenHandler`'s
    this.loaded = [];                                                        // every address loaded
    this.session = new FakeSession(calls);                                   // its session
  }

  setWindowOpenHandler(fn) { this.openHandler = fn; }
  loadURL(url) { this.loaded.push(url); this.calls.push(['loadURL']); return Promise.resolve(); }
  getURL() { return this.loaded[this.loaded.length - 1] || ''; }
  send(channel, data) { (this.sent = this.sent || []).push([channel, data]); }  // to the page, recorded
  isDestroyed() { return false; }                                            // alive while its window is
}

/** A session that keeps its permission handlers and its ONE `onErrorOccurred` listener with its filter. */
class FakeSession {
  constructor(calls) {
    this.calls = calls; this.spell = true; this.languages = ['en-US'];      // as Electron makes it
    this.errors = null;                                                      // `{filter, fn}` once set
    this.webRequest = { onErrorOccurred: (filter, fn) => { this.errors = { filter, fn }; } };  // a second replaces it
  }

  setPermissionRequestHandler(fn) { this.request = fn; }
  setPermissionCheckHandler(fn) { this.check = fn; }
  setDevicePermissionHandler(fn) { this.device = fn; }
  setSpellCheckerEnabled(on) { this.spell = on; }
  setSpellCheckerLanguages(list) { this.languages = list; }
}

/**
 * A `BrowserWindow` class whose instances record their options and calls (`made` holds every one).
 * @param {Array} calls the shared record
 * @returns {function} the class
 */
function fakeWindowClass(calls) {
  const session = new FakeSession(calls);                                    // the default one, of every window
  class FakeWindow extends EventEmitter {
    constructor(options) {
      super();
      if (FakeWindow.refuse && FakeWindow.refuse(options)) throw new Error('refused by the check');  // a making that fails
      this.options = options;                                                // as given
      this.webContents = new FakeContents(calls);                            // its page
      this.webContents.session = session;                                    // shared, as Electron's
      this.destroyed = false;                                                // closed or not
      this.minimized = false;                                                // in the dock or not
      this.maximized = false;                                                // maximised or not
      this.fullscreen = Boolean(options.fullscreen);                         // fullscreen or not
      this.bounds = { x: 0, y: 0, width: options.width || 800, height: options.height || 600 };  // its normal bounds
      this.overlays = [];                                                    // `setTitleBarOverlay`'s, in order
      this.backgrounds = [];                                                 // `setBackgroundColor`'s, in order
      this.signs = [];                                                       // `setOverlayIcon`'s, in order
      this.asked = [];                                                       // show, focus, restore…
      FakeWindow.made.push(this);                                            // for the check
      calls.push(['BrowserWindow']);                                         // in order
    }

    loadURL(url) { return this.webContents.loadURL(url); }
    isDestroyed() { return this.destroyed; }
    isMinimized() { return this.minimized; }
    restore() { this.asked.push('restore'); }
    show() { this.asked.push('show'); }
    focus() { this.asked.push('focus'); }
    isFocused() { return this.focused === true; }                            // the desktop's word, the check's to set
    maximize() { this.asked.push('maximize'); this.maximized = true; }      // its event is the check's to fire
    isMaximized() { return this.maximized; }
    isFullScreen() { return this.fullscreen; }
    setFullScreen(on) { this.asked.push(`fullscreen:${on}`); this.fullscreen = on; }  // its event is the check's
    getNormalBounds() { return { ...this.bounds }; }
    setTitleBarOverlay(o) { this.overlays.push(o); }
    setTitle(title) { this.title = title; }                                  // the switcher's
    setOverlayIcon(picture, words) { this.signs.push([picture, words]); }
    setBackgroundColor(colour) { this.backgrounds.push(colour); }
    close() {                                                                // as Electron: close, then closed
      const event = fakeEvent();                                             // what a listener may hold back
      this.emit('close', event);
      if (!event.prevented) this.destroy();                                  // else the window stays
    }
    destroy() { this.destroyed = true; this.emit('closed'); }                // no `close` event: Electron's own
  }
  FakeWindow.made = [];                                                      // every instance
  FakeWindow.getFocusedWindow = () => FakeWindow.made.find((win) => win.focused) || null;  // the one in front
  FakeWindow.refuse = null;                                                  // a check may make a making throw
  return FakeWindow;                                                         // given to the module
}

/** An event with a recorded `preventDefault`. */
function fakeEvent(fields = {}) {
  const event = { prevented: false, ...fields, get defaultPrevented() { return this.prevented; } };  // and what it carries
  event.preventDefault = () => { event.prevented = true; };                  // recorded
  return event;                                                              // fired by the check
}

/**
 * Electron's `screen`, with a primary display of the work area given.
 * @param {{width: number, height: number}} area the work area's size
 * @returns {{getPrimaryDisplay: function(): object}} the stand-in
 */
function fakeScreen(area) {
  return { getPrimaryDisplay: () => ({ workAreaSize: { ...area } }) };      // the one display
}

/**
 * A file system in memory, as much of `node:fs` as the window's kept file uses; every write and rename recorded in
 * `ops`. An entry is a file's text, or `{folder: true}` for a path that is not a regular file.
 */
class FakeFiles {
  /** @param {Object<string, string|object>} [entries] path → text, or `{folder: true}` */
  constructor(entries = {}) {
    this.entries = new Map(Object.entries(entries));                         // what is there
    this.ops = [];                                                           // writes and renames, in order
  }

  lstatSync(given) {
    const file = slashed(given);                                             // as this disk writes it
    if (!this.entries.has(file)) throw Object.assign(new Error('no such file'), { code: 'ENOENT' });  // as fs does
    const entry = this.entries.get(file);                                    // its content
    const plain = typeof entry === 'string';                                 // a regular file
    return { isFile: () => plain, size: plain ? Buffer.byteLength(entry) : 0 };  // what is read of it
  }

  readFileSync(file) {
    const entry = this.entries.get(slashed(file));                           // its content
    if (typeof entry !== 'string') throw Object.assign(new Error('not a file'), { code: 'EISDIR' });  // as fs does
    return Buffer.from(entry);                                               // its bytes
  }

  writeFileSync(given, text, options) {
    const file = slashed(given);                                             // as this disk writes it
    this.ops.push(['write', file, String(text), options && options.mode]);  // recorded with its mode
    this.entries.set(file, String(text));                                    // there
  }

  renameSync(...given) {
    const [from, to] = given.map(slashed);                                   // as this disk writes them
    this.ops.push(['rename', from, to]);                                     // recorded
    this.entries.set(to, this.entries.get(from));                            // moved whole
    this.entries.delete(from);                                               // gone from there
  }
}

module.exports = { FakeApp, FakeContents, FakeFiles, FakeSession, fakeEvent, fakeScreen, fakeWindowClass };  // read by the checks
