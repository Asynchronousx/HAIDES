// What each account answered last when it was asked who it is signed in as: `account`, one bounded check by the CLI
// itself (`claude auth status`), run by the backend. The page asks at a few moments alone (`js/account_menu`,
// `js/accounts_menu`), and the answers are kept here, never on `window` and never in an element: an address reaches the
// page's text only once it is asked for. An answer that a later question overtook is dropped. What the backend pushes of
// an account (`lacks`) wins over an older answer: at the push in which it changes the answer goes, and an account that
// had been asked is asked again (`follow`), whoever signed in or out, in the pane or in another terminal.
import { sendCommand } from "./api.js";                              // the one way out
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { offers } from "./sources.js";                               // whether its CLI can say who it is

const s = { answers: new Map(), asked: new Map(), told: [], lacks: new Map() };  // whose → what it said; its questions;
                                                                     // who hears; whose → what it lacked, as pushed

/**
 * Name who hears of every answer.
 * @param {function(string): void} told called with the account's id once its answer is kept
 */
export function hear(told) {
  s.told.push(told);                                                 // the icon and the box; Settings
}

/**
 * Ask an account once.
 * @param {string} id the account ("": the first one)
 */
export function ask(id) {
  const n = (s.asked.get(id) || 0) + 1;                              // this question's number
  s.asked.set(id, n);                                                // the last one asked
  sendCommand("account", id ? { source: id } : {}).then((answer) => {  // one bounded check in the backend
    if (s.asked.get(id) !== n) return;                               // a later question answers for now
    s.answers.set(id, answer.ok ? { ...answer.result, said: "" }     // the facts
      : { state: "unknown", said: refused("account", answer.error) });  // a refused read: unknown, and why
    for (const told of s.told) told(id);                             // drawn by who hears
  });
}

/**
 * Whether an account was ever asked.
 * @param {string} id the account
 * @returns {boolean} an answer is there, or on its way
 */
export function asked(id) {
  return s.asked.has(id);
}

/**
 * What an account said last.
 * @param {string} id the account
 * @returns {?object} `state` (`in`, `out`, `unknown`), `who`, `method`, `plan`, `shown`, and `said`, a refused read's
 *   words; null: it never answered
 */
export function answerOf(id) {
  return s.answers.get(id) || null;                                  // as kept
}

/**
 * Forget what an account said: it left, and another may take its id.
 * @param {string} id the account
 */
export function drop(id) {
  s.answers.delete(id);                                              // the answer
  s.asked.set(id, (s.asked.get(id) || 0) + 1);                       // and one still on its way
}

/**
 * Follow a push, before anything is drawn from the answers: where what an account lacks has changed, what it said
 * before is over.
 * @param {object} state `model/state.State`
 */
export function follow(state) {
  const now = new Map((state.sources || []).map((one) => [one.id, one.lacks || ""]));  // "": nothing, as far as is known
  const was = s.lacks;                                               // at the push before
  s.lacks = now;                                                     // from now on
  for (const [id, lacks] of now) {                                   // each account that is there
    if (!was.has(id) || was.get(id) === lacks || !s.asked.has(id)) continue;  // new, as it was, or never asked
    drop(id);                                                        // also one on its way: it was asked before
    if (lacks !== "program" && offers(state, "account", id)) ask(id);  // what is true now
  }
}
