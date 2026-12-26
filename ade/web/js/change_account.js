// The account's name over the session in front (`js/whose` draws it), as a control: pressed, it opens a menu under it
// with the accounts of that CLI, and the one chosen goes on with the session's whole conversation (the command `carry`:
// the session is stopped here and started there, in the same row). It is a control only where that can be: the CLI
// offers it (`carry`, `js/sources`: asked of the source, never of a name), another account of it is there, and the
// session is one of the app's that does not move just now; anywhere else the words are plain words.
// In the menu each account has its name, or its CLI's with its number; the one in use is ticked and a press on it only
// closes the menu; one that nobody is signed in to says so, and a press on it opens its own sign-in in the pane.
// A session at work, at a question, or with helpers at work is moved by two presses: the first says, under the account
// that was pressed, which session it is, what happens to it and what the next press does; the second within `WAIT_MS`
// sends. What is refused, or was taken back, is said on the message line.
import { openLogin } from "./account_login.js";                      // a CLI's own sign-in, in the pane
import { many } from "./aloud.js";                                   // how many, in words
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { ends } from "./hide_words.js";                              // whether a stop cuts something short
import { done, say } from "./keymenu.js";                            // the message line
import { icon, span } from "./look.js";                              // the tick; dim words
import * as popup from "./popup_menu.js";                            // the menu itself
import { grouped, offers, properName, shortName } from "./sources.js";        // the accounts, and what each is called
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // what is heard at once
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const RUNS = "\u25d0";                                               // a helper at work, as the strip marks it
const NAME = 28;                                                     // letters of a session's name in that sentence
const s = { el: null, open: false, session: null, armed: null, undo: null, timer: 0,  // the words; the menu, whose;
  keyboard: false, keys: false };                                    // opened by a key; the move it began goes on
                                                                     // a first press, and what takes its words back

/**
 * The accounts that the session in front can go on with: those of its CLI, its own among them.
 * @param {object} state `model/state.State`
 * @param {object} row the session in front, `model/state.RowState`
 * @returns {object[]} in the accounts' order; [] where there is nothing to choose
 */
export function choices(state, row) {
  const source = row.source ?? "", able = (one) => offers(state, "carry", one.id);  // what each CLI says of itself
  const own = (state.sources || []).find((one) => one.id === source);  // whose it is
  if (!own || !able(own) || !row.actions.includes("hide") || row.kind !== "background") return [];  // not from here
  const all = grouped(state.sources).filter((one) => one.cli === own.cli && able(one) && one.lacks !== "program");
  return all.length > 1 ? all : [];                                  // one alone: nothing to press
}

/**
 * Make the words a control.
 * @param {HTMLElement} el the words, `#whose`
 */
export function dress(el) {
  el.classList.add("opens");                                         // clis.css, accent.css
  el.tabIndex = 0;                                                   // a stop of Tab
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  el.addEventListener("click", () => open(el, false));               // under the pointer: no line lit
  el.addEventListener("keydown", (event) => onKey(el, event));       // before the page's key map
  if (s.keys) queueMicrotask(() => {                                 // the row stands again: once these are in the line
    if (document.activeElement === document.body) el.focus();        // where the keys were, unless they went elsewhere
    s.keys = false;
  });
}

/**
 * What a reader is told of it: a button that opens a menu, by the account's whole name.
 * @param {HTMLElement} el the words
 * @param {object} state `model/state.State`
 * @param {string} [source] the account of the session in front
 */
export function name(el, state, source) {
  const whole = properName(state, source).replace(" \u00b7 ", ", ");  // its CLI, then the account
  write(el, { role: "button", "aria-haspopup": "menu", "aria-expanded": s.open && s.el === el,
    "aria-label": `${whole}: change account` });                     // the same in both forms
}

/**
 * Follow a push: the menu of a session that left, or that cannot move any more, closes.
 * @param {HTMLElement|null} el the words as they are now
 * @param {object} state `model/state.State`
 */
export function follow(el, state) {
  if (!s.open || (el === s.el && state.view.selected === s.session)) return;  // as it was
  popup.close();                                                     // its accounts are another's
}

/**
 * Open the menu under the words.
 * @param {HTMLElement} el the words
 * @param {boolean} keyboard by a key: its first line lit
 */
function open(el, keyboard) {
  const state = getState(), row = state.rows.find((one) => one.key === state.view.selected);  // as last pushed
  const all = row ? choices(state, row) : [];                        // as they are at the press
  if (!all.length) return;                                           // it left meanwhile
  const box = el.getBoundingClientRect();                            // where the words stand
  const gap = parseFloat(getComputedStyle(el).getPropertyValue("--s4")) || 0;  // under them, at the zoom
  const asks = all.some((one) => stops(state, row, one.id));         // room for a sentence, from the start
  popup.open(all.map((one) => line(state, row, one)), { x: box.left, y: box.bottom + gap }, {  // left edges on one line
    keyboard, kind: asks ? "accounts asks" : "accounts", name: "Change account", onClose: closed,
  });
  Object.assign(s, { el, keyboard, open: true, session: row.key });  // after: the close before forgot its own
  el.classList.add("on");                                            // lit while it is open
  write(el, { "aria-expanded": true });
}

