// What a drag in the session list asks of the last push (js/row_drag): whether a row or a group may be lifted, whether it
// can stay in the hand, what its place there means now, and whether its drop has arrived. Nothing is drawn, measured or
// sent here. `h` is the held one, as `js/row_drag` `lift` makes it.
import { blocks, handOf, within } from "./group_rows.js";            // the rows as they stand with the groups
import { asked, live, pieces, places } from "./row_places.js";       // the places, one after the other
import { getState } from "./store.js";                               // the rows as last pushed
import { byCli, wholeOrder } from "./whole_order.js";                // how the list stands; whether a row can be moved

/**
 * Whether a row, or a group, may be lifted now.
 * @param {string} key the row's key, or the group's id
 * @returns {boolean} true: it names a conversation, there is another place for it, and the lens narrows nothing
 */
export function liftable(key) {
  const state = getState();                                          // as last pushed
  if (!state || !wholeOrder(state)) return false;                    // its neighbours here may not be its own
  const listed = state.rows.find((r) => r.key === key);              // a session row (never the agent view's)
  if (listed && (!listed.session_id || state.rows.length < 2)) return false;  // nothing to keep a place by; no other row
  const { list, home, whole } = pieces(blocks(state), key);          // what it stands among
  return home >= 0 && places(list, whole).length > 1;                // drawn, and not alone under its heading
}

/**
 * Whether a row, or a group, is pinned, as last pushed.
 * @param {string} key the row's key, or the group's id
 * @returns {boolean} pinned
 */
export function pinnedNow(key) {
  const { rows, groups = [] } = getState();                          // as listed
  const listed = rows.find((r) => r.key === key) || groups.find((group) => group.id === key);  // one of them
  return Boolean(listed && listed.pinned);                           // gone: no
}

/**
 * The place the held one has, as the last push would have it: a pin given meanwhile counts.
 * @param {object} h the held one
 * @returns {{list: object[], to: object}} the pieces now, and the place among them
 */
export function standing(h) {
  const p = h.picture, list = live(p.list, getState(), h.key);       // who is there, and what is pinned
  return { list, to: places(list, p.whole)[p.now] };                 // the same gap
}

/**
 * What is asked for the place the held one has (`row_places.asked`).
 * @param {object} h the held one
 * @returns {?object} the arguments, or null: its own place, or nobody left to name
 */
export function wanted(h) {
  const p = h.picture, { list, to } = standing(h);                   // as shown
  return p.now === p.own ? null : asked(list, to, p.from);           // where it was: nothing to ask
}

/**
 * Whether the hold may end: the row stands on its place, and the push that holds the new order is here (or none is
 * waited for).
 * @param {object} h the held row
 * @returns {boolean} true: draw the real order
 */
export function arrived(h) {
  const state = getState(), at = h.place !== null && state.rows[h.place - 1];  // who stands where the answer put it
  const there = at && (h.picture.whole ? within(state, h.group)(at)  // the first one of it
    : at.key === h.key && (handOf(state, at) || { id: null }).id === h.group);  // or it, in its group too
  return h.over && h.slid && (h.late || there);                      // both, or the wait is over
}

/**
 * What the list is a list of, as one value: the filter's line, the accounts left out, by CLI or not.
 * @param {object} state `model/state.State`
 * @returns {string} to compare
 */
export function shows(state) {
  return JSON.stringify([state.view.filter, state.view.hidden_sources, byCli(state)]);  // another: other rows are drawn
}

/**
 * Whether the hold can stand on this push: the row is listed and can be moved, the list shows what it did, the section
 * open.
 * @param {object} h the held row
 * @param {object} state `model/state.State`
 * @returns {boolean} false: it ends now, with nothing sent
 */
export function stands(h, state) {
  const listed = h.picture.whole ? (state.groups || []).some((group) => group.id === h.key)  // a group with a session
    : state.rows.some((r) => r.key === h.key);                       // or the row itself
  return listed && wholeOrder(state) && shows(state) === h.shows
    && !state.view.collapsed.includes("sessions");                   // folded: no row to hold
}

/**
 * Whether the pointer is out of the window.
 * @param {PointerEvent} ev a move, or a release
 * @returns {boolean} true: beyond an edge of the page
 */
export function outside(ev) {
  return ev.clientX < 0 || ev.clientY < 0 || ev.clientX > window.innerWidth || ev.clientY > window.innerHeight;
}
