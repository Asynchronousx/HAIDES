// The values `with` and `edits` of New session (`js/new_values` draws them and takes their keys), and the words for an
// account nobody is signed in on. `with`: the account a start runs on, by the sign of its CLI and its name as everywhere
// (`sources.shortName`); there with one account too, for it says which CLI starts. Its list: a box for each account
// whose program is on this computer, dim «signed out» where it is so, and last the way to one more CLI or account
// (`js/new_added`). With no CLI at all it says so and that way stands open. `edits`: the folder itself, as every start
// begins, or a copy of it, a Git worktree of its own; there only where the account's CLI makes one and the folder is in
// a Git repository. What is chosen and what is known is `js/start_terms`'; nothing is decided here.
import { aloud } from "./aloud.js";                                  // signs, in words
import { signEl } from "./cli_sign.js";                              // the sign of a CLI
import { cliOf, nameOf, properName, shortName } from "./sources.js";  // what an account is called
import { getState } from "./store.js";                               // the last push
import * as terms from "./start_terms.js";                           // the account, the folder's answer

const PLACE = "place", TREE = "tree", TREE_SAID = "a Git worktree of its own";
const PLACES = [{ value: PLACE, text: "this folder" }, { value: TREE, text: "a copy of it", dim: TREE_SAID }];
const ADD = "add";                                                   // the box that is no account

/**
 * The value `with`.
 * @param {function(): void} add one more CLI or account is asked for
 * @returns {object} `js/new_values.Value`
 */
export function withValue(add) {
  const state = getState, one = (id) => ({ value: `=${id}`, text: shortName(state(), id), said: properName(state(), id),
    mark: () => sign(id), dim: lacking(id) });                       // `=`: an account's id can be empty
  const now = (what, none) => (terms.account() === null ? none : terms.decided() ? what(terms.account()) : "");
  return { name: "with", top: true, word: "with", offered: () => true,  // none is named before it is known
    value: () => now((id) => shortName(state(), id), "no CLI yet"), said: () => now((id) => properName(state(), id), "no CLI yet"),
    mark: () => now(sign, null) || null,
    rows: [{ name: "account", label: "Account", chosen: () => `=${terms.account() ?? ADD}`,
      boxes: () => [...terms.usable(state()).map(({ id }) => one(id)), { value: ADD, text: "add a CLI or an account…" }],
      choose: (value) => { if (value !== ADD) return void terms.pick(value.slice(1)); add(); return true; } }] };
}

/**
 * The value `edits`.
 * @returns {object} `js/new_values.Value`
 */
export function editsValue() {
  const now = () => PLACES[terms.tree() ? 1 : 0];                    // the folder itself, until the person says else
  return { name: "edits", word: "edits", offered: terms.canTree, value: () => now().text,
    said: () => [now().text, now().dim].filter(Boolean).join(", "),
    rows: [{ name: "where", label: "Where it edits", boxes: () => PLACES, chosen: () => now().value,
      choose: (value) => terms.setTree(value === TREE) }] };
}

/**
 * What a start does where nobody is signed in on the chosen account.
 * @returns {string} the line under the box (`js/new_said`)
 */
export function signedOutWords() {
  return `${nameOf(getState(), terms.account())} is not signed in: its own login opens first, then the session starts`;
}

/**
 * What stands round the prompt for the eye, for a reader that is in it: on which account a start runs, and that nobody
 * is signed in there where it is so.
 * @returns {string} e.g. `with Claude Code, personal`; "" while it is not known
 */
export function accountSaid() {
  const id = terms.account();
  if (id === null || !terms.decided()) return "";                    // none yet
  const [cli, own] = properName(getState(), id).split(" · ");        // its name after its CLI's
  return aloud([`with ${cli}`, own, terms.signedOut() ? "not signed in" : ""].filter(Boolean).join(", "));
}

/**
 * What stands dim in an account's box.
 * @param {string} id its id
 * @returns {string} that nobody is signed in to it; "": somebody is, or it is not known
 */
function lacking(id) {
  const one = getState().sources.find((each) => each.id === id);
  return one && one.lacks === "login" ? "signed out" : "";           // the one thing out of the ordinary
}

/**
 * The sign of an account's CLI: beside its name, with one CLI as with five, whatever the list has before its rows.
 * @param {string} id its id
 * @returns {?HTMLElement} the sign; null for one that left
 */
function sign(id) {
  const cli = cliOf(getState(), id);                                 // whose drawing, or letter
  return cli && signEl(cli);
}
