// «New session in <folder>» of a session row's menu (`js/sessions_menu`; the person: «Revise "New Session Here" to have
// a better and explicative name»): one press starts a session in that row's folder (`row.cwd`) on that row's account,
// with no prompt, as the new-session panel's start with nothing typed and its rows untouched: the arguments are the one
// rule's (`panel_choice.startArgs`), given the person's last choice as pushed (`settings.values.last_model`,
// `last_effort`; none kept: `auto`), never a press of the panel's rows, which belongs to the panel. With several
// accounts the backend gives the start that account's own last ones; where nobody is signed in, New session opens on
// that folder and account instead, and says what is missing: nothing starts by itself. An open panel is closed first, as
// a row's selection closes it (`panels.closeOpen`). From a session in a group the start names it (`beside`): the backend
// puts the new one in that group, under it. Between the press and the new row the message line says «starting a
// session in <folder>…» (`keymenu.say`); the backend selects the new row and attaches its pane (a person's start), and
// the words are taken away once a push shows that row selected; a refused start says why there instead. One start at a
// time: a press while one is pending sends nothing. No key of its own (`n` then ↵ does it from the keys), no icon.
import { sendCommand } from "./api.js";                              // the one way out
import { handOf } from "./group_rows.js";                            // the group a session is in
import { news, refused, sayHeld, unsay } from "./keymenu.js";        // the message line
import { startArgs } from "./panel_choice.js";                       // a start's arguments, the one rule
import { begin } from "./panel_new.js";                              // New session, on a folder and an account
import * as promptKept from "./prompt_kept.js";                      // a prompt that waited for a login
import * as panels from "./panels.js";                               // an open panel closed first
import { several } from "./sources.js";                              // one account, or more
import { getState, subscribe } from "./store.js";                    // the last choice; the selection pushed

const CUT = 24;                                                      // a folder's name at most, in characters
let pending = false;                                                 // a start sent, its answer awaited
let awaited = null;                                                  // the new row's key, until a push selects it
let words = "";                                                      // what is said of it meanwhile
subscribe(follow);                                                   // the words go once the new row is selected

/**
 * The entry's words: «New session in <folder>», a name over 24 characters cut to its first 24 and `…` (by code points,
 * never inside one), so that the entry never wraps.
 * @param {string} folder the folder's name as the row's second line writes it (`row.folder`)
 * @returns {string} the entry's words
 */
export function label(folder) {
  const chars = [...folder];                                         // code points, never half of one
  return `New session in ${chars.length > CUT ? `${chars.slice(0, CUT).join("")}…` : folder}`;  // whole, or cut
}

/**
 * The entry's press: a start in the row's folder, on its account.
 * @param {object} row the row as last pushed (`model/state.RowState`: its `cwd`, `folder` and `source`)
 */
export function start(row) {
  const state = getState(), values = state.settings.values;          // the person's last choice, as pushed
  const near = handOf(state, row) ? { beside: row.key } : {};        // it is in a group: the new one too
  if (!several(state)) {                                             // one account: not named
    return send({ ...startArgs(row.cwd, "", { model: values.last_model ?? null, effort: values.last_effort ?? null }), ...near },
      row.folder);
  }
  if ((accountOf(row) || {}).lacks) return open(row);         // nobody signed in: said there
  send({ folder: row.cwd, source: row.source ?? "", ...near }, row.folder);   // its own last model and effort
}

/**
 * New session on the row's folder and account.
 * @param {object} row the row as last pushed
 */
export function open(row) {
  begin({ folder: row.cwd, source: row.source ?? "" });              // nothing starts by itself
}

/**
 * The account a row is on.
 * @param {object} row the row as last pushed
 * @returns {object|undefined} of `state.sources`
 */
function accountOf(row) {
  return getState().sources.find((one) => one.id === (row.source ?? ""));  // the first one's rows name none
}

/**
 * Send a start, with its words in the message line, unless one is pending.
 * @param {object} args its arguments (`start`)
 * @param {string} folder the folder's name
 */
export function send(args, folder) {
  if (pending) return;                                               // one start at a time: nothing sent
  pending = true; awaited = null;                                    // until its answer
  panels.closeOpen();                                                // as a row's selection closes it
  words = `starting a session in ${folder}…`;
  news(words);                                                       // said until the new row is selected
  sendCommand("start", args).then((answer) => {                      // selected and attached by the backend
    pending = false;                                                 // another press may start again
    if (!answer.ok) return sayHeld(refused("start", answer.error));  // why not, in its words, until a press: it may come late
    promptKept.sent(args.prompt);                                    // typed in New session, before a login
    awaited = answer.result && answer.result.key;                    // the new row, or none (several at once)
    follow(getState());                                              // selected already: the words go now
  });
}

/**
 * Every push: the new row selected takes the words away (a start that selected none leaves them to their time).
 * @param {object} state `model/state.State`
 */
function follow(state) {
  if (!awaited || !state || state.view.selected !== awaited) return;  // not yet, or nothing awaited
  awaited = null;                                                    // done
  unsay(words);                                                      // the line silent again: not what a sign-in said meanwhile
}
