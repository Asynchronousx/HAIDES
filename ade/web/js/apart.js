// The page of a session's own window (`js/own_window` says whose it is): in the top bar the sign of its CLI, its
// name, its dot and what it does, as its row in the list says them, and at the right the way back; under it its
// terminal, and nothing else. The state is the one every page is pushed: it is projected here, at the one place
// where it enters the store, so that this window's session is the selected one, its own terminal the pane's, and no
// event is ever shown: notices, sounds and the count are the main window's. Then the modules of the main window draw
// it as they draw there. Every key goes to the session but the window's own chords (`state.window_keys`): the
// reserved one gives the keys to «back», where ↵ or a space presses it and Esc gives them back; the scale's three
// act on every window; the others do nothing here, since what they show is in the main window. Closing the window puts
// the session in the history, a session at work after a second press (`js/apart_close`). Once the session is
// back the window closes: until then, or in a browser that kept the address, the page says so.
import { onPageLink, openState, sendCommand } from "./api.js";      // the sockets, the one way out
import { write } from "./aria.js";                                  // what a reader is told
import { gives } from "./apart_name.js";                            // its name dragged onto the main window's list
import * as closes from "./apart_close.js";                         // its person closes it: the session is hidden
import * as card from "./card.js";                                  // the card where it shows no terminal
import { signEl } from "./cli_sign.js";                             // the sign of a CLI
import * as contextMenu from "./context_menu.js";                   // no browser menu
import * as dropFile from "./drop_file.js";                         // a file dropped on the terminal
import * as inputText from "./input_text.js";                       // a text put in the session's input
import * as keyLands from "./key_lands.js";                         // where a key acts
import * as keymenu from "./keymenu.js";                            // the message line alone: the menu is not shown
import { chordOf, systemsOwn } from "./keys.js";                    // a key's name; the third system's own two
import * as linkHover from "./link_hover.js";                       // a plain click on a confirmed link
import * as links from "./links.js";                                // a Shift+click on the screen
import { control, icon, span } from "./look.js";                    // the look's small builders
import { entry, projected } from "./own_window.js";                 // its part of the state, as it has it
import * as paneKeys from "./pane_keys.js";                         // the keys while a card stands over it
import * as panels from "./panels.js";                              // the terminal attached again
import * as pressBeside from "./press_beside.js";                   // a press that means nothing
import { drawn } from "./row_words.js";                             // a row's name, dot and words
import { signed } from "./sources.js";                              // whether sessions have a sign
import { getState, setState, subscribe } from "./store.js";         // the state, projected
import * as terminal from "./terminal.js";                          // the widget
import * as theme from "./theme.js";                                // the palette's variables
import * as typeAhead from "./type_ahead.js";                       // what is typed before its terminal is there
import * as windowFrame from "./window_frame.js";                   // the window's frame and fullscreen
import * as windowLook from "./window_look.js";                     // what the host window draws its controls with

const GONE = "This session is in the main window.";                 // a page whose session is not out
const parts = { bar: null, line: null, back: null, said: "" };      // built once; what the bar says

/**
 * Start the page of a session's own window.
 * @param {function(string): void} link says that the backend cannot be reached (`js/main`)
 */
export function boot(link) {
  const $ = (id) => document.getElementById(id);                    // a region by its id
  document.documentElement.dataset.apart = "";                      // apart.css: the regions this window has not
  mountBar($("topbar"));                                            // the name, the way back
  keyLands.mount(); typeAhead.mount(); keymenu.mount($("keymenu"));  // before all that listen to keys; the message line
  pressBeside.mount();                                              // no key is lost by a press on the bar
  terminal.mount($("term"));
  card.mount($("session-tab"));                                     // over the terminal
  paneKeys.mount($("session-tab"), terminal.focus, terminal.typeAhead);
  for (const part of [links, linkHover, dropFile]) part.mount($("term"));  // what the screen takes
  inputText.mount(); contextMenu.mount();                           // the text typed; no browser menu
  closes.mount(() => { if (getState()) drawBar(getState()); });     // its Esc comes before every other key's
  for (const kind of ["keydown", "keypress"]) document.addEventListener(kind, onKey, true);  // before the widget
  document.addEventListener("ade:focus", (event) => { if (event.detail === "terminal") toSession(); });  // asked
  subscribe(render);                                                // each state
  onPageLink(link);                                                 // said over the terminal
  openState(receive);                                               // the push every page has
  toSession();                                                      // the keys are the session's
}

/**
 * A pushed state, kept as this window has it; one that no longer has this window leaves the last one drawn.
 * @param {object} state `model/state.State`
 */
