// The sessions that are out, each in a window of its own (`state.apart`), as the main window's page knows them:
// whether one is, whether its window has the keyboard, and the two things a person does with it: show its window
// (`out`, which brings to the front one that is there) and bring it back (`back`). The pane's card of such a session
// (`terminal.card` of kind `apart`) is drawn here for `js/card`: over its title `panel-top`, under its line
// two actions in the start card's lines, the first one lit: ↵, which `js/keys` runs for every row, and `b`, while
// the key map gives it to nothing else (`js/keys` asks `takes`). A refusal is said on the message line.
import { aloud } from "./aloud.js";                                 // a key's sign, in a word
import { sendCommand } from "./api.js";                             // the one way out
import { write } from "./aria.js";                                  // what a reader is told
import { shown as drawn } from "./chord_shown.js";                  // a chord as this system's people read it
import { refused, say } from "./keymenu.js";                        // a refused answer, on the message line
import { icon, span } from "./look.js";                             // the look's small builders
import { getState } from "./store.js";                              // the last pushed state

const KEY = "b";                                                    // «Bring it back», under the card
const parts = { icon: null, acts: null, said: null };               // built once; the keys drawn last

/**
 * Show the session `key` in a window of its own, as large as the terminal here with the window's top bar over it; one
 * that is out has its window brought to the front.
 * @param {string} key a row's key
 */
export function show(key) {
  const [term, bar] = ["term", "topbar"].map((id) => document.getElementById(id).getBoundingClientRect());  // here
  const laid = term.width > 0 && term.height > 0;                   // else the usual size
  const size = laid ? { width: Math.round(term.width), height: Math.round(term.height + bar.height) } : {};
  sendCommand("out", { session: key, ...size }).then((answer) => said("out", answer));  // opened, or raised
}

/**
 * Why the session `key` could not be shown in a window of its own; nothing opens.
 * @param {string} key a row's key
 * @returns {Promise<?string>} the backend's words, or null: it can
 */
export async function whyNot(key) {
  const answer = await sendCommand("out", { session: key, ask: true });  // the rule is the backend's
  return answer.ok ? answer.result.refused : answer.error;
}

/**
 * Show the session `key` in the main window again; its own window closes.
 * @param {string} key a row's key
 */
export function bring(key) {
  sendCommand("back", { session: key }).then((answer) => said("back", answer));  // its terminal, here
}

/**
 * In a session's own window: attach that session there again (its attach ended, or it does not run).
 * @returns {Promise<object>} the table's answer
 */
export function again() {
  return sendCommand("out", { open: true });                        // `js/own_window` names it
}

/** @param {string} name the command @param {object} answer its answer: a refusal is said */
function said(name, answer) {
  if (!answer.ok) say(refused(name, answer.error));                 // why
}

/**
 * A key the map gives to nothing, typed where the list's keys work: `b` under the card brings the session back.
 * @param {string|null} chord its name (`js/keys`)
 * @returns {boolean} taken
 */
export function takes(chord) {
  const state = getState(), card = state && state.terminal.card;    // as pushed
  if (chord !== KEY || !card || card.kind !== "apart") return false;  // another card, or none
  bring(state.view.selected);                                       // the one it speaks of
  return true;
}

/**
 * Build the card's two parts once: the drawing before its title, the actions after its lines.
 * @param {HTMLElement} card `js/card`'s `.pane-card`
 */
export function mount(card) {
  parts.icon = icon("panel-top");                                   // a window
  parts.icon.classList.add("apart-icon");                           // apart.css
  parts.acts = document.createElement("div");                       // the actions
  parts.acts.className = "apart-acts";                              // apart.css
  parts.acts.addEventListener("click", pressed);                    // a press on a line runs it
  draw({ keys: {}, terminal: { card: null } });                     // none yet
  card.insertBefore(parts.icon, card.querySelector(".pane-card-title"));  // above the title
  card.querySelector(".pane-card-lines").after(parts.acts);         // under the lines
}

/**
 * Draw the two parts for the card as pushed, or hide them.
 * @param {object} state `model/state.State`
 */
export function draw(state) {
  const card = state.terminal.card, on = Boolean(card) && card.kind === "apart";  // this card, or another
  parts.icon.toggleAttribute("hidden", !on);                        // an SVG has no `hidden` of its own
  parts.acts.hidden = !on;
  const key = state.keys[KEY] ? "" : KEY;                           // the person's map has another use for it
  if (!on || parts.said === key) return;                            // drawn already
  parts.said = key;
  parts.acts.replaceChildren(line("out", "enter", "Show its window"), line("back", key, "Bring it back"));
}

/**
 * One action's line, as the start card's.
 * @param {string} act `out` or `back`
 * @param {string} key its key in the map's words, or "" for none
 * @param {string} word what it does
 * @returns {HTMLElement} the line
 */
function line(act, key, word) {
  const el = document.createElement("div"), sign = key ? drawn(key) : "";  // `↵`, `b`
  el.className = "start-act";                                       // centre.css
  el.dataset.act = act;                                             // what a press runs
  el.append(span("key-key start-key", sign), span("start-act-word", word));  // the key, the word
  return write(el, { role: "button", "aria-label": word, "aria-keyshortcuts": sign ? aloud(sign) : null });
}

/** @param {MouseEvent} event a press on one of the two lines */
function pressed(event) {
  const el = event.target instanceof Element ? event.target.closest(".start-act") : null;  // which
  const key = getState() && getState().view.selected;               // the session of the card
  if (!el || !key) return;                                          // between the lines
  event.stopPropagation();                                          // not the card's own click
  if (el.dataset.act === "out") show(key); else bring(key);
}
