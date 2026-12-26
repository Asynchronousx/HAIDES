// How a panel over the centre is asked for (js/main mounts this once). Two requests, both local to the page:
// `ade:panel` opens the panel it names and closes the one there; `ade:panel-press` is a press of the control or the key
// that belongs to a panel (the sliders, `?`, the mark, the clock): it opens the panel, and pressed again closes it, and
// what stood before stands again: another panel that was open, else the pane, with the keys where they were. A panel's
// own Esc and button close it for good, as they did. New session has no second press: what is typed there is kept, and
// `+` leads back to its prompt. While a panel is open its control is lit and says so to a reader (`data-opens`).
import { write } from "./aria.js";                                   // what a reader is told
import { chordOf } from "./keys.js";                                 // a key by the key map's name
import * as about from "./panel_about.js";                           // the five panels
import * as help from "./panel_help.js";
import * as history from "./panel_history.js";
import * as fresh from "./panel_new.js";
import * as settings from "./panel_settings.js";
import { closeOpen } from "./panels.js";                             // whichever is open, closed
import { getState } from "./store.js";                               // the key map, as pushed

const PANELS = { new: fresh, settings, help, history, about };       // by the name a request uses
const FIELD = "input, textarea, select, [contenteditable='true']";   // what takes a letter as a letter
let stack = [];                                                      // the panels one over the other, the open one last
let region = null;                                                   // `#panel`, their place

/**
 * Listen, once.
 * @param {HTMLElement} el the `#panel` region
 */
export function mount(el) {
  region = el;                                                       // each panel is opened in it
  document.addEventListener("ade:panel", (event) => open(event.detail));  // opened, whatever is there
  document.addEventListener("ade:panel-press", (event) => press(event.detail));  // its control or its key
  document.addEventListener("ade:panel-shown", (event) => shown(event.detail));  // told by each; null: closed
  el.addEventListener("keydown", onKey, true);                       // before the panel, which keeps its keys
}

/**
 * Open one panel over the centre; the ones under it are kept by name, to come back to.
 * @param {string} name `new`, `settings`, `help`, `history` or `about`
 */
function open(name) {
  if (!PANELS[name]) return;                                         // no such panel
  const under = stack.filter((other) => other !== name);             // closed by this one
  const at = stack.indexOf(name);                                    // open already, or under another
  const next = at < 0 ? [...under, name] : stack.slice(0, at + 1);   // never the same one twice
  for (const other of under) PANELS[other].close();                // the keys go back first: they are lent again
  PANELS[name].open(region);                                         // drawn, with the keys
  stack = next;                                                      // written last: a close empties it
}

/**
 * A press of the panel's own control or key.
 * @param {string} name the panel
 */
function press(name) {
  if (name === "new" || stack.at(-1) !== name) return open(name);    // not open, or under another
  const before = stack.at(-2);                                       // the one it was opened over
  if (before) open(before); else closeOpen(true);                    // it stands again; else the pane and its keys
}

/**
 * A panel opened or closed, by whatever did it; the controls follow.
 * @param {?string} name the panel, or null
 */
function shown(name) {
  if (name === null) stack = [];                                     // closed for good
  else if (stack.at(-1) !== name) stack = [...stack.filter((other) => other !== name), name];  // opened by its module
  for (const el of document.querySelectorAll("[data-opens]")) {      // each panel's controls
    const on = el.dataset.opens === name;                            // its panel is the open one
    el.classList.toggle("on", on);                                   // lit
    write(el, { "aria-expanded": on });                              // and told so
  }
}

/**
 * The open panel's own key, pressed in it and outside a field: a press of its control.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const state = getState(), name = stack.at(-1);                     // the key map; the open panel
  if (!state || !name || name === "new" || event.target.closest(FIELD)) return;  // a letter typed is a letter
  if (state.keys[chordOf(event)] !== `page:${name}`) return;         // another key: the panel's
  event.preventDefault(); event.stopPropagation();                   // spent here
  press(name);                                                       // closed, what stood before back
}
