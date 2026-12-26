// What the menus of the session list offer about groups. On a session in a group: «Take out of the group»; on any other
// that names a conversation: «Add to a group», which opens a second small list in the same place, the groups there are
// and «New group» (js/sessions_menu places the one line among its own). On a group's line, by a right press or by the
// Menu key over it: «Rename», «Pin» or «Unpin», «Ungroup», the last of which keeps every session. A CLI's heading has a
// menu of its own (js/heading).
import * as acts from "./group_acts.js";                             // the one way out
import { band } from "./group_line.js";                              // the line keeps its band meanwhile
import * as names from "./group_name.js";                            // the field of a name
import * as heads from "./heading.js";                               // a CLI's heading: its own menu
import { where } from "./keys_here.js";                              // where the keys go now
import * as popup from "./popup_menu.js";                            // the menu at a point
import { blocks, every, handOf } from "./group_rows.js";             // the groups in sight; the one a session is in
import { getState, subscribe } from "./store.js";                    // the groups as pushed
import { wholeOrder } from "./whole_order.js";                       // whether a row can be moved

let shown = null;                                                    // the group whose menu is open

/**
 * Listen for a right press and the Menu key on a group's line; a group that ends meanwhile closes its menu.
 */
export function mount() {
  document.getElementById("sessions").addEventListener("contextmenu", (event) => {  // a right press in the list
    const line = event.target instanceof Element && !event.target.closest("input") && lineOf(event.target);  // on one
    if (!line) return;                                               // a row's, the ground's, a field's
    event.preventDefault();                                          // never the browser's menu
    openAt(line, { x: event.clientX, y: event.clientY }, false);     // at the pointer
  });
  window.addEventListener("keydown", onKey, true);                   // before the key map, which names neither key
  subscribe(() => { if (shown !== null && !acts.find(shown)) popup.close(true); });  // nothing left to act on
}

/**
 * The entries about groups in a session's menu.
 * @param {object} row the session, as pushed
 * @param {{x: number, y: number}} at where its menu stands: the second list opens there
 * @param {object} options what the menu was opened with (`popup.open`)
 * @returns {object[]} the one entry, or none
 */
export function entries(row, at, options) {
  if (handOf(getState(), row)) return [{ label: "Take out of the group", run: () => acts.leave(row.key) }];  // it is in
  if (!wholeOrder(getState())) return [];                            // rows are left out: a place among them cannot be told
  return [{ label: "Add to a group", run: () => offer(row, at, options) }];  // which one
}

/**
 * The second list: every group in sight, from the top of the list, then a new one; by CLI those under the session's own
 * heading, since no act there takes it under another.
 * @param {object} row the session
 * @param {{x: number, y: number}} at its corner
 * @param {object} options as the first one's
 */
function offer(row, at, options) {
  const all = blocks(getState());                                    // as pushed now
  const own = all.find((one) => one.inner && one.rows.some((each) => each.key === row.key));  // its heading, by CLI
  const groups = every(own ? own.inner : all).filter((one) => one.group && !one.group.sources);  // made by hand
  const there = groups.map(({ group, rows }) => ({ label: group.name, run: () => acts.group(row.key, rows[0].key) }));
  popup.open([...there, ...(there.length ? [null] : []), { label: "New group", run: () => acts.group(row.key) }], at,
    { ...options, onClose: null, name: `Add ${row.name} to a group` });  // the row's own menu is closed
}

/**
 * The menu of a group's line.
 * @param {HTMLElement} line the line
 * @param {{x: number, y: number}} at the corner wanted
 * @param {boolean} keyboard opened by a key: its first entry lit
 */
function openAt(line, at, keyboard) {
  const id = line.dataset.key, group = acts.find(id);                // as pushed
  if (!group) return;                                                // it ended since
  const bar = document.getElementById("bar");                        // the left bar
  const within = bar.classList.contains("peek") ? bar.getBoundingClientRect() : undefined;  // a peek's box
  popup.open(group.sources ? heads.entries(getState(), group) : [    // a CLI's has two of its own
    { label: "Rename", run: () => names.open(id) },                  // in its place
    { label: group.pinned ? "Unpin" : "Pin", run: () => acts.set(id, { pinned: !group.pinned }) },  // one press
    { label: "Ungroup", run: () => acts.end(id) }], at,              // its sessions stay
  { within, keyboard, name: group.name, onClose: () => { shown = null; band(null); } });  // the one before closes first
  shown = id;                                                        // after: the close before forgot its own
  band(id);                                                          // which line it acts on
}

/**
 * The Menu key or Shift+F10 over a group's line, while the keys are the list's.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const asked = event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey);  // the two keys
  if (!asked || shown !== null || where() !== "list" || document.activeElement.matches("input")) return;  // not ours
  const line = document.querySelector("#sessions .group-line:not(.plain):hover");  // under the pointer
  if (!line) return;                                                 // a row's, or nobody's
  event.preventDefault();                                            // the browser's own
  event.stopImmediatePropagation();                                  // nor the ground's
  const box = line.getBoundingClientRect();                          // it opens under it
  openAt(line, { x: box.left, y: box.bottom }, true);                // its first entry lit
}

/**
 * The line of a group a press is on, when it answers.
 * @param {Element} el what was pressed
 * @returns {?HTMLElement} the line
 */
function lineOf(el) {
  return el.closest("#sessions .group-line:not(.plain)");            // never a plain word
}
