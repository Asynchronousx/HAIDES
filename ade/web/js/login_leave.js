// The way out of a CLI's sign-in, or its sign-out, that runs in the pane: Esc, or a press on `cancel` over it
// (`js/pane_note`). `account-cancel` ends it, once, and the message line says what came of it. Where that sign-in is the
// CLI's whole screen Esc means something in it, so the press alone leaves (`note_click`: `cancel` or `leave`). A press on
// a session leaves it too: the backend does that by itself, and the words are said here. An account added a moment ago
// goes with its first sign-in, also where Ctrl+C or Ctrl+D ended that; whoever waits for a sign-in is told that it will
// not come (`onCancel`). One that ended by itself has taken its screen along: what came of it is said here
// (`state.sign_in`), in green where it worked. Nothing is typed into the CLI.
import { sendCommand } from "./api.js";                              // the one way out
import { done, news, refused, say, sayHeld } from "./keymenu.js";    // the message line
import { properName } from "./sources.js";                           // what an account is called
import { getState, subscribe } from "./store.js";                    // the last push

const GOES_MS = 30000;                                               // its CLI is asked once more before it goes
const s = { sending: false, id: null, name: "", what: "login", gone: 0,  // one unanswered; whose it is, and what; until
            whole: false, ends: null };                              // when that account may go; its CLI's own screen; the
                                                                     // last end that was told

/**
 * A sign-in, or a sign-out, was opened in the pane by this page.
 * @param {string} id the account
 * @param {string} what `login`, `sign-out` or `choice of a sign-in`: the backend's words
 */
export function began(id, what) {
  Object.assign(s, { id, what, gone: 0, name: called(id) });
}

/**
 * What an account is called now, in a sentence, as the backend's words have it.
 * @param {string} id the account
 * @returns {string} e.g. `Claude Code (work)`
 */
function called(id) {
  const state = getState(), one = state && state.sources.find((source) => source.id === id);
  return (one && one.account) || properName(state, id);
}

/**
 * Somebody was signed out with nothing asked, so that no pane was opened: said as the end of one in the pane is.
 * @param {string} id the account
 */
export function signedOut(id) {
  done(`signed out of ${called(id)}`);                               // the backend's words (`model/account.ended`)
}

/**
 * Whether Esc ends what runs in the pane now.
 * @param {object|null} state `model/state.State`
 * @returns {boolean} a sign-in that runs, and leaves Esc to the window
 */
export function escapes(state) {
  const pane = state && state.terminal;                              // as pushed
  return Boolean(pane && pane.kind === "login" && pane.alive && pane.note_click === "cancel");
}

/**
 * Esc pressed outside the pane, with no line, panel or mode of the list's left to close: it ends the sign-in. The key
 * menu at the lower edge lies over nothing: it stays for the next Esc.
 * @returns {boolean} true: it was for the sign-in
 */
export function key() {
  if (!escapes(getState())) return false;                            // nothing runs, or Esc is its own
  cancel();
  return true;                                                       // nothing else follows
}

/**
 * End what runs, once, and say what came of it.
 */
export async function cancel() {
  if (s.sending) return;                                             // one is unanswered
  s.sending = true;
  const answer = await sendCommand("account-cancel");                // the pane is given back before the answer
  s.sending = false;
  if (!answer.ok) return void say(refused("account-cancel", answer.error));  // it had ended by itself
  for (const listener of onCancel.told ?? []) listener();            // nobody waits for it any more
  news(answer.result.said);                                          // cancelled, or the account that went with it
}

/**
 * A press on a session ended it (`js/pane_views`): said, and so is an account that goes with it.
 */
export function left() {
  news(s.whole ? `${s.name}'s login is closed: if you signed in there, you stay signed in`  // the backend's words for it
    : `the ${s.what} was cancelled`);                                // once, in the message line
  s.gone = s.id === null ? 0 : Date.now() + GOES_MS;                 // looked for in the next pushes
}

/**
 * Ctrl+C or Ctrl+D typed into a sign-in, which may end it: an account that then goes is said.
 * @param {?string} chord the key as the key map names it
 */
export function typed(chord) {
  const pane = getState() && getState().terminal;                    // as pushed
  if ((chord === "ctrl+c" || chord === "ctrl+d") && pane && pane.kind === "login" && pane.alive && s.id !== null)
    s.gone = Date.now() + GOES_MS;                                   // looked for in the next pushes
}

/**
 * Be told when a person cancels a sign-in by Esc or by its `cancel`.
 * @param {function(): void} listener called with nothing
 */
export function onCancel(listener) {
  (onCancel.told ??= []).push(listener);                             // on the function: it is asked for by a module that
                                                                     // this one loads, before this one ran
}

/**
 * Whether the account of a sign-in that was left has gone: said once.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const pane = state && state.terminal;                              // as pushed; none yet
  if (pane && pane.kind === "login") s.whole = pane.note_click === "leave";  // Esc is its own
  if (!s.gone || state.sources.some((source) => source.id === s.id)) return;  // nothing to look for, or it is there
  if (Date.now() <= s.gone) say(`${s.name} was not added: nobody signed in`);  // the backend's words for Esc
  s.gone = 0;
}

/**
 * One that ended by itself: what came of it, said once, and until the next press or key, for its person may be in a
 * browser: in green where it worked, in yellow where it failed.
 * @param {object} state `model/state.State`
 */
function told(state) {
  if (!state) return;                                                // none yet: what ends from now on is still told
  const { number, words, tone } = state.sign_in || { number: 0 }, before = s.ends;
  s.ends = number;
  if (before === null || number <= before) return;                   // never one from before this page
  if (tone === "done") done(words, true);
  else if (tone === "news") news(words);                             // its person left it, in this window
  else sayHeld(words);
}

subscribe(follow);                                                   // every push
subscribe(told);
