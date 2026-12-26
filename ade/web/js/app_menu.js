// What the application's own menu asks of the page, on the one system that has such a menu (`shell/menu.js`): «New
// Session…», «Settings…» and «Help» do what their keys in the list do (`js/keys` `run`), wherever the keys are at that
// moment. One whose panel is open already changes nothing: what is typed in it stays, and so does who gets the keys
// back. Nothing while the window's own question stands (`js/closing`): it is answered first.
import { asks } from "./closing.js";                                 // the question, open or not
import { run } from "./keys.js";                                     // what a key does
import { onMenu } from "./shell_bridge.js";                          // the menu, or none
import { getState } from "./store.js";                               // nothing before the first push

const WORDS = ["new", "settings", "help"];                           // what an entry may ask for: a panel's name
let shown = null;                                                    // the panel that has the centre, by its name

/**
 * Listen, once (`js/main`).
 */
export function mount() {
  document.addEventListener("ade:panel-shown", (event) => { shown = event.detail; });  // told by each, null: closed
  onMenu(chosen);                                                    // false in a browser: no such menu
}

/**
 * An entry was chosen.
 * @param {string} word one of `WORDS`; anything else is let be
 */
function chosen(word) {
  if (!WORDS.includes(word) || !getState() || word === shown || asks()) return;  // nothing to open now
  run(`page:${word}`);                                               // as its key in the list
}
