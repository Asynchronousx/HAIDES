// What a first press says, right under the line that was pressed (the box of the accounts, `js/accounts_list`; the menu
// under an account's name, `js/popup_menu`): words of their own in yellow, broken where they must be, with air round
// them; a press on them is the second press. The room opens downwards, so that the pressed line stays where it is. When
// the words go, no line may move away under the pointer: while the pointer is on a line below, the words are taken away
// and their room stays, until it leaves the box.
import { write } from "./aria.js";                                   // what a reader is told

/**
 * Say it under a line. What was said under another line of the same box is over.
 * @param {HTMLElement} line the pressed line, in its box
 * @param {string} words what the second press does
 * @param {function(): void} again the second press
 */
export function sayUnder(line, words, again) {
  const el = document.createElement("div");                          // a line of the box
  el.className = "said-under twice";                                 // menu.css; yellow: accent.css
  el.textContent = words;                                            // never HTML
  write(el, { "aria-hidden": "true" });                              // heard as it is said (`js/told`)
  el.addEventListener("click", again);                               // the words ask for it
  forgetUnder(line.parentElement);                                   // one at a time
  const old = line.nextElementSibling;                               // the room of one before, kept under this line
  if (old && old.matches(".said-under")) old.remove();               // its place is taken
  line.after(el);                                                    // under it: what is above stays
  el.scrollIntoView({ block: "nearest" });                           // seen, in a box that scrolls
}

/**
 * The words are over: gone, or their room kept while the pointer is under them.
 * @param {?HTMLElement} box the box they stand in; null: closed meanwhile
 */
export function forgetUnder(box) {
  for (const el of box ? box.querySelectorAll(".said-under:not(.over)") : []) {
    if (!pointed(el)) { el.remove(); continue; }                     // nothing under the pointer moves
    el.classList.add("over");                                        // no words, and nothing to press
    box.addEventListener("pointerleave", () => el.remove(), { once: true });  // then its room too
  }
}

/**
 * Whether the pointer is on something below.
 * @param {HTMLElement} el the words
 * @returns {boolean} it would move with them
 */
function pointed(el) {
  for (let next = el.nextElementSibling; next; next = next.nextElementSibling) if (next.matches(":hover")) return true;
  return false;
}
