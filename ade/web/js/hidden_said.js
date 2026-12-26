// After a session was hidden, one line at the foot says how it comes back, with the press that brings it back: `add the
// missing tests is hidden: h, then ↵, brings it back`, then «undo». Whichever way it was hidden (`d`, a trash, a row's
// menu, all of them at once), `js/api` tells of it (`ade:hidden`); one whose own window its person closed was hidden by
// the backend: it was out, it left the list, and the history has it. Several hidden while the line stands are counted
// in it, and «undo» then brings back the last hidden, one at each press: each comes back selected and open, as from the
// history, and only one session is woken at a time. It is news and wants to be seen, so it is in the accent on a faint
// ground of it, never orange, which is «needs you». It stays 8 s, waits while the pointer or the focus is on it, then
// goes by itself, as every message does (`js/message_moves`). It lies over the foot, where the quick commands stand when they are open, as tall as they
// (centre.css): nothing in the window moves for it and no session changes its size. A key does not end it: the next
// `d` adds to it. No way back is promised where the CLI cannot open a session again, and no key is named that would be
// typed into the session (the keys in a terminal). This page's own: nothing is kept.
import { sendCommand } from "./api.js";                              // the one way out
import { chordWord, refused, say } from "./keymenu.js";              // a key as drawn; a refusal, in words
import { where } from "./keys_here.js";                              // whose the keys are
import { control, icon, span } from "./look.js";                     // the look's small builders
import { comes, goes } from "./message_moves.js";                    // how a message comes and goes
import { isOut } from "./own_window.js";                             // whether a session is in a window of its own
import { getState } from "./store.js";                               // the last push
import { tell } from "./told.js";                                    // the line a screen reader hears

const STAYS_MS = 8000;                                               // how long it stands
const CLOSED_MS = 30000;                                             // its stop may take a while after the window went
const rows = new Map();                                              // a row's key → the row, as last pushed
const out = new Map();                                               // a row's key → its last moment in its own window
const line = { el: null, words: null, undo: null };                  // built once
let hidden = [];                                                     // [{row, left}], the last hidden last
let timer = null;                                                    // its time, or null

/**
 * Build the line once, hidden, in `#app`; hear each hide.
 * @param {HTMLElement} root the `#app` element
 */
export function mount(root) {
  const el = line.el = document.createElement("div");               // over the foot (centre.css)
  el.className = "hidden-line"; el.hidden = true;                    // nothing at rest
  line.words = span("hidden-words");                                 // cut with `…` where the window is narrow
  line.undo = control("undo", "Bring it back", undo);                // the press
  line.undo.classList.add("hidden-undo");                            // named for the sheets and the checks
  line.undo.tabIndex = 0;                                            // for whoever cannot point at it
  line.undo.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  line.undo.addEventListener("keydown", (event) => {                 // pressed by a key, as a button is
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); event.stopPropagation(); undo(); }
  });
  el.append(icon("rotate-ccw-clock"), line.words, line.undo);        // the history's own sign, where it went
  for (const kind of ["pointerenter", "focusin"]) el.addEventListener(kind, () => stay(false));  // it waits
  for (const kind of ["pointerleave", "focusout"]) el.addEventListener(kind, () => stay(true));  // its time anew
  document.addEventListener("ade:hidden", (event) => added(event.detail));  // by any way
  for (const kind of ["focusin", "focusout"]) document.addEventListener(kind, draw);  // the keys moved: other words
  root.append(el);                                                   // out of the flow
}

/**
 * Keep the rows by key (by the time a hide is answered its row may have left), and forget a hidden one that is back.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  for (const row of state.rows) rows.set(row.key, row);              // as they are now
  const listed = new Set(state.rows.map((row) => row.key));          // what the list has
  for (const one of hidden) one.left = one.left || !listed.has(one.row.key);  // it was seen to go
  closed(state, listed);                                             // a window of its own that its person closed
  const still = hidden.filter((one) => !(one.left && listed.has(one.row.key)));  // not brought back meanwhile
  if (still.length !== hidden.length) { hidden = still; draw(); }    // from the history, or here
}

/**
 * A session that was in a window of its own and left the list: hidden, if the history has it (or it was deleted).
 * @param {object} state `model/state.State`
 * @param {Set<string>} listed the keys the list has now
 */
