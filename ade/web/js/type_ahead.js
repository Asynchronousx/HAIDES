// What a person types while their session is still opening, kept until it is there and then typed into it, whole: they
// pressed its row and went on typing, and a line whose first letters are gone is another line.
// It stands in a real field in the pane's card, which has the keys as long as a loader does (`js/pane_keys` says when):
// so the browser itself does dead keys, input methods, Backspace and a paste. Nothing of it is seen while it is empty;
// its words stand under the loader's own lines (loading.css). What is typed before the loader is there (`take`, from
// `js/keys`, where nobody's field has the focus) goes into the same field.
// ↵ is never kept: the words stand in the session's input, unsent, and the message line says so.
// Words that could answer a question nobody has read are dropped whole, and that is said (`land`, `risky`: whose session
// it is and what it may ask is `js/pane_keys`'s). The hands that are still typing then are not half a line either: every
// key is kept from the terminal until they rest, press something or use a key that types nothing. The same holds for a
// person who went on typing after a start, with nothing in the field.
import { idOf, write } from "./aria.js";                            // what a reader is told
import { host, MACOS } from "./host.js";                            // whose keys these are
import { refused, say } from "./keymenu.js";                        // the message line

const REST_MS = 600;                                                 // hands that type nothing for this long rest
const SENT = "↵ came too early: your words stand in its line, ↵ sends them";  // the words are there
const ASKS = "not typed: it may ask you something first · type it again";  // the words are gone
const EDITS = new Set(["Backspace", "Delete", "ArrowLeft", "ArrowRight", "Home", "End", "Dead", "Process", "Unidentified",
  "Shift", "Control", "Alt", "AltGraph", "Meta", "CapsLock", "NumLock"]);  // the field's own, and no key by itself
const HELD = new Set(["Shift", "Control", "Alt", "AltGraph", "Meta", "CapsLock", "NumLock"]);  // these alone
const CHORDS = new Set(["a", "c", "v", "x", "z", "backspace", "delete", "arrowleft", "arrowright"]);  // with Ctrl
const OF_A_LINE = new Set(["Backspace", "Enter", "Dead", "Process", "Unidentified"]);  // part of a line that is dropped
const LATE = ["keypress", "beforeinput", "input", "compositionstart", "compositionupdate", "compositionend"];  // of a key
const s = { box: null, field: null, types: () => "",                 // the field; types into the terminal, or why not
  entered: false, gap: false, space: false,                          // a ↵ came; nothing since; a space on its way
  at: -Infinity, letter: -Infinity,                                  // the last key of a line; its last letter, or a ↵
                                                                     // ended it
  dropping: false, said: false };                                    // the line is dropped; that is said

/** Hear every key, once: before the message line, which goes at the next key, and before every terminal. */
export function mount() {
  window.addEventListener("keydown", onDown, true);
  window.addEventListener("pointerdown", rested, true);              // something else is done
  for (const kind of LATE) window.addEventListener(kind, (event) => { if (s.dropping) swallow(event); }, true);
}

/**
 * Build the field in the pane's card, once.
 * @param {HTMLElement} card `js/card`'s, built before
 * @param {function(string): string} types types a text into the pane's terminal; "" or why not
 */
export function build(card, types) {
  s.types = types;
  s.box = document.createElement("div");                             // takes no room in the card (loading.css)
  s.box.className = "type-ahead";
  s.box.hidden = true;                                               // until a loader stands
  s.field = document.createElement("textarea");                      // it keeps a pasted line break
  s.field.rows = 1;
  s.field.placeholder = " ";                                         // the sheet knows an empty one by it
  s.field.spellcheck = false;                                        // it is the session's text
  s.field.autocomplete = "off";
  write(s.field, { "aria-label": "Goes into the session once it is there",  // and the loader's own words with it
    "aria-describedby": idOf(card.querySelector(".pane-card-title")) });
  s.field.addEventListener("keydown", onKey);
  s.field.addEventListener("input", onInput);
  s.box.append(s.field);
  card.append(s.box);                                                // under every line of it
}

/** @param {boolean} on a loader stands: the field can have the keys */
export function show(on) {
  if (s.box.hidden === on) s.box.hidden = !on;                       // when it changed
}

/** The keys to the field, behind what stands in it. */
export function focus() {
  s.field.focus({ preventScroll: true });
}

/**
 * @param {?Element} el what has the focus
 * @returns {boolean} whether it is the field
 */
export function has(el) {
  return s.field !== null && el === s.field;
}

/** Nothing is kept any more: another session, or something else was done. */
export function empty() {
  if (s.field.value) s.field.value = "";                             // nothing left behind
  s.entered = s.gap = s.space = false;
}

/**
 * A key for a session whose loader is not there yet: no field has the focus, so its character is taken from the event.
 * @param {KeyboardEvent} event the key, its default prevented
 */
