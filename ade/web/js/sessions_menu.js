// The session rows' menu (the person: «an user may expect the same thing for the sessions: a basic menu with new,
// rename, archive/delete or history that opens the respective functionalities»): which entries a target gets and what
// each does, through the functions and the events that already exist; drawn by `js/popup_menu`. A right press on a
// target opens its menu at the pointer; the Menu key and Shift+F10 open the menu of the target under the pointer
// while the keys are in the lists and no field has them (a row at its left edge under it, the ground under the last
// row). The targets: a session row «Pin» (or «Unpin») · «Rename» · «Open in its own window» (or «Bring it
// back», `js/row_apart`: neither where it can do neither) · «Copy the resume command» · «Hide» ‖ «New session
// in <folder>» · «History», with the sessions of several CLIs in the list «History» in a third group of its own,
// behind «Only <CLI>»; a row with no conversation id (keyed by its process) the same
// without the first group; the list's ground (a press on `.rows` or `.list-body` itself, under the last row) «New
// session» · «History»; the agent view's row (`js/view_row`) «Remove» ‖ «New session» · «History». A listed row with no
// folder keeps «New session» (the panel).
// Nothing on the filter's lines, the empty list's line, the problem, the `… n more` hint, a row's own
// control (its trash, its pin), a rename field or the head (the browser's menu stays kept by `js/context_menu`, but
// over the field). «Pin» pins the row in one press, «Unpin» puts a pinned row back at its place (`pin.pinAct`, the
// edit mode's control's path). «Rename» is a double press on the name (`edit.doublePress`), the edit mode left as it
// is; «New session» and «History» ask for their panel (`ade:panel`), as `+` and `h` do, never the clock's toggle; «New
// session in <folder>» starts one more session in the row's folder in one press (`js/start_here`: its words, cut at 24
// characters, and its start; the same in the edit mode); «Copy the resume command» puts the line a person types to go on with the session
// in a terminal of their own into the clipboard, as the backend hands it over (`row.resume_line`; offered only where
// there is one); «Only …» leaves every CLI but the row's out of the list, which opens the row of the
// CLIs' signs (`js/cli_row`), and reads «Every CLI» while one is left out; «Hide» is pressed twice: the first sends
// nothing and reads «again to hide · esc cancel», the second within `WAIT_MS` sends the row's own act
// (`edit.removeAct`, `viewRow.removeAct`:
// the trash's path), and after `WAIT_MS` it reads «Hide» again. That pending press belongs to one opening: every
// close forgets it. A right press never opens or selects a session. The row keeps its band while its menu is open
// (`menu-open`, accent.css), put back by `row` on a row a push redrew; a push in which the row is no longer listed, and
// a wheel turn over the list, close the menu.
import { sendCommand } from "./api.js";                              // the one way out
import { copy } from "./clipboard.js";                               // the clipboard's one module
import * as edit from "./edit.js";                                   // a rename; a session's remove
import * as groups from "./group_menu.js";                           // what it offers about groups
import { handOf } from "./group_rows.js";                            // whether it is in one
import { where } from "./keys_here.js";                              // where the keys go now
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import * as pin from "./pin.js";                                     // a session's pin; its control's class
import * as popup from "./popup_menu.js";                            // the menu at a point
import { CONTROL as ARROW } from "./row_move.js";                    // the arrows' class: no menu on them
import { cliOf, clis, nameOf as called } from "./sources.js";            // whose a row is
import * as apart from "./row_apart.js";                             // out in a window of its own, or back
import * as startHere from "./start_here.js";                        // a start in a row's folder
import { getState, subscribe } from "./store.js";                    // the rows as pushed
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds
import * as viewRow from "./view_row.js";                            // the agent view's row: its key, its remove

const MARK = "menu-open";                                            // the class of the row whose menu is open
const FIELD = "input, textarea, [contenteditable]";                  // where the Menu key stays the field's
const HIDES = { label: "Hide", again: "again to hide · esc cancel" };  // a session goes to the history: its entry's
                                                                     // words, and those after the first press
const REMOVES = { label: "Remove", again: "again to remove · esc cancel" };  // the agent view's row goes to none
const s = { held: null, armed: false, timer: null };                 // the open menu's target; its pending press

/**
 * Listen for a right press on the list, the Menu key, Shift+F10 and a wheel turn over the list; follow every push.
 */
export function mount() {
  document.getElementById("sessions").addEventListener("contextmenu", onPress);  // a right press in the list
  window.addEventListener("keydown", onKey, true);                   // before the key map (it names neither key)
  document.addEventListener("wheel", onWheel, { capture: true, passive: true });  // the list scrolled under it
  subscribe(follow);                                                 // a row no longer listed
}

/**
 * A row drawn (`js/sessions`, after its class is written): its band put back while its menu is open.
 * @param {HTMLElement} el the row
 * @param {string} key its key
 * @returns {HTMLElement} the row, for the caller's list
 */
