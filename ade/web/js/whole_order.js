// What the list draws of the sessions there are, as the pushed view says it: every row the person sees, or what the
// filter's line and the row of the CLIs' signs leave of them. And whether a row can be moved among its neighbours: a drag
// and an arrow of the edit mode ask here first, since in a list that the lens narrows two rows drawn one under the other
// may have others between them. With a CLI left out they may be moved: the backend keeps each row that is not in sight
// after the one it followed (`model/groups`). One rule for each, with no import, so that every module of the list can
// ask it.

export const ONE_LIST = "one list", BY_CLI = "by CLI";               // the two ways the list stands, wherever one chooses

/**
 * Whether something may narrow the list: the filter's line is open, or an account is left out. The backend's results
 * then say which rows are drawn (`state.search`: its `keys`, its `count`).
 * @param {object} state `model/state.State`
 * @returns {boolean} false: every row is drawn
 */
export function narrowed(state) {
  return state.view.filter !== null || state.view.hidden_sources.length > 0;  // the one, or the other
}

/**
 * The session rows the list draws, in its order: every pushed one, or those of the backend's results.
 * @param {object} state `model/state.State`
 * @returns {object[]} rows of `state.rows` (that list itself when nothing narrows it)
 */
export function drawnRows(state) {
  if (!narrowed(state)) return state.rows;                           // the whole list
  const byKey = new Map(state.rows.map((row) => [row.key, row]));    // each row by its key
  return state.search.keys.map((key) => byKey.get(key)).filter(Boolean);  // the results, as pushed
}

/**
 * How many of the sessions that need the person are of an account left out of the list.
 * @param {object} state `model/state.State`
 * @returns {number} not drawn, still counted
 */
export function outside(state) {
  const out = state.view.hidden_sources;                             // the accounts left out, if any
  return state.rows.filter((row) => row.orange && out.includes(row.source ?? "")).length;  // theirs
}

/**
 * Whether the list stands under one heading for each CLI: a group of the push then names its accounts.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: the one order, drawn heading by heading
 */
export function byCli(state) {
  return (state.groups || []).some((group) => group.sources);        // `model/by_cli`: every one of them, or none
}

/**
 * Whether the lens leaves the list whole: its line closed, or open with no word typed and nothing shown alone (a folder,
 * «Working», «Leading»). Only the view is read: a narrowed list that happens to draw every row is still narrowed, and the next read
 * of the list may take one away.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: each row can be moved; false: narrowed by the lens, nothing may be
 */
export function wholeOrder(state) {
  const { filter, only_folder: folder, only_working: active, only_leading: led } = state.view;  // what the lens narrows it to
  return filter === null || (!filter.trim() && !folder && !active && !led);  // closed, or none of them
}