function receive(state) {
  const its = entry(state);                                         // this window's session
  document.documentElement.dataset.apart = its ? "" : "gone";       // said, until the window closes
  if (its) return setState(projected(state, its));
  parts.line.textContent = GONE;                                    // in place of the name
  document.documentElement.dataset.state = "ready";                 // the launch layer goes
}

/** @param {object} state the projected state, drawn by every module of this window */
function render(state) {
  const had = document.activeElement;                               // who has the keys, before anything is hidden
  theme.render(state);                                              // the palette, the font
  closes.render(state);                                             // a closing that waits for the first state
  drawBar(state);                                                   // the name, the dot, the state
  terminal.render(state);
  card.render(state);                                               // why it shows no terminal
  paneKeys.render(state, had);                                      // whose the keys are now
  document.documentElement.dataset.state = "ready";                 // the launch layer goes
  if (document.activeElement === document.body && !state.terminal.card) toSession();  // nobody's keys are its
}

/** The keys to the session: its loader's while one stands, else its terminal's. */
function toSession() {
  if (!paneKeys.focus()) terminal.focus();
}

/** @param {HTMLElement} el `#topbar`: the session's line at the left, the way back at the right */
function mountBar(el) {
  parts.bar = el;
  parts.line = write(span("own-line"), { role: "heading", "aria-level": 1 });  // whose window it is
  gives(parts.line, toSession);                                     // back by the name, too
  parts.back = control(icon("panel-left-close"), "Bring it back", back);  // its words under the pointer
  parts.back.classList.add("own-back");                             // apart.css
  parts.back.tabIndex = -1;                                         // the reserved chord gives it the keys
  parts.back.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes them
  el.replaceChildren(parts.line, parts.back);                       // left and right
  windowFrame.mount(() => {});                                      // the bar is the window's handle
  new ResizeObserver(() => windowLook.bar(el.clientHeight)).observe(el);  // their height: the rule under them whole
}

/** @param {object} state the projected state: its row, as the list says it */
function drawBar(state) {
  const row = state.rows.find((one) => one.key === state.view.selected);  // as listed; between two reads, none
  if (!row) return;                                                 // the last one stays
  const text = drawn(row, false, closes.words(row)), cli = signed(state, row.source);  // the list's own words
  const said = JSON.stringify([text, cli]);                         // what the bar says
  if (parts.said === said) return;                                  // drawn already
  parts.said = said;
  parts.line.replaceChildren(...(cli ? [signEl(cli)] : []), span("own-name", text.name), span(text.dotCls, text.dot),
    span(`own-words${text.pending ? " pending" : row.orange ? " orange" : ""}`, text.pending || text.words));
}

/** The way back: the session is shown in the main window again, and this one closes. */
function back() {
  sendCommand("back").then((answer) => { if (!answer.ok) keymenu.say(keymenu.refused("back", answer.error)); });
}

/**
 * A key, before the widget has it: the window's own chords are kept from the session; on «back» a key is its own; with
 * nobody having the keys, ↵ attaches the session again where the pane says so.
 * @param {KeyboardEvent} event a key pressed, or the character it typed
 */
function onKey(event) {
  if (systemsOwn(event)) return event.stopImmediatePropagation();   // the system closes the window, or opens its menu
  const state = getState();                                         // as drawn
  if (!state || event.type !== "keydown") return;                   // nothing pushed yet
  const chord = chordOf(event), value = state.window_keys.includes(chord) ? state.keys[chord] : null;  // a window's
  const onBack = document.activeElement === parts.back;             // the reserved chord was pressed before
  if (!value && !onBack && !(document.activeElement === document.body && chord === "enter")) return;  // the session's
  event.preventDefault();                                           // neither the browser's
  event.stopPropagation();                                          // nor the session's
  if (value) return windowKey(value);
  if (onBack) return backKey(event.key);
  const pane = state.terminal;                                      // ↵ with nobody having the keys
  if ((pane.card && pane.card.opens) || pane.note_click === "open") panels.select({ open: true });  // as it says
}

/** @param {string} value what the key map runs for a chord of the window: here the way back, and the scale */
function windowKey(value) {
  if (value === "unfold") return parts.back.focus();                // ↵ presses it, Esc gives the keys back
  if (value === "zoom-in") sendCommand("zoom-in");                  // every window's, as in the main one
  if (value === "zoom-out") sendCommand("zoom-out");
  if (value === "zoom-reset") sendCommand("zoom-reset");
}

/** @param {string} key a key on «back» */
function backKey(key) {
  if (key === "Enter" || key === " ") back();
  if (key === "Escape") toSession();                                // any other does nothing
}