export function row(el, key) {
  if (s.held && s.held.key === key) el.classList.add(MARK);          // redrawn while its menu is open
  return el;                                                         // placed by the caller
}

/**
 * What a press on `el` targets: a row's key, the ground (key null), or null for no menu.
 * @param {EventTarget} el where it landed
 * @returns {?{key: ?string}} the target
 */
function target(el) {
  if (!(el instanceof Element) || el.closest(FIELD)) return null;    // a field's
  if (el.closest(`.row-act, .${pin.CONTROL}, .${ARROW}`)) return null;  // a row control's
  const line = el.closest("#sessions .row");                         // a session row, or the agent view's
  if (line) return line.dataset.key ? { key: line.dataset.key } : null;  // by key, never its element
  return el.matches("#sessions .rows, #sessions .list-body") ? { key: null } : null;  // the ground itself
}

/**
 * A right press in the list: the target's menu at the pointer, the browser's own menu kept; elsewhere nothing.
 * @param {MouseEvent} event the `contextmenu`
 */
function onPress(event) {
  const held = target(event.target);                                 // a row, the ground, or none
  if (!held) return;                                                 // `js/context_menu` keeps the browser's
  event.preventDefault();                                            // never the browser's menu
  openAt(held, { x: event.clientX, y: event.clientY }, false);       // at the pointer
}

/**
 * Open the target's menu: inside the peeked bar when the bar is peeked; the row banded.
 * @param {{key: ?string}} held the target
 * @param {{x: number, y: number}} at the corner wanted
 * @param {boolean} keyboard opened by a key: its first entry lit
 */
function openAt(held, at, keyboard) {
  const bar = document.getElementById("bar");                        // the left bar
  const within = bar && bar.classList.contains("peek") ? bar.getBoundingClientRect() : undefined;  // a peek's box
  const options = { within, keyboard, onClose: drop, name: nameOf(held.key) };  // for its second list too
  popup.open(entries(held.key, (listed) => groups.entries(listed, at, options)), at, options);  // the one before
                                                                     // closes first
  s.held = held;                                                     // after: the close before forgot its own
  for (const el of document.querySelectorAll("#sessions .row[data-key]")) {  // the drawn rows
    if (held.key !== null && el.dataset.key === held.key) el.classList.add(MARK);  // its band, while open
  }
}

/**
 * What the menu's entries act on, for a reader: the session by its name, else the list.
 * @param {?string} key the row's key, or null for the ground
 * @returns {string} its name
 */
function nameOf(key) {
  if (key === viewRow.KEY) return viewRow.NAME;                      // the agent view's row
  const row = rowOf(key);                                            // as last pushed
  return row ? row.name : "Sessions";                                // as the list says it
}

/**
 * A listed session.
 * @param {?string} key the row's key, or null for the ground
 * @returns {object|undefined} the row as last pushed
 */
function rowOf(key) {
  return (getState() ? getState().rows : []).find((r) => r.key === key);  // none: it left, or it is no session
}

/**
 * The entries of a target, in their fixed order: an act the target cannot take is left out.
 * @param {?string} key the row's key, or null for the ground
 * @param {function(object): object[]} grouping the entries about groups of a listed session
 * @returns {Array<?object>} the entries; `null` is the rule
 */
function entries(key, grouping) {
  const history = { label: "History", key: "page:history", run: () => panel("history") };  // as `h` asks for it
  const start = { label: "New session", key: "page:new", run: () => panel("new") };  // as `+` asks for it
  if (key === null) return [start, history];                         // the ground
  const words = key === viewRow.KEY ? REMOVES : HIDES;               // which act its trash is
  const remove = { label: words.label, key: "hide", room: words.again, stay: true,
    run: (relabel) => pressRemove(key, words, relabel) };
  if (key === viewRow.KEY) return [remove, null, start, history];    // never renamed
  const listed = rowOf(key);                                         // as last pushed
  if (!listed) return [start, history];                              // it left since the press
  const here = listed.folder                                         // its folder known: a start there, in one press
    ? { label: startHere.label(listed.folder), run: () => startHere.start(listed) } : start;
  const only = narrowing(getState(), listed.source ?? "");           // or none
  const rest = [here, ...(only ? [null, only] : []), history];
  if (!listed.session_id) return rest;                               // no conversation id: none of its own acts
  const pinned = Boolean(listed.pinned), line = listed.resume_line;  // as last pushed
  const top = handOf(getState(), listed) ? [] : [
    { label: pinned ? "Unpin" : "Pin", key: "pin", run: () => pin.pinAct(key, !pinned) }];  // one
                                                                     // press, either way; in a group the group's line has it
  return [...top,
    { label: "Rename", run: () => edit.doublePress(key) }, ...apart.entries(listed),
    ...(line ? [{ label: "Copy the resume command", run: () => copy(line, "copied") }] : []), ...grouping(listed), remove, null, ...rest];
}

/**
 * The entry that lists the sessions of a row's CLI alone, or every one again while one is left out.
 * @param {object} state `model/state.State`
 * @param {string} source the row's account
 * @returns {?object} the entry; null: every session is of one CLI, so there is nothing to leave out
 */