/**
 * The menu closed, whatever closed it: a first press is forgotten with it.
 */
function closed() {
  clearTimeout(s.timer);                                             // nothing waits any more
  if (s.el) { s.el.classList.remove("on"); write(s.el, { "aria-expanded": false }); }  // the words as at rest
  Object.assign(s, { el: null, open: false, session: null, armed: null, undo: null });
}

/**
 * One account's line.
 * @param {object} state the push it is drawn from
 * @param {object} row the session
 * @param {object} one the account, `model/source_state.SourceState`
 * @returns {object} an entry of `js/popup_menu`
 */
function line(state, row, one) {
  const label = shortName(state, one.id), named = properName(state, one.id);  // in the menu; in a sentence
  if (one.id === (row.source ?? "")) {                               // the one in use
    return { label, end: icon("check"), said: `${label}, in use`, run: () => {} };  // its press only closes the menu
  }
  if (one.lacks === "login") {                                       // nobody is signed in to it
    return { label, end: span("popup-dim", "signed out"), said: `${label}, signed out: opens its sign-in`,
      run: async () => say(await openLogin(one.id)) };               // refused: its words
  }
  const hint = `Goes on with ${named}, with the whole conversation`;
  return { label, hint, stay: true, run: (_relabel, under) => goOn(row, one.id, {
    first: under,                                                    // under its line, until that is over
    close: () => { s.keys = s.keyboard; popup.close(); } }) };       // by a key: the focus comes back to the words
}

/**
 * A press on another account of the session's CLI, here or under the person icon: the session goes on with it, at once,
 * or by a second press where something is cut short.
 * @param {object} row the session, `model/state.RowState`
 * @param {string} source the account's id
 * @param {{first: function(string): void, close: function(): void}} at says what a first press found, "" once that is
 *   over; closes what was pressed in, the focus back where it was
 */
export function goOn(row, source, { first, close }) {
  const now = getState(), one = `${source} ${row.key}`, said = s.armed === one;  // at the press: a turn ends
  const cuts = stops(now, now.rows.find((other) => other.key === row.key) ?? row, source);  // or begins
  if (cuts && !said) return void arm(one, cuts, first);              // its first press
  disarm();                                                          // done with
  close();
  move(row, source, properName(now, source), said);                  // what is under way may be cut short, as said
}

/**
 * What a move of the session cuts short, for a first press: which session, what happens to it, what the next press
 * does. Helpers at work are not taken along.
 * @param {object} state `model/state.State`
 * @param {object} row the session in front
 * @param {string} source the account it would go on with
 * @returns {string} "" where nothing is under way: one press is enough
 */
function stops(state, row, source) {
  const long = row.name.length > NAME, name = long ? `${row.name.slice(0, NAME - 1).trimEnd()}…` : row.name;  // the name
  const goes = `goes on with ${shortName(state, source)}. Press again.`;  // alone is cut, never the rest
  const helpers = state.panels.strip.filter((one) => one.mark === RUNS).length;  // those of the session in front
  if (helpers) return `«${name}» and ${many(helpers, "helper")} are at work: they stop here, and only the session ${goes}`;
  if (!ends(row)) return "";                                         // at rest
  return `«${name}» ${row.tone === "orange" ? "waits for your answer" : "is at work"}: it stops here and ${goes}`;
}

/**
 * A first press on an account: it is said what the second one stops, and of any other one no more.
 * @param {string} one the account and the session
 * @param {string} cuts the words
 * @param {function(string): void} first says them where it was pressed; "": as before
 */
function arm(one, cuts, first) {
  disarm();                                                          // another line's is forgotten
  Object.assign(s, { armed: one, undo: () => first("") });           // waiting for its second
  first(cuts); tell(cuts);                                           // heard at once, not at the next arrow
  s.timer = setTimeout(disarm, WAIT_MS);                             // left alone
}

/**
 * A first press forgotten, and its words taken back.
 */
export function disarm() {
  const { undo } = s;                                                // whose words
  clearTimeout(s.timer);                                             // nothing waits any more
  Object.assign(s, { armed: null, undo: null });
  if (undo) undo();
}

/**
 * The session goes on with another account, to the end of the move.
 * @param {object} row the session, `model/state.RowState`
 * @param {string} source the account's id
 * @param {string} named the account, in a sentence
 * @param {boolean} stop what is under way in it may be cut short
 */
async function move(row, source, named, stop) {
  const answer = await sendCommand("carry", { session: row.key, source, stop });  // answered when it is over
  if (answer.ok) done(`«${row.name}» goes on with ${named}`);        // it took a while: another may be in front
  else say(answer.error);                                            // it is here as it was, and why
}

/**
 * ↵ or Space on the words opens the menu, Esc gives the keys back to the pane; every other key is the page's (`js/keys`).
 * @param {HTMLElement} el the words
 * @param {KeyboardEvent} event the key
 */
function onKey(el, event) {
  if (!["Enter", " ", "Escape"].includes(event.key)) return;         // not its own
  event.preventDefault();                                            // the key map leaves a taken key alone
  if (event.key === "Escape") return void document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));
  open(el, true);                                                    // its first account lit
}