function closed(state, listed) {
  const now = Date.now();                                            // this push
  for (const key of listed) if (isOut(state, key)) out.set(key, now);  // still there
  for (const [key, at] of out) {
    if (now - at > CLOSED_MS) out.delete(key);                       // back in the list since: a hide says itself
    if (listed.has(key) || !out.delete(key)) continue;               // nothing left
    if (hidden.some((one) => one.row.key === key)) continue;         // said already
    const { source, session_id: id } = rows.get(key);                // as the history names it
    sendCommand("history").then((answer) => {                        // what is hidden now
      if (answer.ok && answer.result.some((one) => one.session_id === (source ? `${source}/${id}` : id))) added([key]);
    });
  }
}

/**
 * Sessions were hidden: one more in the line, or a line of them; its time begins again.
 * @param {string[]} keys the rows' keys
 */
function added(keys) {
  const fresh = keys.map((key) => rows.get(key)).filter(Boolean);    // as last drawn
  if (!fresh.length) return;                                         // none that this page knew
  if (line.el.hidden) hidden = [];                                   // a new line, not the last one's
  const listed = new Set((getState() ? getState().rows : []).map((row) => row.key));  // the push may have come before
  hidden = [...hidden.filter((one) => !keys.includes(one.row.key)), ...fresh.map((row) => ({
    row, left: !listed.has(row.key) }))];                            // each once, the last hidden last
  shown();                                                           // drawn, for its time
  tell(`${line.words.textContent}${line.undo.hidden ? "" : ", or press undo"}`);  // and heard, once
}

/** The line drawn, whole, its time from now. */
function shown() {
  const comesNow = line.el.hidden;                                   // it was not there
  line.el.hidden = !hidden.length;                                   // nothing hidden: no line
  draw();                                                            // its words
  if (comesNow && !line.el.hidden) comes(line.el, "bottom");
  stay(!line.el.matches(":hover, :focus-within"));                   // unless it is being read
}

/**
 * Its time: from now, or held.
 * @param {boolean} runs its 8 s begin; else it stays
 */
function stay(runs) {
  if (!hidden.length) return;                                        // it is on its way out: nothing to read
  clearTimeout(timer);                                               // one at a time
  timer = runs && !line.el.hidden ? setTimeout(leave, STAYS_MS) : null;
}

/** It goes, the way it came. */
function leave() {
  clearTimeout(timer);                                               // its time is over, or cut short
  timer = null;
  goes(line.el, "bottom");
  line.el.hidden = true; hidden = [];                                // what it said is over
}

/** The words for what is hidden now, and the press where there is one to bring back. */
function draw() {
  if (!line.el || line.el.hidden) return;                            // nothing stands there
  if (!hidden.length) return leave();                                // all of them are back
  const state = getState(), last = hidden[hidden.length - 1].row, one = hidden.length === 1;  // the newest
  const key = where() === "list" ? chordWord(state.keys, "page:history") : "";  // `h`, where it works
  const back = Boolean(last.session_id && last.resume_line);         // its CLI can open it again
  const how = one ? back && key && `${key}, then ↵, brings it back` : key && `${key} lists them`;  // true ones alone
  const words = `${one ? `${last.name} is hidden` : `${hidden.length} sessions are hidden`}${how ? `: ${how}` : ""}`;
  if (line.words.textContent !== words) line.words.textContent = line.words.title = words;  // when it changed
  line.undo.hidden = !back;                                          // no promise it cannot keep
  line.undo.textContent = one ? "undo" : "undo the last";            // one comes back at a press
  const hint = `Bring back: ${last.name}`;                           // which
  if (line.undo.title !== hint) { line.undo.title = hint; line.undo.setAttribute("aria-label", hint); }
}

/** The press: the last one hidden is back at its place, selected and open, as from the history; a refusal is said. */
function undo() {
  const one = hidden.pop();                                          // the newest
  if (!one) return;                                                  // pressed twice
  const { source, session_id: id } = one.row;                        // as the history names it
  sendCommand("restore", { session_id: source ? `${source}/${id}` : id }).then((answer) => {
    if (!answer.ok) say(refused("restore", answer.error));           // said, and still in the history
  });
  if (hidden.length) shown(); else leave();                          // the next, or nothing more
}
