// What a screen reader says of a session, wherever one is listed: the list, the switcher, the filter's hidden entries,
// the history, the past conversations. One rule, beside the rule of what a row draws (`js/row_words`): its name first
// (a list whose entries all begin with the same word is slow to choose from), its state in the words of its second
// line, `pinned`, `in its own window`, that it leads the others or who leads it,
// whose it is while the app shows more than one account, its folder. A row at rest draws no word for it
// (its dim dot says it), whatever else stands on its second line: spoken, it says so. The place is the list's to say,
// as a place among how many. Pure: plain values in, words out; nothing is written here.
import { aloud, countsSaid, long } from "./aloud.js";                // its signs, in words
import { leadSaid } from "./lead_words.js";                          // whether it leads the others, or is led
import { isOut } from "./own_window.js";                             // whether it is in a window of its own
import { handOf } from "./group_rows.js";                            // the group it was put in
import { called } from "./sources.js";                               // whose a session is

const YOUR_TURN = "your turn", AT_REST = "at rest";                  // the two states a row draws no word for
export const ENDS = "ends with the window";                          // behind the state's words (`model/session`): alone,
                                                                     // the row rests

/**
 * A session in words, in the one order every list keeps.
 * @param {{name: string, state: string, pinned: boolean, out: boolean, lead: string, account: string, folder: string,
 *   group: string}} parts
 *   what it says; an empty
 *   part is left out
 * @returns {string} e.g. `tidy the retry test, needs approval, pinned, folder shop`
 */
export function said({ name, state = "", pinned = false, out = false,
  lead = "", account = "", folder = "", group = "" }) {
  return [name, state, pinned ? "pinned" : "", out ? "in its own window" : "", lead, account,
    folder ? `folder ${folder}` : "", group ? `group ${group}` : ""].filter(Boolean).join(", ");
}

/**
 * A row of the list, as said.
 * @param {object} state `model/state.State`
 * @param {object} row `model/state.RowState`
 * @returns {string} its words
 */
export function rowSaid(state, row) {
  const rest = !row.words || row.words === ENDS ? resting(row) : "";  // what its dot alone tells
  return said({ name: row.name, state: [rest, aloud(row.words)].filter(Boolean).join(", "),
    pinned: Boolean(row.pinned), out: isOut(state, row.key), lead: leadSaid(state, row.key),
    account: whose(state, row), folder: row.folder,
    group: (handOf(state, row) || { name: "" }).name });             // as the list has it
}

/**
 * What a row draws beside those words: how long it has needed the person, the lines added and removed while they are
 * drawn. Read after its name, at the reader's own pause.
 * @param {object} row `model/state.RowState`
 * @returns {string} e.g. `for 4 minutes, 12 lines added, 3 removed`; "" for nothing
 */
export function rowMore(row) {
  return [row.waited ? `for ${long(row.waited)}` : "", countsSaid(row.counts_seen ? null : row.counts)]  // seen: none
    .filter(Boolean).join(", ");                                     // what there is
}

/**
 * A session that is no row: a hidden one, or a past conversation (it alone has a `mark`, `hidden` for one the app
 * hides, else "").
 * @param {object} state `model/state.State`
 * @param {object} entry `model/history_state.HiddenState` or `model/resumable.ResumableState`
 * @returns {string} e.g. `old invoice notes, hidden 2 hours ago, folder shop`
 */
export function entrySaid(state, entry) {
  const since = long(entry.since), past = entry.mark !== undefined;  // how long ago; which of the two
  return said({ name: entry.name, state: past ? [entry.mark, since].filter(Boolean).join(", ") : `hidden ${since}`,
    account: whose(state, entry), folder: entry.folder });           // in a row's order
}

/**
 * The state of a row that draws no word for it: nothing is under way.
 * @param {object} row `model/state.RowState`
 * @returns {string} `your turn` when a turn ended, else what the backend calls it
 */
function resting(row) {
  // `idle`: it waits, no turn of it known. `working` with no words: its CLI says so still, and nothing of it runs.
  return row.state === "idle" || row.state === "working" ? AT_REST : YOUR_TURN;
}

/**
 * Whose a session is, said only while there is more than one to tell apart: the CLI and the account in one breath.
 * @param {object} state `model/state.State`
 * @param {object} one a row or an entry
 * @returns {string} e.g. `claude code work`, `claude code 2`; "" with one account alone
 */
function whose(state, one) {
  const { cli, account, number } = called(state, one.source);        // as the window writes them
  return [cli, number, account].filter(Boolean).join(" ");           // no dot between them, and no pause
}
