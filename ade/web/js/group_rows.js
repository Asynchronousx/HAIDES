// The rows of the session list as they stand with the groups: which of them stand under a group's line, and which are
// drawn. The backend orders and keeps a group's sessions together (`model/groups`); here one push is read, with no
// element and nothing sent, so that the list, the keys that go over it and what moves a row all see the same rows.
//
// A folded group draws its line alone, the session in front hidden with the others: its line says that it is inside
// (`fronts`), and the arrows go on from there (`js/line_stop`). By CLI the headings stand first, each with the loose
// rows and the groups' parts under it: two levels, each folded by itself; a folded heading draws its line alone too.
// While the list is narrowed by words, by a folder or by «Working» every row that matches is drawn, and the group's name
// over them is a word that says where they stand (`plain`): nothing is folded then. Under «Leading» the one that leads
// comes first, out of its group and its heading: the rows stand with no names over them.
import { drawnRows } from "./whole_order.js";                        // the rows there are, or those left of them

const URGENT = ["orange", "ready", "alive", "moving", "waits", "dim"];         // the dots' tones, the one that asks most first

/**
 * Whether the list is narrowed to what matches: words, a folder, «Working» (an account left out is not: a group
 * then has those of its sessions that are listed, folded or open as ever).
 * @param {object} state `model/state.State`
 * @returns {boolean} true: every row left is drawn, the groups' names as plain words
 */
export function plain(state) {
  const { filter, only_folder: folder, only_working: working, only_leading: led } = state.view;  // what narrows it
  return filter !== null && Boolean(filter.trim() || folder || working || led);  // the line is open, with one of them
}

/**
 * The rows as they stand: each loose row by itself, each group with its sessions, each heading with what is under it.
 * @param {object} state `model/state.State`
 * @param {object[]} [rows] the rows the list shows, in their order; left out: those it draws
 * @returns {Array<{group: ?object, plain: boolean, folded: boolean, rows: object[], shown: object[], inner: ?object[]}>}
 *   the group as pushed (null: a loose row), its rows here and those of them that are drawn; under a heading alone,
 *   `inner`: the loose rows and the groups' parts there, of this same shape
 */
export function blocks(state, rows = drawnRows(state)) {
  const groups = new Map((state.groups || []).map((group) => [group.id, group]));  // each by its id
  const words = plain(state), out = [];                              // from the top
  if (state.view.only_leading) return rows.map((row) => shown(loose(row)));
  for (const row of rows) {                                          // each row the list shows
    const in_ = groups.get(row.in_group) || null, own = in_ && in_.sources ? null : in_;  // its hand-made group, or none
    const head = in_ && in_.sources ? in_ : own && groups.get(own.under);  // its heading, by CLI
    if (head) under(under(out, head, row, words).inner, own, row, words);  // in what is under it
    else under(out, own, row, words);                                // in the list itself
  }
  return out.map(shown);                                             // the list, top to bottom
}

/**
 * A row by itself.
 * @param {object} row the row
 * @returns {object} its block, before `shown`
 */
function loose(row) {
  return { group: null, plain: true, folded: false, rows: [row], inner: null };
}

/**
 * One more row at the end of a run: in the group that ends it, or a new block.
 * @param {object[]} run blocks, from the top
 * @param {?object} group the row's group or heading; null: a loose row
 * @param {object} row the row
 * @param {boolean} words the names are plain words
 * @returns {object} the block it is in
 */
function under(run, group, row, words) {
  const last = run[run.length - 1];                                  // what stands above
  if (group && last && last.group === group) { last.rows.push(row); return last; }  // one more of the same
  run.push({ group, plain: words, folded: Boolean(group && group.folded && !words), rows: [row],
    inner: group && group.sources ? [] : null });                    // a new one; a heading holds others
  return run[run.length - 1];                                        // it
}

/**
 * What of a block is drawn: all of it, or nothing of a folded one.
 * @param {object} one the block
 * @returns {object} the block, with its `shown`
 */
