// What a person does with the groups of the session list: the one way out for a group's line, its menu and its keys
// (js/group_line, js/group_menu) and for a session held over another (js/row_drag). Each act is one command
// (`group`, `ungroup`, `group-set`); a refusal is said in the command's words, and nothing changed. The backend
// orders, names and keeps; the page asks and draws. What was done is told to a screen reader (`js/told`), and the field
// of a new group's name opens (`js/group_name`).
import { sendCommand } from "./api.js";                              // the one way out
import * as names from "./group_name.js";                            // the field of a group's name
import { blocks, every, handOf, plain } from "./group_rows.js";      // the rows as they stand with the groups
import { stand, stopped } from "./line_stop.js";                     // the line the arrows are on
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { getState } from "./store.js";                               // the rows and the groups as last pushed
import { tell } from "./told.js";                                    // the line a screen reader hears

/**
 * A group as last pushed.
 * @param {?string} id its id
 * @returns {object|undefined} the group; none: it has no session left
 */
export function find(id) {
  return ((getState() || {}).groups || []).find((group) => group.id === id);  // absent until there is one
}

/**
 * Put a session in a group: into the group of another, or with it into a new one; with nobody, a new group of its own.
 * @param {string} session the row's key
 * @param {?string} [other] the other session's key
 * @returns {Promise<object>} the answer: `result.group`, `result.made`, and where the session stands
 */
export async function group(session, other = null) {
  const them = getState().rows.find((row) => row.key === other), there = handOf(getState(), them);  // before it goes
  const answer = await sendCommand("group", other === null ? { session } : { session, with: other });  // pushed too
  if (!answer.ok) { say(refused("group", answer.error)); return answer; }  // said, nothing changed
  const { group: id, made } = answer.result;                         // the group it is in
  tell(them ? `grouped with «${(there || them).name}»` : "a new group");  // the group it joined, or the session
  if (made) names.open(id);                                          // a new one: its name can be typed at once
  return answer;                                                     // for a drag that waits for it
}

/**
 * Take a session out of its group: it stands right after it.
 * @param {string} session the row's key
 */
export async function leave(session) {
  const row = getState().rows.find((each) => each.key === session), was = handOf(getState(), row);  // before it goes
  const answer = await sendCommand("ungroup", { session });          // pushed too
  if (!answer.ok) return say(refused("ungroup", answer.error));      // said, nothing changed
  tell(was ? `out of «${was.name}»` : "out of its group");           // heard
}

/**
 * End a group: its sessions stand where it stood, in their order.
 * @param {string} id the group
 */
export async function end(id) {
  const was = find(id), answer = await sendCommand("ungroup", { group: id });  // pushed too
  if (!answer.ok) return say(refused("ungroup", answer.error));      // said, nothing changed
  tell(was ? `«${was.name}» ungrouped` : "ungrouped");               // heard
}

/**
 * Change what a group's line says of it.
 * @param {string} id the group
 * @param {{name?: string, folded?: boolean, pinned?: boolean}} what only what changes
 */
export async function set(id, what) {
  const answer = await sendCommand("group-set", { group: id, ...what });  // pushed too
  if (!answer.ok) say(refused("group-set", answer.error));           // said, nothing changed
}

/**
 * Fold a group that is open, or open one that is folded.
 * @param {string} id the group
 */
export function turn(id) {
  set(id, { folded: !find(id).folded });                             // the other way
}

/**
 * `←` and `→` (`js/keys`). On a group's line `→` opens it and `←` folds it, or, folded already, the heading over it. On
 * a row they fold, or unfold, the selected session's group; by CLI `←` folds its group, then its heading, `→` the other
 * way round; `→` on a session of nothing folded unfolds the next folded one under it. Nothing to do: nothing is sent,
 * and none while the names are plain words.
 * @param {boolean} folded true folds, false unfolds
 */
export function byKey(folded) {
  const state = getState(), all = every(blocks(state));              // from the top, a heading before what is in it
  if (plain(state)) return;                                          // nothing is folded there
  const line = stopped(state), on = all.find((one) => line && one.group && one.group.id === line);  // stood on, or none
  const has = (one) => one.rows.some((row) => row.key === state.view.selected);  // the selected one's
  const own = on ? all.filter((one) => one === on || (one.inner || []).includes(on)) : all.filter(has);  // outside in
  const other = own.filter((one) => one.group && one.folded !== folded);  // those that can go the other way
  const at = all.indexOf(own[own.length - 1]);                       // the row alone, or its group; -1 with none
  const to = other.length ? (folded ? other[other.length - 1] : other[0])  // the inner one first, or the outer one
    : folded || on ? null : all.slice(at + 1).find((one) => one.folded);  // or the next folded one, if any
  if (!to) return;                                                   // as they are
  if (on) stand(state, to.group.id);                                 // the heading over a line that goes: on it now
  set(to.group.id, { folded });                                      // one command
}
