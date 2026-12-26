// What the box at a rest of the pointer says of a row (`js/row_box`, which draws it), as plain values: its whole name,
// then one line for each fact, a small word and what it is. Whose the session is stands there always, by its CLI's name
// and sign, whatever the person chose for the signs of the rows («CLI icon»): this is where one looks it up. Then its
// state in the backend's words, which say what the dot means, with how long it has waited; that it is in its own window, while it is;
// that it leads the others, or who leads it; its folder, whole; the
// first signs of its id, the ones a session that nobody has named is called by; who started it, where the person did
// not. The name its CLI has for it stands right under the person's own, where the two differ. A fact that is not there
// leaves no line. Pure: a row in, lines out.
import { leadFact } from "./lead_words.js";                          // whether it leads the others, or is led
import { isOut } from "./own_window.js";                             // whether it is in a window of its own
import { cliOf, properName } from "./sources.js";                      // whose a row is

const ID_SHOWN = 8;                                                  // the signs of an id a person reads

/**
 * The facts of a session.
 * @param {object} state `model/state.State`: the CLIs and their accounts
 * @param {object} row `model/state.RowState`
 * @returns {{name: string, lines: Array<{word: string, value: string, cli?: object}>}} its name, then its facts in
 *   order; `cli` on the one line that has a sign, as `js/sources` `clis` has it
 */
export function facts(state, row) {
  return told(row.name, [
    { word: "also", value: row.name === row.listed_name ? "" : row.listed_name },  // its CLI's own, where it has one
    whose(state, row.source),
    { word: "state", value: row.hint && row.waited ? `${row.hint} (${row.waited})` : row.hint || row.waited },
                                                                     // what it means, since when
    { word: "shown", value: isOut(state, row.key) ? "in its own window" : "" },  // what its sign says
    leadFact(state, row.key),                                        // it leads, or who leads it
    { word: "folder", value: row.cwd_shown },                        // `~/…` under the home
    { word: "id", value: signs(row.id || row.session_id || "") },    // as `model/session_name` takes it
    { word: "started by", value: row.caller },                       // a program, a script
  ]);
}

/**
 * The facts of the agent view's row, which is no session: whose it is and the folder it is of.
 * @param {object} state `model/state.State`, its place in the list set
 * @param {string} name what the row is called (`js/view_row`)
 * @returns {{name: string, lines: object[]}} as `facts`
 */
export function viewFacts(state, name) {
  return told(name, [whose(state), { word: "folder", value: state.view.agents.where }]);  // the usual CLI's
}

/**
 * A name and the lines that say something.
 * @param {string} name the first line
 * @param {object[]} lines every fact there could be
 * @returns {{name: string, lines: object[]}} those with a value alone
 */
function told(name, lines) {
  return { name, lines: lines.filter(({ value }) => value) };        // what is not there leaves no line
}

/**
 * Whose a row is: its CLI, and the account where that CLI has several.
 * @param {object} state `model/state.State`
 * @param {string} [id] a row's `source` (left out: the default one)
 * @returns {{word: string, value: string, cli: ?object}} the one line with a sign; no value for an account that left
 */
function whose(state, id) {
  return { word: "cli", value: properName(state, id), cli: cliOf(state, id) };  // the sign with its name
}

/**
 * The first signs of an id, without the account it is told with.
 * @param {string} id `3cc41e53-…`, or `codex/0199a1b2-…`
 * @returns {string} `3cc41e53`; "" for none
 */
function signs(id) {
  return id.slice(id.indexOf("/") + 1, id.indexOf("/") + 1 + ID_SHOWN);  // from its start where none is told
}