function shown(one) {
  if (one.folded) return { ...one, inner: one.inner && [], shown: [] };  // its line alone, whoever is inside
  if (!one.inner) return { ...one, shown: one.rows };                // its rows
  const inner = one.inner.map(shown);                                // under a heading: each as it is
  return { ...one, inner, shown: inner.flatMap((each) => each.shown) };  // of all that is under it
}

/**
 * Every block, those under a heading after it.
 * @param {object[]} all `blocks`
 * @returns {object[]} from the top
 */
export function every(all) {
  return all.flatMap((one) => [one, ...(one.inner || [])]);          // two levels, never more
}

/**
 * The names of a block's elements, as they stand in the list: a group's line, what is drawn under it, its end.
 * @param {object} one the block
 * @returns {string[]} rows' keys, groups' ids and `<id>:end`; a group that draws its line alone has no end, a heading
 *   always
 */
export function namesOf({ group, shown: rows, inner }) {
  const inside = inner ? inner.flatMap(namesOf) : rows.map((row) => row.key);  // under its line
  if (!group) return inside;                                         // the row itself
  return [group.id, ...inside, ...(inner || inside.length ? [`${group.id}:end`] : [])];  // from its top
}

/**
 * The group a session was put in by hand, as last pushed.
 * @param {object} state `model/state.State`
 * @param {object} [row] the session
 * @returns {object|undefined} the group, by CLI its part there; none: it is loose (a CLI's heading is no group of a hand's)
 */
export function handOf(state, row) {
  return row && ((state && state.groups) || []).find((group) => group.id === row.in_group && !group.sources);
}

/**
 * Whether a session stands under a group's line, or a heading's.
 * @param {object} state `model/state.State`
 * @param {string} id the group's id, or the heading's
 * @returns {function(object): boolean} of a row
 */
export function within(state, id) {
  const parts = new Set((state.groups || []).filter((group) => group.under === id).map((group) => group.id));  // under it
  return (row) => row.in_group === id || parts.has(row.in_group);    // at either level
}

/**
 * The line that stands for a session hidden under it: its folded heading's, or its folded group's under an open one.
 * @param {object[]} all `blocks`
 * @param {?string} key the session's key
 * @returns {?string} the id of the group; null: the session is drawn, or not listed
 */
export function fronts(all, key) {
  const over = every(all).find((one) => one.folded && one.rows.some((row) => row.key === key));  // the outer one first
  return over ? over.group.id : null;                                // its id
}

/**
 * The rows the filter's ↑ and ↓ go over: every one that is drawn while the list shows the whole order, and the selected
 * one where its folded line stands when it is hidden there, so that a step from it begins at that line.
 * @param {object} state `model/state.State`
 * @returns {object[]} the rows, from the top
 */
export function walked(state) {
  const front = (row) => row.key === state.view.selected;            // the one a step begins at
  const over = (one) => (one.folded ? one.rows.filter(front) : one.inner ? one.inner.flatMap(over) : one.shown);
  return blocks(state).flatMap(over);                                // none inside a folded group but that one
}

/**
 * What a folded group's line says of the sessions inside it.
 * @param {object[]} rows its rows
 * @returns {{tone: string, dot: string, need: number, words: string}} the dot of the one that asks most, how many need
 *   the person, and that in the words of the list's head: a lone one with no number
 */
export function urgent(rows) {
  const rank = (row) => URGENT.indexOf(row.tone);                    // the lower, the more it asks
  const most = rows.reduce((best, row) => (rank(row) < rank(best) ? row : best));  // the first of the most urgent
  const need = rows.filter((row) => row.orange).length;              // those that wait for the person
  return { tone: most.tone, dot: most.group === "interactive" ? "○" : "●", need,  // hollow: open elsewhere
    words: need > 1 ? `${need} need you` : need ? "needs you" : "" };  // nobody: nothing said
}
