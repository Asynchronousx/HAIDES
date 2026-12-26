// The quick commands: the key menu (`#keymenu`, drawn by `js/keymenu`) while the person's setting `quick_commands` is
// `asked`, or not told. Closed, nothing of it stands in the window: the session and the list run to the lower edge. The reserved
// chord (`ctrl+q`) opens it as the keys leave the session for the list, whose keys it shows; the chord again, Esc, or
// the keys back in the session or a shell (a press there, `enter`) closes it. This page's own, as which panel is open
// is: nothing is sent, another page shows nothing of it, and every page starts with it closed. With the setting
// `always` the menu stands there, and nothing here acts. The session changes its size ONCE for each opening and
// each closing, after the motion, never in its frames (each change makes the session's program draw itself again):
// opening, the menu slides in over the lower edge (the class `laid`, centre.css: out of the flow) and takes its row
// of the grid at the end; closing, it slides out of its row, which goes at the end. Turned back halfway, it never
// changes it. With less motion asked for, both are at once; so they are from the lower edge's peek (it stands there
// already) and from the session alone (the list comes back at the same draw). `js/layout` stays the one writer of the
// menu's `hidden`: it asks `here`, and draws again at `ade:quick`.
import { placeOf, where } from "./keys_here.js";                     // whose keys they are, and were

const MOTION_MS = 150, MARGIN_MS = 250;                              // the slide's length; how late its end may come
const UP = [{ transform: "translateY(100%)" }, { transform: "none" }];  // from under the window's edge to its place
const LAID = "laid";                                                 // over the lower edge (centre.css)
let app = null, bar = null;                                          // `#app`, and the menu's region
let phase = "closed";                                                // `opening`, `open`, `closing` or `closed`
let byChord = false;                                                 // the setting keeps it closed until the chord
let alone = false;                                                   // the session alone, as last drawn
let back = "terminal";                                               // who gets the keys at its closing
let slide = null, bound = null;                                      // the motion under way, and its latest end

/**
 * Follow the keys, once: in the session or in a shell again, the menu closes.
 * @param {HTMLElement} root the `#app` element
 */
export function mount(root) {
  [app, bar] = [root, root.querySelector("#keymenu")];               // where it stands
  document.addEventListener("focusin", () => {                       // the keys moved
    if (["term", "shell"].includes(where())) close();                // to a session or a shell: they have them already
  });
}

/**
 * What the layout knows, at each of its draws and before it writes the menu's `hidden`: a setting changed to `always`,
 * or a fold to the session alone, ends it at once.
 * @param {boolean} closes the setting keeps the menu closed until the chord
 * @param {boolean} one the window is the session alone now
 */
export function follow(closes, one) {
  const folded = one && !alone;                                      // the fold came after it opened
  [byChord, alone] = [closes, one];                                  // as pushed
  if (phase !== "closed" && (!closes || folded)) { phase = "closed"; still(); }  // the caller draws it
}

/**
 * Whether the menu stands in the window by the chord, its motions included.
 * @returns {boolean} drawn
 */
export function here() {
  return phase !== "closed";                                         // on its way out too
}

/**
 * Whether it is on its way out: what it shows stays as it is until it is gone.
 * @returns {boolean} closing
 */
export function leaving() {
  return phase === "closing";                                        // its keys are drawn again after
}

/**
 * Open it, before the caller moves the keys to the list; already open, or always there, nothing.
 */
export function open() {
  if (!byChord || phase === "open" || phase === "opening") return;   // nothing to open
  const place = placeOf(document.activeElement);                     // who has the keys now
  back = place === "shell" ? place : "terminal";                     // the drawer's shell, else what is under the tabs
  if (phase === "closing") return move("opening");                   // turned back, from where it is
  const standing = bar.classList.contains("peek") || app.hasAttribute("data-alone");  // no motion of its own
  bar.classList.toggle(LAID, !standing);                             // over the lower edge while it moves
  phase = "opening";                                                 // it stands in the window from here
  drawn();                                                           // the menu shown
  if (standing) settle(); else move("opening");                      // its row at once, or after the motion
}

/**
 * Close it.
 * @param {boolean} [give] the keys go back to who had them
 * @returns {boolean} whether it was open
 */
export function close(give = false) {
  if (phase !== "open" && phase !== "opening") return false;         // nothing to close
  move("closing");                                                   // the session's size after it
  if (give) document.dispatchEvent(new CustomEvent("ade:focus", { detail: back }));  // `js/main` routes it
  return true;                                                       // it was open
}

/**
 * One motion, or the one under way turned back; at once with less motion asked for.
 * @param {string} to `opening` or `closing`
 */
function move(to) {
  phase = to;                                                        // its way
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return settle();  // no motion
  if (slide) slide.reverse();                                        // from where it is
  else slide = bar.animate(UP, { duration: MOTION_MS, easing: "ease-out", fill: "both",
    direction: to === "opening" ? "normal" : "reverse" });           // on `transform` alone: nothing is laid out
  slide.onfinish = settle;                                           // its end
  clearTimeout(bound);                                               // one end at a time
  bound = setTimeout(settle, MOTION_MS + MARGIN_MS);                 // a window that draws no frame has no end
}

/**
 * The motion is over: the menu takes its row of the grid, or is gone, and the session its new size, once.
 */
function settle() {
  phase = phase === "opening" ? "open" : "closed";                   // where it went
  still();                                                           // nothing moves, nothing laid over
  drawn();                                                           // the session gives way, or has its room back
}

/** No motion under way, nothing laid over the edge. */
function still() {
  clearTimeout(bound);                                               // no end awaited
  if (slide) { slide.onfinish = null; slide.cancel(); }              // its last frame goes with it
  slide = null;                                                      // none
  bar.classList.remove(LAID);                                        // in the flow
}

/** Tell who draws it (`js/layout`, `js/keymenu`), now. */
function drawn() {
  document.dispatchEvent(new CustomEvent("ade:quick"));              // heard before this returns
}
