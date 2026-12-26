// Four rules for every key, before any module of the page hears it.
//
// A ↵ or a space acts where it went down, and nowhere else. The ↵ that ends a field gives the keys back to the session
// at once, and the browser types a key's character where the keys are by then: the ↵ of a rename answered what the
// session was asking its person. Held down it would go on there, and in a button that got the keys it would press it.
//
// A key held down is one press. An act that asks for a second press had both from one `d` that was held too long, and
// one session after the other left the list. It goes on where it types, in the terminal or the field it went down in,
// and where it moves or zooms (`GOES_ON`, by the key map; an arrow, a Tab, the pages by their names); one that opened a
// field types nothing into it.
//
// What is typed on when its field went away by itself, with the row it stood in say, goes nowhere until its person
// rests for a moment (`RESTS_MS`): nobody has the keys then, and the list would act on every letter.
//
// A key that goes down while a letter is being composed (a word chosen in Japanese, an accent on a Mac) is the
// composing's: its ↵ takes the word, its Esc drops it. On a Mac such a key keeps its own name and only the event says
// so: half a prompt was sent by it, half a name kept. A terminal's widget composes by itself and goes on hearing them.
import { chordOf, isWindowChord } from "./keys.js";                  // a key's name in the key map
import { getState } from "./store.js";                               // the key map, as pushed

const PRESSES = new Set(["Enter", " "]);                            // the keys that end, or press, what has them
const NAMED = new Set(["Enter", "Escape", "Dead"]);                  // pressed as a letter is, but with a name; any
                                                                     // other key with a name moves, or does nothing
const GOES_ON = new Set(["page:up", "page:down", "page:move-up", "page:move-down", "page:switch",
  "zoom-in", "zoom-out"]);                                           // what a held key does again and again
const TERMINAL = ".xterm";                                           // a terminal widget, any part of it
const FIELD = "input, textarea";                                     // where a person writes
const CONTROL = "button, [role=button]";                             // what a space presses
const RESTS_MS = 1000;                                               // no hand that types on waits as long
let down = null, when = 0;                                           // where the last of them went down, and when

/**
 * Hold the rules, once, before the first module that listens for keys.
 */
export function mount() {
  window.addEventListener("keydown", onDown, true);                  // capture, on the window: nobody is before it
  window.addEventListener("keypress", onlyHere, true);               // the character it types
}

/**
 * A key goes down, or is held down.
 * @param {KeyboardEvent} event the key
 */
function onDown(event) {
  const composes = event.isComposing && !(event.target instanceof Element && event.target.closest(TERMINAL));
  if (composes) return void event.stopImmediatePropagation();        // the browser goes on with it, no module of ours
  const pressed = event.key.length === 1 || NAMED.has(event.key);    // not one that moves something, by its name
  if (event.repeat) return void (pressed && !goesOn(event) && drop(event));  // held: it was pressed already
  const typesOn = orphan(event) && event.timeStamp - when < RESTS_MS;  // meant for a field that is no more
  when = event.timeStamp;
  if (typesOn) return drop(event);
  down = event.target;                                               // a new one
}

/**
 * Whether nobody has the keys because the field that had them is gone from the page.
 * @param {KeyboardEvent} event the key
 * @returns {boolean} never for a chord that acts wherever the focus is
 */
function orphan(event) {
  const left = down instanceof Element && down.matches(FIELD) && !down.isConnected;  // taken away under the hand
  return event.target === document.body && left && !isWindowChord(event);
}

/**
 * Whether a key that is held down does again what its press did.
 * @param {KeyboardEvent} event its repeat
 * @returns {boolean} true: it types where it began, moves, zooms, or a space scrolls
 */
function goesOn(event) {
  const at = event.target instanceof Element ? event.target : document.body, state = getState();
  const typed = at.closest(TERMINAL) || at.matches(FIELD);           // somewhere to write
  if (typed && !isWindowChord(event)) return at === down && (Boolean(at.closest(TERMINAL)) || !ends(event, at));
  return GOES_ON.has(state?.keys[chordOf(event)]) || (event.key === " " && !at.closest(CONTROL));
}

/**
 * Whether a key ends a field, where it would type nothing: Esc, and ↵ but for a new line.
 * @param {KeyboardEvent} event the key
 * @param {Element} field where it is pressed
 * @returns {boolean} true: pressed once
 */
function ends(event, field) {
  return event.key === "Escape" || (event.key === "Enter" && !(event.shiftKey && field.matches("textarea")));
}

/**
 * Drop the character of a ↵ or a space that went down on something else than what has the keys now.
 * @param {KeyboardEvent} event the character
 */
function onlyHere(event) {
  if (PRESSES.has(event.key) && down && down !== event.target) drop(event);
}

/** @param {KeyboardEvent} event a key that does nothing: no text, no press of a button, no terminal that sends it */
function drop(event) {
  event.preventDefault();
  event.stopImmediatePropagation();
}
