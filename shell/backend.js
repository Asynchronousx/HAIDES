'use strict';
/**
 * The one module of the shell that starts the backend, as its child (`ade/shell_mode.py` holds the contract). Which
 * command: packaged, `<resources>/backend/ade --shell`, on the third host `<resources>/backend/<slug>.exe --shell`
 * (its program is the command a person types there, and shows its name in the system's list of tasks); both are the
 * contract with the packaging (`packaging/systems.py`); from source, the environment variable `ADE_SHELL_BACKEND`, a
 * JSON array of the command's words used exactly as given; from source with no such array, nothing is started (a guess
 * would start the real backend, which runs the person's login shell and then `claude`).
 *
 * Where it stands: packaged, in the folder `main.js` gives (the app's own data folder), never in the one the window was
 * started from: the third host looks for a program in the current folder first, and a program standing in a folder
 * keeps it from being removed there. From source, where the shell stands. It has no console window of its own there.
 *
 * Its streams: standard input is a pipe the shell holds open (closing it is the backend's polite end); standard output
 * and standard error are drained for the child's whole life (a full pipe would stop the backend). Output is read by
 * lines across chunks; a last piece with no line end is never a line. Of standard error only the last 4 KB are kept.
 *
 * Its lines: the FIRST `ADDRESS <url>` is the window's load and decides the page's origin, so it is checked first
 * (`ownAddress`: http, 127.0.0.1, a port, one path segment); anything else, or none within 60 s, ends the child
 * (`onEnd`). A later `ADDRESS` only shows the window (`onShow`), except the answer to `ask()` (a line `address` written
 * to the child when the page is lost), which is loaded. `LOSING <n>` says how many sessions would lose something if the
 * child ended now (`losing()`; none until the first such line, none once it has ended). `NEED_YOU <n>` says how many
 * wait for the person (`onNeedYou`, 0 once it has ended). `APART <json>` lists the windows there are to be for single
 * sessions (`onApart`), `RAISE <json>` names the one to bring to the front, '' the main one (`onRaise`); `gone(id)`
 * writes back that one is gone, `hide(id)` that its person closed it. Every other line is ignored.
 * Nothing an address carries is ever said (`say` hears the kind of a line, never its text).
 *
 * Its end: on its own, `onEnd` hears how (made on the child's `close`, or on its `error` when it never started; exit
 * code 3 before any address is «another runs»). At quit, `stop()`: standard input closed, 5 s, then the terminate
 * signal, 2 s, then the kill; a signal only while the child has neither an exit code nor a signal code.
 */
const childProcess = require('node:child_process');                          // the child
const path = require('node:path');                                           // the packaged command's path
const { StringDecoder } = require('node:string_decoder');                    // a character split across chunks
const { WINDOWS } = require('./host');                                       // the third host's name
const { VARIABLE } = require('./words');                                     // the variable's name, said and read

const FOLDER = 'backend';                                                    // the contract's folder under resources
const PROGRAM = 'ade';                                                       // its program, but on the third host
const SHELL_FLAG = '--shell';                                                // the backend's mode for a shell
const PREFIX = 'ADDRESS ';                                                   // the line that brings an address
const LOSING = /^LOSING (\d{1,6})$/;                                         // the one that says what an end would cost
const NEED_YOU = /^NEED_YOU (\d{1,6})$/;                                     // the one that says how many wait
const APART = 'APART ';                                                      // the windows of single sessions
const RAISE = 'RAISE ';                                                      // the one to bring to the front
const REQUEST = 'address\n';                                                 // asks for an address
const ANOTHER_RUNS = 3;                                                      // `launcher.ANOTHER_RUNS`
const BOUNDS = { firstS: 60, answerS: 5, politeS: 5, termS: 2 };             // the first address; an answer; the quit
const STDERR_KEPT = 4096;                                                    // bytes of standard error kept, at most
const LINE_MAX = 65536;                                                      // a line longer than this is dropped
const CLOSE_AFTER_EXIT_MS = 1000;                                            // a stream a grandchild holds open
const ADDRESSES = /ADDRESS \S+|http:\/\/127\.0\.0\.1:\d+\S*/g;               // never shown, even from standard error

