// The field of a group's name, in the place where the name stands on its line (js/group_line): opened once a group is
// made, by «Rename» in its line's menu, and in the edit mode by a press on the name. The whole
// name is selected, so that typing replaces it. ↵ keeps what is typed, and so does a press anywhere else; Esc keeps the
// name it had. Then the keys go back to whatever had them before it opened: a terminal, most of the time.
//
// Its keys stay in it, but for the window's own chords. A group just made may not be drawn yet when its field is asked
// for: it opens as soon as its line is (`drawn`). While it is open a push leaves its line's name alone (`naming`).
import { sendCommand } from "./api.js";                              // the one way out
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { backTo } from "./keys_here.js";                             // the keys back to what had them
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { getState } from "./store.js";                               // the groups, the window's chords

const s = { id: null, field: null, had: null, before: "", asked: null };  // the group named; its field; who had the
                                                                     // keys; its name; one not drawn yet

/**
 * Open the field of a group's name, now or once its line is drawn.
 * @param {string} id the group
 */
export function open(id) {
  s.asked = id;                                                      // until it is open
  drawn();                                                           // at once, when its line is there
}

/**
 * The groups' lines were drawn: a field asked for before that opens now.
 */
export function drawn() {
  if (s.asked === null) return;                                      // none asked for
  const name = document.querySelector(`#sessions .group-line[data-key="${CSS.escape(s.asked)}"] .group-name`);
  const group = (getState().groups || []).find((one) => one.id === s.asked);  // as pushed
  if (!name || !group || name.offsetParent === null) return;         // not on the page yet
  const id = s.asked;                                                // open from here on
  if (s.field) close(true);                                          // one field at a time, the first one kept
  Object.assign(s, { id, asked: null, had: document.activeElement, before: group.name });  // who gets the keys back
  s.field = build(group.name);                                       // the name as it is
  name.replaceChildren(s.field);                                     // in its place
  s.field.focus();                                                   // typing goes there
  s.field.select();                                                  // over the whole name
}

/**
 * The group whose name is being typed (`js/group_line` leaves it alone).
 * @returns {?string} its id, or null
 */
export function naming() {
  return s.id;                                                       // while the field is open
}

/**
 * The field itself.
 * @param {string} name what it holds
 * @returns {HTMLInputElement} the field, placed by the caller
 */
function build(name) {
  const field = document.createElement("input");                    // one line
  field.className = "group-field";                                   // its look (groups.css); its keys (js/keymenu)
  field.value = name;                                                // the name as it is
  field.setAttribute("aria-label", "Name of the group");             // heard
  field.addEventListener("keydown", onKey);                          // ↵, Esc
  field.addEventListener("blur", onBlur);                            // a press elsewhere
  return field;                                                      // not on the page yet
}

/**
 * The field's keys: ↵ keeps the name, Esc the one before; the window's chords go on; every other key is the field's.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name in the key map
  if (chord && state && state.window_keys.includes(chord)) return;   // the zoom, the shell: as anywhere
  event.stopPropagation();                                           // the key map is not asked
  if (event.key !== "Enter" && event.key !== "Escape") return;       // typed
  event.preventDefault();                                            // spent here
  const had = s.had;                                                 // before it is forgotten
  close(event.key === "Enter");                                      // kept, or not
  backTo(had);                                                       // the keys where they were
}

/**
 * The keys went elsewhere by a press: what is typed is kept, and the keys stay where they went; from a press on an
 * empty place they go back to who had them.
 * @param {FocusEvent} event the field's `blur`
 */
function onBlur(event) {
  if (!document.hasFocus()) return;                                  // another window's press leaves the field open
  const had = s.had;                                                 // before it is forgotten
  close(true);
  if (!event.relatedTarget) backTo(had);
}

/**
 * Close the field, the name in its place again; send the new one when it is another.
 * @param {boolean} keep keep what is typed; an empty name keeps the one before
 */
function close(keep) {
  const { field, id, before } = s, typed = field.value.trim();       // read before it goes
  Object.assign(s, { id: null, field: null, had: null });            // closed first: a blur now finds nothing
  field.removeEventListener("blur", onBlur);                         // not a press elsewhere any more
  const wanted = keep && typed ? typed : before;                     // what it is called from now on
  if (field.parentElement) field.parentElement.textContent = wanted;  // at once, before the push
  if (wanted === before) return;                                     // nothing to ask
  sendCommand("group-set", { group: id, name: wanted }).then((answer) => {  // kept, and pushed
    if (answer.ok) return;                                           // as typed
    say(refused("group-set", answer.error));                         // said
    const name = document.querySelector(`#sessions .group-line[data-key="${CSS.escape(id)}"] .group-name`);
    if (name && s.id !== id) name.textContent = before;              // the name it still has
  });
}

window.addEventListener("ade:focus", (event) => {                    // a module asks where the keys go
  if (s.field && event.detail === "terminal") event.stopPropagation();  // the field keeps them until it closes
}, true);                                                            // before `js/main` routes it
