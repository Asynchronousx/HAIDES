// Where ↑ and ↓ stop in the session list: at each row drawn, at each group's line and CLI's heading, folded or open.
// A row they reach is selected (js/keys); a line is only stood on: nothing is selected, sent or opened, → opens it, ←
// folds it and ↵ does the one that is left (js/group_acts). It is drawn in the pointer's band (groups.css), kept in
// sight (js/sessions) and named to a screen reader (js/sessions_said). It is this page's alone, and over once a session
// or a view comes to the front, the line is gone, or the keys leave the list. In a narrowed list a name is a word: no
// stop.
import { blocks, every, fronts } from "./group_rows.js";             // the rows as they stand with the groups
import { viewOf } from "./pane_views.js";                            // a view in the pane, over the selected session

let stop = null;                                                     // `{id, front}`: the line, what was in front then

/**
 * What is in front: a line stood on is left once this is another.
 * @param {object} state `model/state.State`
 * @returns {string} compared alone
 */
function front(state) {
  return JSON.stringify([viewOf(state) || null, state.view.selected]);  // the view, the session under it
}

/**
 * The line the arrows stand on.
 * @param {object} state `model/state.State`
 * @param {object[]} [all] `group_rows.blocks`, where the caller has them
 * @returns {?string} the id of its group; null: they are on a row
 */
export function stopped(state, all = blocks(state)) {
  const drawn = (one) => one.group && !one.plain && one.group.id === stop.id;  // its line, and no word
  if (stop && !(stop.front === front(state) && every(all).some(drawn))) stop = null;  // left: not there again later
  return stop && stop.id;                                            // null: on none
}

/**
 * Stand on a line, or on none; the list is drawn again.
 * @param {object} state `model/state.State`
 * @param {?string} id the group; null: on none
 */
export function stand(state, id) {
  if (!stop && id === null) return;                                  // nothing to leave
  stop = id === null ? null : { id, front: front(state) };           // until something else comes to the front
  document.dispatchEvent(new CustomEvent("ade:line-stop"));          // js/sessions draws, and brings it in sight
}

/**
 * The next stop from where the arrows are: the line stood on, else the selected row, or the folded line it is under.
 * @param {object} state `model/state.State`
 * @param {number} delta -1 up, +1 down
 * @param {boolean} above the arrows are above the list, on the agent view's row
 * @returns {?{line?: string, row?: string}} a group's id, or a session's key; null: that way there is none
 */
export function next(state, delta, above) {
  const all = blocks(state), here = stopped(state, all), key = state.view.selected;  // as drawn; where they are
  const walk = ({ group, plain, shown, inner }) => [...(group && !plain ? [{ line: group.id }] : []),
    ...(inner ? inner.flatMap(walk) : shown.map((row) => ({ row: row.key })))];  // a line, then what is drawn under it
  const stops = all.flatMap(walk), line = here ?? fronts(all, key);  // from the top; a line, or null
  const mine = (one) => (line ? one.line === line : one.row === key);  // where they are
  const at = above && !here ? -1 : stops.findIndex(mine);            // -1: before the first
  if (at < 0 && delta < 0) return above ? null : stops[stops.length - 1] ?? null;  // nothing selected: from the end
  return stops[at + delta] ?? null;                                  // the one beside it
}
