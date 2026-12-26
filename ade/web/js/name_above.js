// The name of a session shown alone, at the window's top: after the brand, its CLI's sign before it while the rows have
// theirs, in the strong weight, as the line over a session has it in the manager (topbar.css shows it only while `#app`
// carries `data-alone`; js/topbar gives the notice's line the room beside it). A double press on the name, there or on
// the line over the session, opens a field in its place, its text selected: ↵ keeps what is typed, Esc or a press
// elsewhere leaves the name as it was; the keys then go back to whoever had them. One press on the line's name still
// chooses its tab, and a view that stands in the pane has no name to change. The sentence of the name's rule
// (who may be renamed, how long a name is) is the backend's, said when it refuses.
import { sendCommand } from "./api.js";                              // the one way out
import { chordOf } from "./keys.js";                                 // a pressed chord's name in the key map
import { signEl } from "./cli_sign.js";                              // its CLI's sign
import { backTo } from "./keys_here.js";                             // the keys, given back
import { refused, say } from "./keymenu.js";                         // a refusal, in words
import { span } from "./look.js";                                    // the look's small builders
import { viewOf } from "./pane_views.js";                            // a view in the pane is nobody's session
import { changed } from "./same.js";                                 // what was drawn last
import { signed } from "./sources.js";                               // which sign
import { getState } from "./store.js";                               // the last push
import { beside } from "./topbar.js";                                // its place in the bar

const TAB_NAME = "#tabs .tab-session .tab-text";                     // the same name, on the line over the session
const HINT = "Press twice to rename";                                // under the pointer
const above = { el: null, name: null };                              // the bar's part: its box, the words
let open = null;                                                     // {field, name, key, had}: while one is renamed

/**
 * Build the name after the brand, and hear the double press on both names. Called after the bar and the line are built.
 */
export function mount() {
  above.name = span("name-above-text"); above.el = span("name-above");  // topbar.css
  above.el.append(above.name); above.el.hidden = true;               // until a session is in front
  document.addEventListener("mousedown", (event) => {                // a press on it never takes the focus
    if (event.target === above.name) event.preventDefault();         // heard here: the name itself is no control
  });
  beside(above.el);                                                  // the brand first
  document.addEventListener("dblclick", (event) => {                 // the tab's name is built by js/topline
    const name = event.target instanceof Element ? event.target.closest(`.name-above-text, ${TAB_NAME}`) : null;
    if (name) rename(name);                                          // a field in its place
  });
}

/**
 * Draw the pushed state: the name follows the session in front; a field whose session is not in front any more goes.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const row = inFront(state), cli = row ? signed(state, row.source) : null;  // whose name, whose sign
  if (open && (!row || row.key !== open.key)) end(false);            // another session came in front
  document.querySelectorAll(TAB_NAME).forEach((name) => { name.title = can(row) ? HINT : ""; });  // the line's own
  if (!changed("name-above", [row && row.name, can(row), cli && [cli.sign, cli.letter]])) return;  // as drawn
  above.name.textContent = row ? row.name : "";                      // as the list has it
  above.name.title = can(row) ? `${row.name} · ${HINT.toLowerCase()}` : "";  // whole, where it is cut
  above.el.querySelector(".cli-sign")?.remove();                     // the sign before
  if (cli) above.el.prepend(signEl(cli));                            // which CLI
  above.el.hidden = !row;                                            // nobody in front: no name
}

/** @param {object} state the state. @returns {?object} the session whose name stands there; null: none, or a view */
function inFront(state) {
  return viewOf(state) ? null : state.rows.find((row) => row.key === state.view.selected) || null;
}

/** @param {?object} row a session. @returns {boolean} it can be given a name */
function can(row) {
  return Boolean(row) && row.actions.includes("rename");
}

/**
 * The field in the name's place, the whole name selected; a session that nobody has named has none to edit: what it is
 * called, its id, is the field's hint.
 * @param {HTMLElement} name the words it stands in for
 */
function rename(name) {
  const row = inFront(getState());                                   // the one in front
  if (open || !can(row)) return;                                     // one at a time; nothing to give a name to
  const field = document.createElement("input");                    // the field
  field.className = "name-field";                                    // topbar.css
  if (row.unnamed) field.placeholder = row.name; else field.value = row.name;  // as the list's own field
  field.setAttribute("aria-label", "Rename the session");            // its name
  const wide = () => { field.style.width = `${Math.max(12, row.name.length + 2, field.value.length + 2)}ch`; };
  wide(); field.addEventListener("input", wide);                     // the old name's width, more for a longer one
  field.addEventListener("keydown", onKey);                          // ↵, Esc; the rest is the field's
  field.addEventListener("blur", (event) => end(false, !event.relatedTarget));  // a press elsewhere
  for (const kind of ["click", "dblclick", "mousedown"]) {           // a press in it chooses no tab
    field.addEventListener(kind, (event) => event.stopPropagation());  // and opens no second field
  }
  open = { field, name, key: row.key, had: document.activeElement };  // who had the keys
  name.hidden = true; name.after(field);                             // in its place
  field.focus(); field.select();                                     // typing goes there, over the whole name
}

/**
 * The field's keys: ↵ keeps, Esc leaves; the window's chords go on to the page; every other key is the field's own.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event);                                      // its name in the key map
  if (chord && getState().window_keys.includes(chord)) return;       // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // the key map is not asked
  if (event.key === "Enter") end(true);                              // kept
  else if (event.key === "Escape") end(false);                       // as it was
}

/**
 * The field gone and the name back; kept, the new one is sent (the backend trims it, and gives the CLI's own name back
 * for an empty one), its refusal said.
 * @param {boolean} keep send what was typed
 * @param {boolean} [nobody] the keys left it for nothing: a press on an empty place
 */
function end(keep, nobody = false) {
  if (!open) return;                                                 // its going is a blur too
  const { field, name, key, had } = open, label = field.value, own = nobody || document.activeElement === field;
  open = null;                                                       // closed first: the blur does nothing
  field.remove(); name.hidden = false;                               // the words again
  const to = new CustomEvent("ade:focus", { detail: "terminal" });   // the session's, when nobody had them
  if (own) { if (had === document.body) document.dispatchEvent(to); else backTo(had); }  // else where they were
  if (!keep) return;                                                 // as it was
  const here = document.activeElement;                               // who has the keys now
  sendCommand("rename", { session: key, label }).then((answer) => {  // kept in the app's own record
    if (answer.ok) return;                                           // the push draws it
    say(refused("rename", answer.error));                            // said, the name unchanged
    if (open || document.activeElement !== here || inFront(getState())?.key !== key) return;  // somebody went on
    rename(name);                                                    // the field again, for what was refused
    if (open) { open.field.value = label; open.field.setSelectionRange(label.length, label.length); }  // as typed
  });
}