/**
 * The backend's command.
 * @param {{packaged: boolean, resourcesPath?: string, env: Object<string, string|undefined>, host?: string,
 *   slug?: string}} where how the app runs; the host (none: the first); the product's slug, the program's name there
 * @returns {{argv: ?string[]}} the command's words; `argv` null from source with no JSON array of words named
 */
function command({ packaged, resourcesPath, env, host, slug }) {
  const program = host === WINDOWS ? `${slug}.exe` : PROGRAM;                // what the packaging put there
  if (packaged) return { argv: [path.join(resourcesPath, FOLDER, program), SHELL_FLAG] };  // the variable is ignored
  let words = null;                                                          // the variable's array, when it is one
  try { words = JSON.parse(env[VARIABLE] || ''); } catch (error) { words = null; }  // unset or not JSON: none
  const fine = Array.isArray(words) && words.length > 0                      // a command, at least its program
    && words.every((word) => typeof word === 'string' && word.length > 0);   // each word plain text
  return { argv: fine ? words : null };                                      // used exactly as given, or nothing
}

/**
 * The backend's own page, or null: `http:`, host `127.0.0.1`, a port, a path of exactly one segment (the one-time
 * code), and nothing else (no user part, no query, no fragment).
 * @param {string} text what followed `ADDRESS `
 * @returns {?URL} the parsed address
 */
function ownAddress(text) {
  let url = null;                                                            // parsed, when it parses
  try { url = new URL(text); } catch (error) { return null; }                // not an address at all
  const segment = /^\/[^/]+$/.test(url.pathname);                            // `/<code>`, nothing more
  const plain = !url.username && !url.password && !url.search && !url.hash;  // nothing around it
  return url.protocol === 'http:' && url.hostname === '127.0.0.1' && url.port !== '' && segment && plain ? url : null;
}

/** The backend as a child: started once, read for its whole life, ended once. */
class Backend {
  /**
   * @param {object} o the collaborators
   * @param {string[]} o.argv the command (`command`'s)
   * @param {Object<string, string>} o.env the child's environment (the shell's own)
   * @param {string} [o.cwd] the folder it stands in; the shell's own when left out
   * @param {function} [o.spawn] `child_process.spawn` (a check gives its own)
   * @param {{setTimeout: function, clearTimeout: function}} [o.timers] the clock (a check gives its own)
   * @param {object} [o.bounds] `BOUNDS` (a check may shorten them)
   * @param {function(string): void} [o.say] hears the kind of what happened, never an address
   * @param {function(string, string): void} o.onFirst the first address and its origin: the window's load
   * @param {function(): void} o.onShow a later address: show the window, load nothing
   * @param {function(object[]): void} [o.onApart] the windows of single sessions: `{id, title, width?, height?}` each
   * @param {function(string): void} [o.onRaise] the id of the one to bring to the front; '': the main window
   * @param {function(number): void} [o.onNeedYou] how many sessions wait for the person, each time it is said; 0 at the
   *   child's end, however it came
   * @param {function(object): void} o.onEnd an end the shell did not ask for: `{kind, code, signal, error, stderr}`,
   *   kind `another`, `ended`, `no-address` or `bad-address`
   */
  constructor(o) {
    const given = Object.fromEntries(Object.entries(o).filter(([, value]) => value !== undefined));  // left out: the default
    this.o = { spawn: childProcess.spawn, timers: { setTimeout, clearTimeout }, bounds: BOUNDS, say: () => {},
      onApart: () => {}, onRaise: () => {}, onNeedYou: () => {}, ...given }; // nobody listens
    this.origin = null;                                                      // the first address's, once it came
    this.buffer = '';                                                        // a line not ended yet
    this.skipping = false;                                                   // inside a line too long to keep
    this.kept = '';                                                          // the end of standard error
    this.exited = false;                                                     // the process ended
    this.closed = false;                                                     // its streams too (or given up on)
    this.over = false;                                                       // `onEnd` was heard, or a stop asked
    this.pending = null;                                                     // an `ask()` waiting for its line
    this.stopping = null;                                                    // `stop()`'s promise, once asked
    this.lost = 0;                                                           // sessions that its end would cost now
    this.timer = null;                                                       // the first address's bound
  }

