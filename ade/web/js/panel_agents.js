// The new-session panel's last stop: one row that opens a CLI's own agent view in the pane, the list of every
// background session that the CLI draws itself (Claude Code's: today reached by starting a session with no prompt and
// pressing ← in it). Under a rule, the row: «Claude Code's agent view» strong, under it dim «every background session,
// in Claude Code's own list», at its right dim «↵ open it»; under the row, the press's words (a refusal, or
// «opening…»). ↵ or a press runs it (`hooks.send`: the panel sends `agent-view` with its folder, model and
// effort, and closes once the view shows); ↑ gives the keys back (`hooks.back`); Esc closes the panel. Its keydown
// stops every key but the window's chords (the rule of `js/panel_history`). While it has the keys it is drawn as the
// panels' chosen row.
import { write } from "./aria.js";                                   // what a reader is told
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { span } from "./look.js";                                    // the look's small builders
import { getState } from "./store.js";                               // the window's chords
import { tell } from "./told.js";                                    // the line a screen reader hears

let parts = null;                                                    // the block's elements, while mounted
let hooks = { send() {}, back() {}, close() {} };                    // the panel's press, its keys back, its close

/**
 * Build the row for a panel just opened.
 * @param {{send: function(function(string): void): void, back: function(): void, close: function(): void, cli: string}}
 *   given send the press (its words said through the function given); give the keys back above; close the panel; what
 *   the CLI is called
 * @returns {HTMLElement} the block, placed by `js/panel_tail` under the panel's last section
 */
export function mount(given) {
  hooks = given;                                                     // the panel's three ways
  const name = `${given.cli}'s agent view`, what = `every background session, in ${given.cli}'s own list`;  // its words
  const block = div("panel-agents");                                 // one column, the panel's width
  const row = div("agents-row");                                     // the one row
  row.tabIndex = 0;                                                  // it takes the keys when entered
  write(row, { role: "button", "aria-label": name, "aria-description": what });  // ↵ opens it
  const first = div("agents-line");                                  // line 1: its name
  first.append(span("agents-name", name));                           // strong
  const second = div("agents-line agents-what");                     // line 2: what it shows, dim
  second.textContent = what;                                         // as worded
  row.append(first, span("agents-open", "↵ open it"), second);       // the act at the right of both lines
  row.addEventListener("keydown", onKey);                            // its own: never the panel box's
  row.addEventListener("focus", () => row.classList.add("chosen"));  // drawn as chosen while it has the keys
  row.addEventListener("blur", () => row.classList.remove("chosen"));  // and no longer once it lost them
  row.addEventListener("mousedown", (event) => event.preventDefault());  // a press leaves the folder as chosen
  row.addEventListener("click", () => press());                      // a press runs it
  const said = div("agents-said");                                   // the press's words, under the row
  block.append(div("rule"), row, said);                              // under the panel's last section
  parts = { block, row, said };                                      // by name
  return block;                                                      // to the tail
}

/**
 * Draw the row, or not: the account chosen now is the one it opens on.
 * @param {boolean} on drawn
 */
export function show(on) {
  if (parts) parts.block.hidden = !on;                               // out of sight, and no stop
}

/**
 * Give the row the keys (↓ from the stop above it).
 * @returns {boolean} whether the panel draws the row
 */
export function enter() {
  if (!parts || !parts.row.isConnected || parts.block.hidden) return false;  // not in this panel
  parts.row.focus();                                                 // the keys here; drawn as chosen
  return true;                                                       // entered
}

/**
 * The row's keys: ↵ runs it, ↑ gives the keys back, Esc closes the panel; every key but the window's chords stops here.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // never the panel box's, never the key map's
  if (event.key === "Escape") { event.preventDefault(); return hooks.close(); }  // the panel closes
  if (event.key === "Enter") { event.preventDefault(); return press(); }  // opened
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // nothing else is the row's
  event.preventDefault();                                            // the row, not the page
  if (event.key === "ArrowUp") hooks.back();                         // the stop above it; ↓ stays: the last stop
}

/**
 * The press: the panel sends it and says its words here.
 */
function press() {
  if (!parts) return;                                                // closed meanwhile
  const mine = parts;                                                // the block these words are for
  hooks.send((text) => {                                             // the panel's words
    if (parts !== mine) return;                                      // never into a later panel's row
    mine.said.textContent = text;                                    // under the row
    tell(text);                                                      // and heard
  });
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by `panel.css`
  return el;                                                         // placed by the caller
}
