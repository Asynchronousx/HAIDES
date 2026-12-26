'use strict';
/**
 * The process tree, read from /proc, for the shell's checks: every pid under a root recorded WHILE it runs (a walk
 * made after the end finds nothing, even when a grandchild survived re-parented), then each checked gone by its pid
 * and its start time (a pid reused by another process is not the same process). A system that has no such files tells
 * of the root alone, and whether it runs.
 */
const fs = require('node:fs');                                               // /proc

const LISTED = fs.existsSync('/proc/self/stat');                             // this system's processes are files

/**
 * @param {number|string} pid a process
 * @returns {?{ppid: number, start: string}} its parent and its start time, or null when it is gone
 */
function statOf(pid) {
  if (!LISTED) return runs(pid) ? { ppid: 0, start: '' } : null;             // no more than that is known here
  try {
    const text = fs.readFileSync(`/proc/${pid}/stat`, 'utf8');               // `pid (name) state ppid …`
    const fields = text.slice(text.lastIndexOf(')') + 2).split(' ');         // after the name, which may hold spaces
    return { ppid: Number(fields[1]), start: fields[19] };                   // the parent; field 22, the start time
  } catch (error) {
    return null;                                                             // gone
  }
}

/**
 * @param {number} pid a process
 * @returns {boolean} it is there (signal 0 is sent to nobody)
 */
function runs(pid) {
  try { return process.kill(pid, 0); } catch (error) { return error.code === 'EPERM'; }  // somebody else's is there too
}

/**
 * Add the root and every descendant that runs now to `seen` (pid → start time), and each one's command line to
 * `commands` when given (pid → its words joined by spaces).
 * @param {number} root the tree's root
 * @param {Map<number, string>} seen the record, grown
 * @param {Map<number, string>} [commands] the command lines, grown
 * @returns {Map<number, string>} the same record
 */
function record(root, seen, commands) {
  const tree = new Set([root]);                                              // the pids found so far
  const pids = LISTED ? fs.readdirSync('/proc').filter((e) => /^\d+$/.test(e)) : [];  // every process
  const all = pids.map((e) => [Number(e), statOf(e)]);                       // with its parent
  for (let round = 0; round < 8; round += 1) {                               // a few generations deep
    for (const [pid, st] of all) if (st && tree.has(st.ppid)) tree.add(pid); // a child of the tree
  }
  for (const pid of tree) {                                                  // each one
    const st = statOf(pid);                                                  // still there
    if (st && !seen.has(pid)) seen.set(pid, st.start);                       // recorded once
    if (st && commands && !commands.has(pid)) commands.set(pid, commandOf(pid));  // what it runs
  }
  return seen;                                                               // for the check
}

/**
 * @param {number} pid a process
 * @returns {string} its command line, its words joined by spaces ('' when it is gone)
 */
function commandOf(pid) {
  try {
    return fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8').split('\0').join(' ').trim();  // NUL-separated words
  } catch (error) {
    return '';                                                               // gone
  }
}

/**
 * Record a tree every `everyMs` until `stop()`.
 * @param {number} root the tree's root
 * @param {number} [everyMs] how often
 * @returns {{pids: Map<number, string>, commands: Map<number, string>, stop: function(): Map<number, string>}} the
 *   record: pids with their start times, and their command lines
 */
function recorder(root, everyMs = 50) {
  const commands = new Map();                                                // pid → command line
  const pids = record(root, new Map(), commands);                            // at once
  const timer = setInterval(() => record(root, pids, commands), everyMs);    // then often
  return { pids, commands, stop: () => { clearInterval(timer); return pids; } };  // ended by the check
}

/**
 * @param {Map<number, string>} pids a record
 * @returns {number[]} those still running as the same process
 */
function alive(pids) {
  return [...pids].filter(([pid, start]) => { const st = statOf(pid); return st !== null && st.start === start; })
    .map(([pid]) => pid);                                                    // the survivors
}

module.exports = { LISTED, alive, record, recorder, statOf };                // read by the checks
