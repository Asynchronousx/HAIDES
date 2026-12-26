// The one line under New session's box: one thing at a time, in this order. A refusal or a start on its way, in its own
// words; else that nobody is signed in on the chosen account, and what the start does then; else what is out of the
// ordinary about the model (`js/panel_choice`). Empty, there is no line and no gap. `start anyway` stands at its end
// where a key of the person's own may do. It is told to a reader as it changes.
import { aloud } from "./aloud.js";                                  // signs, in words
import { idOf, write } from "./aria.js";                             // what a reader is told
import { note } from "./panel_choice.js";                            // the model's words
import { signedOutWords } from "./panel_with.js";                    // an account nobody is signed in on
import * as terms from "./start_terms.js";                           // the account
import { tell } from "./told.js";                                    // the line a reader hears

let t = null;                                                        // for the panel that is open

/**
 * A panel opens: nothing to say yet.
 * @param {object} parts as `js/new_box.build` gives it
 */
export function begin(parts) {
  t = { parts, words: "", failed: false };
}

/**
 * Say something of a start or of a refusal, until something else is chosen or another start says something.
 * @param {string} words its words; "": nothing more
 * @param {boolean} [failed] a start refused
 */
export function says(words, failed = false) {
  if (!t) return;                                                    // closed meanwhile
  Object.assign(t, { words, failed });
  draw(true);
}

/** Something was chosen: a refusal of what was chosen before says nothing any more. */
export function chosen() {
  if (t.failed) says("");
}

/**
 * Draw the line when it says something else.
 * @param {boolean} [again] said anew: heard even in the same words
 */
export function draw(again = false) {
  const { said, words, anyway, prompt } = t.parts, own = terms.anyway();
  const line = t.words || (terms.signedOut() ? signedOutWords() : note());
  if (words.textContent !== line || again) {
    words.textContent = line;                                        // never HTML
    if (line) tell(aloud(line));
  }
  if (!own && document.activeElement === anyway) prompt.focus();     // it goes: the keys stay in the panel
  anyway.hidden = !own;
  said.hidden = !line && !own;
  words.classList.toggle("problem", t.failed);
  write(prompt, { "aria-invalid": t.failed || null, "aria-errormessage": t.failed ? idOf(words) : null });
  if (t.failed && again) said.scrollIntoView({ block: "nearest" });  // in sight wherever the panel stands
}
