'use strict';
/**
 * Stand-ins shared by the shell's Node checks: a clock that moves only when told, a child process that does only what
 * the check makes it do, a recording `spawn`, and the one writing of a path that every made-up disk keeps. Nothing here
 * starts a process or waits for real time.
 */
const { EventEmitter } = require('node:events');                             // the child's and the streams' events
const fs = require('node:fs');                                               // one file, for its mode
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // how this system joins a path

/**
 * A path as the made-up disks write it, `/` between its parts, whichever way this system joined them: a check's disk and
 * what it expects of it are then written once, and are the same on each system.
 * @param {string} file a path as the window's code made it
 * @returns {string} `/data/haides/shell/window.json`
 */
const slashed = (file) => String(file).split(path.sep).join('/');            // the same text where `/` is the system's own

/**
 * A file's mode as this system keeps it: the one asked for; on the third system, whose files have none, what it says of
 * every file that may be written.
 * @param {number} mode `0o600`
 * @returns {number} the mode of a real file that was given it
 */
function keptMode(mode) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'mode-'));            // of its own
  const file = path.join(folder, 'file');                                    // in it
  fs.writeFileSync(file, '');                                                // made
  fs.chmodSync(file, mode);                                                  // given it
  const kept = fs.statSync(file).mode & 0o777;                               // read back
  fs.rmSync(folder, { recursive: true });                                    // gone
  return kept;                                                               // to compare with
}

/** A clock whose timers run only when `advance` passes their time. */
class FakeClock {
  constructor() {
    this.now = 0;                                                            // milliseconds since the start
    this.timers = new Map();                                                 // id → {at, fn}
    this.next = 1;                                                           // the next id
    this.setTimeout = (fn, ms) => { const id = this.next++; this.timers.set(id, { at: this.now + ms, fn }); return id; };
    this.clearTimeout = (id) => { this.timers.delete(id); };                 // a timer cancelled
  }

  /** @param {number} ms move the time on, running each timer due, in time order */
  advance(ms) {
    const end = this.now + ms;                                               // where the time stops
    for (;;) {                                                               // until no timer is due
      const due = [...this.timers].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
      if (!due) break;                                                       // none left before the end
      this.timers.delete(due[0]);                                            // run once
      this.now = due[1].at;                                                  // at its time
      due[1].fn();                                                           // its work
    }
    this.now = end;                                                          // the time asked for
  }
}

/** A child's standard input: records what is written; a write after its end fails as an ended child's does. */
class FakeStdin extends EventEmitter {
  constructor() { super(); this.writes = []; this.ended = false; this.broken = false; }

  write(text) {
    if (this.broken) { this.emit('error', Object.assign(new Error('write EPIPE'), { code: 'EPIPE' })); return false; }
    this.writes.push(String(text));                                          // kept for the check
    return true;                                                             // written
  }

  end() { this.ended = true; }                                               // the polite end
}

/** A child process that does only what the check makes it do. */
class FakeChild extends EventEmitter {
  /** @param {{pid?: number}} [o] `pid` undefined: a child that never started */
  constructor(o = {}) {
    super();
    this.pid = 'pid' in o ? o.pid : 4242;                                     // a made-up pid
    this.exitCode = null;                                                    // running
    this.signalCode = null;                                                  // running
    this.signals = [];                                                       // what `kill` was asked
    this.stdin = new FakeStdin();                                            // the parent's line
    this.stdout = new EventEmitter();                                        // its output
    this.stderr = new EventEmitter();                                        // its errors
  }

  kill(name) { this.signals.push(name); return true; }                      // recorded, nothing ends

  /** @param {string|Buffer} text a piece of standard output */
  out(text) { this.stdout.emit('data', Buffer.isBuffer(text) ? text : Buffer.from(text)); }

  /** @param {string} text a piece of standard error */
  err(text) { this.stderr.emit('data', Buffer.from(text)); }

  /** End with `code` (or `signal`): `exit`, then `close`, as Node does. */
  end(code, signal = null) {
    this.exitCode = signal ? null : code;                                    // as Node sets them
    this.signalCode = signal;                                                // the same
    this.stdin.broken = true;                                                // its input is gone
    this.emit('exit', this.exitCode, signal);                                // the process
    this.emit('close', this.exitCode, signal);                               // then its streams
  }
}

/**
 * A `spawn` that hands out `child` and records each call.
 * @param {FakeChild} child the child to hand out
 * @returns {function & {calls: Array}} the stand-in
 */
function fakeSpawn(child) {
  const spawn = (file, args, options) => { spawn.calls.push({ file, args, options }); return child; };
  spawn.calls = [];                                                          // every call
  return spawn;                                                              // given to the module
}

module.exports = { FakeChild, FakeClock, FakeStdin, fakeSpawn, keptMode, slashed };  // read by the checks