function narrowing(state, source) {
  if (state.view.hidden_sources.length) {                            // narrowed already
    return { label: clis(state).length > 1 ? "Every CLI" : "Every account", run: () => narrow([{}]) };
  }
  const held = [...new Set(state.rows.map((row) => row.source ?? ""))], cli = cliOf(state, source);  // whose they are
  const own = [source, ...held.filter((id) => id !== source && cliOf(state, id) === cli)];  // those of its CLI
  if (own.length === held.length) return null;                       // of one alone
  return { label: `Only ${called(state, source)}`, run: () => narrow(  // the first alone, then the others beside it
    own.map((id, i) => (i ? { source: id, shown: true } : { source: id }))) };  // the row of signs
}

/**
 * Send the choice of accounts, one after the other; a refusal ends it and is said: the account left, or its last session
 * did.
 * @param {object[]} each `filter-source`'s arguments; `{}` lists every account
 */
async function narrow(each) {
  for (const args of each) {                                         // in their order
    const answer = await sendCommand("filter-source", args);         // the push draws it
    if (!answer.ok) return say(refused("filter-source", answer.error));  // said
  }
}

/**
 * Ask the page for a panel, as `+` and `h` do (`js/panel_route` routes it; History open already stays open).
 * @param {string} name `new` or `history`
 */
function panel(name) {
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: name }));  // routed by `js/panel_route`
}

/**
 * A press of «Hide», or «Remove»: the second within `WAIT_MS` closes the menu and sends the row's act; a first sends
 * nothing and changes the entry's words until the time runs out.
 * @param {string} key the row
 * @param {{label: string, again: string}} words the entry's
 * @param {function(string): void} relabel writes the entry's words, while the menu is open
 */
function pressRemove(key, words, relabel) {
  if (s.armed) {                                                     // its second press
    popup.close(true);                                               // the pending press forgotten with it
    return key === viewRow.KEY ? viewRow.removeAct() : edit.removeAct(key);  // the trash's own path
  }
  s.armed = true;                                                    // waiting for its second press
  relabel(words.again);                                              // the trash's words
  tell(words.again);                                                 // heard at once, not at the next arrow
  s.timer = setTimeout(() => { s.armed = false; relabel(words.label); }, WAIT_MS);  // left alone: as it was
}

/**
 * The menu closed, by any path: its pending press forgotten, no row banded.
 */
function drop() {
  clearTimeout(s.timer);                                             // its time too
  Object.assign(s, { held: null, armed: false, timer: null });       // nothing open
  for (const el of document.querySelectorAll(`#sessions .row.${MARK}`)) el.classList.remove(MARK);  // unbanded
}

/**
 * The Menu key or Shift+F10 while the keys are in the lists and no field has them: the menu of the row under the
 * pointer, else of the ground under it. Anything else: the key is not touched.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const plain = !event.ctrlKey && !event.altKey && !event.metaKey;   // no other modifier
  const asked = event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey && plain);  // the two keys
  if (!asked || s.held || where() !== "list") return;                // not ours: the terminal's, the shell's, a panel's
  const active = document.activeElement;                             // a field takes it as its own
  if (active instanceof Element && active.closest(FIELD)) return;    // a rename, the filter's line
  const hovered = document.querySelectorAll("#sessions :hover");     // outermost first
  const el = document.querySelector("#sessions .row:hover") || hovered[hovered.length - 1];  // the row wins
  const held = el ? target(el) : null;                               // a row, the ground, or none
  if (!held) return;                                                 // nothing there: nothing
  event.preventDefault();                                            // the browser's own key
  openAt(held, corner(el, held.key === null), true);                 // its first entry lit
}

/**
 * Where a key opens the menu: a row's left edge under it; for the ground, under the last row (or the list's top).
 * @param {Element} el the row, or the ground
 * @param {boolean} ground the ground's menu
 * @returns {{x: number, y: number}} the corner
 */
function corner(el, ground) {
  const body = document.querySelector("#sessions .list-body");       // the rows
  const last = ground && body ? body.lastElementChild : null;        // the ground starts under it
  const r = (ground ? last || body || el : el).getBoundingClientRect();  // the box it opens by
  return { x: r.left, y: ground && !last ? r.top : r.bottom };       // under it
}

/**
 * A wheel turn over the list closes the menu (its row moves away from it).
 * @param {WheelEvent} event the turn
 */
function onWheel(event) {
  if (s.held && event.target instanceof Element && event.target.closest("#sessions .list-body")) popup.close(true);
}

/**
 * Every push: the menu's row no longer listed (the agent view gone) closes it, with nothing sent.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const key = s.held ? s.held.key : null;                            // the open menu's row
  if (key === null) return;                                          // none, or the ground's menu
  const there = key === viewRow.KEY ? viewRow.shown(state) : state.rows.some((r) => r.key === key);  // still listed
  if (!there) popup.close(true);                                     // its acts would aim at nothing
}