  /** Start the child; its streams are read from now on. */
  start() {
    const { spawn, env, cwd, argv, timers, bounds } = this.o;                // the collaborators
    const where = cwd ? { env, cwd } : { env };                              // its environment, its folder when given
    this.decoders = [new StringDecoder('utf8'), new StringDecoder('utf8')];  // output, error
    try {
      this.child = spawn(argv[0], argv.slice(1), { ...where, stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
                                                                             // no shell, as given; no console window
    } catch (error) {                                                        // refused at once (a bad argument)
      this.child = null;                                                     // nothing runs
      return this.failed(error);                                             // said as an end
    }
    const child = this.child;                                                // read below
    child.on('error', (error) => this.failed(error));                        // never started, or a signal failed
    child.on('exit', (code, signal) => this.exitedWith(code, signal));       // the process ended
    child.on('close', () => this.closedNow());                               // its streams too
    child.stdin.on('error', () => {});                                       // a write to an ended child: nothing
    child.stdout.on('data', (chunk) => this.read(chunk));                    // drained, by lines
    child.stderr.on('data', (chunk) => this.keep(chunk));                    // drained, its end kept
    for (const stream of [child.stdout, child.stderr]) stream.on('error', () => {});  // a broken stream: nothing
    this.timer = timers.setTimeout(() => this.early('no-address'), bounds.firstS * 1000);  // the first address's bound
    this.o.say('started');                                                   // the kind only
  }

  /** @returns {boolean} the child runs: started, with neither an exit code nor a signal code */
  running() {
    const c = this.child;                                                    // may be none
    return Boolean(c) && c.pid !== undefined && !this.exited && c.exitCode === null && c.signalCode === null;
  }

  /** @returns {boolean} its end would cost a session something: said by itself, and it still runs */
  losing() {
    return this.lost > 0 && this.running() && !this.stopping;                // one that has ended costs nothing more
  }

  /** @returns {string} the kept end of standard error, every address in it replaced */
  stderr() {
    return this.kept.replace(ADDRESSES, '<an address>');                     // never an address, even from there
  }

  /**
   * Ask the child for a fresh address (the page was lost): the next own `ADDRESS` line of the same origin within
   * 5 s, or null (none came, the child does not run). One question at a time: a second call gets the same answer.
   * @returns {Promise<?string>} the address to load
   */
  ask() {
    if (this.pending) return this.pending.promise;                           // already asked
    if (!this.running() || this.stopping) return Promise.resolve(null);      // a write to an ended child: a no-op
    const pending = {};                                                      // the question
    pending.promise = new Promise((done) => { pending.done = done; });       // answered once
    pending.timer = this.o.timers.setTimeout(() => this.answer(null), this.o.bounds.answerS * 1000);  // the bound
    this.pending = pending;                                                  // the next own line answers it
    try { this.child.stdin.write(REQUEST); } catch (error) { this.answer(null); }  // written, or no answer
    this.o.say('asked');                                                     // the kind only
    return pending.promise;                                                  // for the window
  }

  /**
   * End the child: its standard input closed (its clean stop), 5 s, the terminate signal, 2 s, the kill.
   * @returns {Promise<void>} once the child ended (at once when it does not run)
   */
  stop() {
    if (this.stopping) return this.stopping;                                 // asked already
    this.over = true;                                                        // no `onEnd` from now on
    this.o.timers.clearTimeout(this.timer);                                  // no bound left
    this.answer(null);                                                       // no question left
    if (!this.running() || this.closed) return (this.stopping = Promise.resolve());  // nothing to end
    this.stopping = new Promise((done) => { this.stopped = done; });         // resolved at the child's end
    try { this.child.stdin.end(); } catch (error) { /* already closed */ }   // the polite end
    const { timers, bounds } = this.o;                                       // the clock
    this.quitTimer = timers.setTimeout(() => {                               // past the backend's own 3 s
      this.signal('SIGTERM');                                                // the terminate signal
      this.quitTimer = timers.setTimeout(() => this.signal('SIGKILL'), bounds.termS * 1000);  // then the kill
    }, bounds.politeS * 1000);
    this.o.say('stopping');                                                  // the kind only
    return this.stopping;                                                    // for the quit
  }

  /** @param {string} name a signal, sent only to a child that runs */
  signal(name) {
    if (!this.running()) return;                                             // ended: its pid may be another's now
    try { this.child.kill(name); } catch (error) { /* gone meanwhile */ }    // sent
    this.o.say(name);                                                        // the kind only
  }

  /** @param {Buffer} chunk a piece of standard output: whole lines are read, the rest waits for its end */
  read(chunk) {
    this.buffer += this.decoders[0].write(chunk);                            // after what came before
    let at = this.buffer.indexOf('\n');                                      // the first line's end
    while (at !== -1) {                                                      // each whole line
      const line = this.buffer.slice(0, at).replace(/\r$/, '');              // without its end
      this.buffer = this.buffer.slice(at + 1);                               // the rest
      if (this.skipping) this.skipping = false;                              // the end of a line too long: dropped
      else this.line(line);                                                  // read
      at = this.buffer.indexOf('\n');                                        // the next one
    }
    if (this.buffer.length > LINE_MAX) { this.buffer = ''; this.skipping = true; }  // an endless line: never grown
  }

  /** @param {string} text one line of standard output */
  line(text) {
    const cost = LOSING.exec(text);                                          // what its end would cost
    if (cost) this.lost = Number(cost[1]);                                   // the last word counts
    const waits = NEED_YOU.exec(text);                                       // who waits for the person
    if (waits) this.o.onNeedYou(Number(waits[1]));                           // for the app's icon
    if (!this.over && this.origin !== null) this.windows(text);              // a session's own window, perhaps
    if (!text.startsWith(PREFIX) || this.over) return;                       // the launcher's own lines; or ending
    const url = ownAddress(text.slice(PREFIX.length));                       // checked before anything
    if (this.origin === null) return this.first(url);                        // the window's load
    if (this.pending && url && url.origin === this.origin) return this.answer(url.href);  // the asked address
    this.o.say('later-address');                                             // the kind only
    this.o.onShow();                                                         // shown, never loaded
  }

  /** @param {string} text a line that may be about the windows of single sessions; anything misshapen is ignored */
  windows(text) {
    const kind = [APART, RAISE].find((one) => text.startsWith(one));         // which of the two
    if (!kind) return;                                                       // another line
    let said = null;                                                         // what it holds
    try { said = JSON.parse(text.slice(kind.length)); } catch (error) { return; }  // not this contract's
    if (kind === RAISE && typeof said === 'string') this.o.onRaise(said);    // one id
    const whole = (one) => Boolean(one) && typeof one.id === 'string' && one.id !== '' && typeof one.title === 'string';
    if (kind === APART && Array.isArray(said) && said.every(whole)) this.o.onApart(said);  // all of them
  }

  /** @param {string} id the window of a single session that is gone, or could not be made: the backend is told */
  gone(id) {
    if (!this.running() || this.stopping) return;                            // everything goes
    try { this.child.stdin.write(`closed ${JSON.stringify(id)}\n`); } catch (error) { /* ended */ }  // one line
  }

  /** @param {string} id the window of a single session that its person closed: the backend puts it in the history */
  hide(id) {
    if (!this.running() || this.stopping) return;                            // everything goes
    try { this.child.stdin.write(`hide ${JSON.stringify(id)}\n`); } catch (error) { /* ended */ }  // one line
  }

  /** @param {?URL} url the first address, checked */
  first(url) {
    this.o.timers.clearTimeout(this.timer);                                  // it came
    if (!url) return this.early('bad-address');                              // not the backend's own page
    this.origin = url.origin;                                                // every rule of the page compares to it
    this.o.say('first-address');                                             // the kind only
    this.o.onFirst(url.href, url.origin);                                    // the window's load
  }

  /** @param {?string} url the asked address, or null: the question is over */
  answer(url) {
    const pending = this.pending;                                            // the question, if any
    if (!pending) return;                                                    // none
    this.pending = null;                                                     // answered once
    this.o.timers.clearTimeout(pending.timer);                               // its bound
    pending.done(url);                                                       // to the window
  }

  /** @param {Buffer} chunk a piece of standard error: drained, only its end kept */
  keep(chunk) {
    this.kept = (this.kept + this.decoders[1].write(chunk)).slice(-STDERR_KEPT);  // the last few KB
  }

  /** @param {string} kind an end the shell decides (`no-address`, `bad-address`): the child ended, then said */
  early(kind) {
    if (this.over) return;                                                   // said already
    this.o.say(kind);                                                        // the kind only
    this.stop().then(() => this.o.onEnd({ kind, code: null, signal: null, error: null, stderr: this.stderr() }));
  }

  /** @param {Error} error the child's error: an end when it never started */
  failed(error) {
    if (this.child && this.child.pid !== undefined) return this.o.say('error');  // a signal that failed: nothing more
    this.exited = true;                                                      // it never ran
    this.end({ code: null, signal: null, error: error.code || error.name });  // said at once: no exit may follow
  }

  /** The process ended: its streams are given a moment to close (a grandchild may hold one open). */
  exitedWith(code, signal) {
    this.exited = true;                                                      // no signal from now on
    this.exitCode = code;                                                    // kept for the message
    this.exitSignal = signal;                                                // the same
    this.o.timers.setTimeout(() => this.closedNow(), CLOSE_AFTER_EXIT_MS);   // in case `close` never comes
  }

  /** The child's streams closed after its end: the stop resolves, or its end is said. */
  closedNow() {
    if (this.closed) return;                                                 // once
    this.closed = true;                                                      // nothing more will come
    const code = this.child ? this.child.exitCode : null;                    // as Node read it
    const signal = this.child ? this.child.signalCode : null;                // the same
    this.end({ code: this.exitCode ?? code, signal: this.exitSignal ?? signal, error: null });  // said, or the stop's
  }

  /** @param {{code: ?number, signal: ?string, error: ?string}} how how the child ended */
  end(how) {
    this.o.timers.clearTimeout(this.timer);                                  // no bound left
    this.o.timers.clearTimeout(this.quitTimer);                              // no signal left to send
    this.answer(null);                                                       // no question left
    this.o.onNeedYou(0);                                                     // nobody waits in what is gone
    if (this.stopped) this.stopped();                                        // the asked stop is done
    if (this.over) return;                                                   // asked, or said already
    this.over = true;                                                        // once
    const kind = how.code === ANOTHER_RUNS && this.origin === null ? 'another' : 'ended';  // launcher.ANOTHER
    this.o.say(kind);                                                        // the kind only
    this.o.onEnd({ kind, ...how, stderr: this.stderr() });                   // the window says it
  }
}

module.exports = { BOUNDS, PREFIX, REQUEST, STDERR_KEPT, Backend, command, ownAddress };