export function take(event) {
  if (event.key === "Enter" && !event.shiftKey) return enter();
  if (event.key === "Backspace") s.field.value = [...s.field.value].slice(0, -1).join("");  // a whole character
  else if (event.key === "Enter") s.field.value += "\n";             // Shift+↵: a line of the person's own
  else if (letter(event)) s.field.value += event.key;
  else return;                                                       // it types nothing
  onInput();
}

/**
 * Whether the field does something of its own with a key; any other does nothing while it has them (`js/keys`).
 * @param {KeyboardEvent} event the key
 * @returns {boolean} the field's
 */
export function edits(event) {
  if (letter(event) || (event.key === "Enter" && event.shiftKey)) return true;  // typed, a line break included
  if (event.metaKey) return true;                                    // a menu's, or the system's: left to them
  if (event.key === "Insert") return event.shiftKey;                 // a paste
  return event.ctrlKey ? CHORDS.has(event.key.toLowerCase()) || HELD.has(event.key) : EDITS.has(event.key);
}

/**
 * The session's terminal gets the keys, in this same turn: what stands in the field is typed into it, before any later
 * key; or dropped, with what the hands still type.
 * @param {boolean} risky it could answer something that nobody has read
 */
export function land(risky) {
  const text = s.gap ? s.field.value.slice(0, -1) : s.field.value;   // no space of ours at the end
  const words = text + (s.space ? " " : ""), entered = s.entered;    // one that went down and is not in the field yet
  empty();                                                           // once
  if (risky) return drop(words);
  const why = words && s.types(words);                               // characters, as if typed now
  if (why) say(refused("not typed", why)); else if (words && entered) say(SENT);  // unsent
}

/** @param {string} words what is not typed; "": the hands may still be at a line of which nothing was kept */
function drop(words) {
  s.dropping = performance.now() - (words ? s.at : s.letter) < REST_MS;  // they have not rested
  s.said = Boolean(words);
  if (words) say(ASKS);
}

/** ↵ in the field, or before it: the words stay, what comes next stands behind a space. */
function enter() {
  if (!s.field.value) return;                                        // nothing to send
  s.entered = true;                                                  // said once the words are there
  if (!/\s$/.test(s.field.value)) { s.field.value += " "; s.gap = true; }
  s.field.setSelectionRange(s.field.value.length, s.field.value.length);  // on at the end
}

/** @param {KeyboardEvent} event a key in the field: ↵, Tab and Esc do nothing of their own */
function onKey(event) {
  s.space = event.key === " " && letter(event);                      // its character comes with the next event
  const enters = event.key === "Enter" && !event.shiftKey;           // Shift+↵ is a line break here too
  if (!enters && event.key !== "Tab" && event.key !== "Escape") return;  // the browser's
  event.preventDefault();
  if (enters) enter();
}

/** The field's words changed: by the person, whatever way. */
function onInput() {
  s.gap = s.space = false;                                           // something stands behind the ↵
  if (!s.field.value) s.entered = false;                             // all of it taken back
  s.at = s.letter = performance.now();                               // the hands type
}

/**
 * Whether a key types a character: AltGr's too, and a Mac's Option.
 * @param {KeyboardEvent} event the key
 * @returns {boolean} it does
 */
function letter(event) {
  if ([...event.key].length !== 1 || event.metaKey) return false;    // a named key; the system's
  return event.getModifierState("AltGraph") || !(event.ctrlKey || (event.altKey && host() !== MACOS));
}

/**
 * Every key, before anybody has it: when the last letter was typed; and one of a line that is being dropped is kept from
 * the terminal, and takes no message away, until the hands rest or do something else.
 * @param {KeyboardEvent} event the key
 */
function onDown(event) {
  if (HELD.has(event.key)) return;                                   // no key by itself
  const now = event.timeStamp, types = letter(event);                // when it went down, not when the page came to it
  const ofLine = types || OF_A_LINE.has(event.key);                  // a line's own key
  if (s.dropping && ofLine && now - s.at < REST_MS && inTerminal(event)) {
    s.at = now;                                                      // still at it
    if (!s.said) { s.said = true; say(ASKS); }                       // once
    return swallow(event);
  }
  s.dropping = false;
  s.at = ofLine ? now : -Infinity;
  s.letter = types ? now : -Infinity;                                // a line that was ended is no line begun
}

/** @returns {boolean} whether `event` goes to the pane's own terminal */
function inTerminal(event) {
  return event.target instanceof Element && event.target.closest("#term") !== null;
}

/** Something was pressed: what is typed next is meant for what stands there. */
function rested() {
  s.dropping = false;
  s.at = s.letter = -Infinity;
}

/** @param {Event} event kept from everybody: neither the terminal's nor the browser's */
function swallow(event) {
  event.preventDefault();
  event.stopImmediatePropagation();
}
