'use strict';
/**
 * The one module of the shell that names the system it runs on (guard: `tests/guard/rules_shell.py`), the twin of
 * the backend's `ade/adapters/host.py`: the same three names. It is read ONCE, where the shell's real parts are composed
 * (`main.js`, `live()`), and handed on as `d.host`; a check forces it there. Any system that is neither the second host
 * nor the third is the first: today's behaviour stays the first host's.
 */
const LINUX = 'linux';                                                       // the first host, and every one not named
const MACOS = 'macos';                                                       // the second host
const WINDOWS = 'windows';                                                   // the third host
const WORDS = new Map([['darwin', MACOS], ['win32', WINDOWS]]);              // Node's word for each of the two

/** @param {string} platform Node's word for the system @returns {string} the host it is one of; else `LINUX` */
function named(platform) {
  return WORDS.get(platform) || LINUX;                                       // one word each; any other: the first host
}

/** @param {{platform: string}} [proc] the process (a check gives its own) @returns {string} the host it runs on */
function host(proc = process) {
  return named(proc.platform);                                               // read here and nowhere else
}

module.exports = { LINUX, MACOS, WINDOWS, host, named };                     // read by main.js, paths.js and the checks
