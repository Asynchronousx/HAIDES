// The edge peek: a region that is not shown on this page, the left
// bar, the key menu, or the file the last fold put away, shown over the centre while the pointer rests at its edge of
// the window, and gone once the pointer has left it (three edges: there is no top line's region, so no top
// edge; the left and right edges start under the window's top bar, `js/topbar`, which no peek covers). It is this
// page's own, as which panel is open is:
// nothing is sent to open or close one (the right edge asks `folded-file`, the one command a peek sends), and nothing
// of it is pushed or kept. The region itself is shown, with its one mount and its listeners, out of the flow while it
// carries the class `peek` (`peek.css`): the centre keeps its box and the terminal its size. Opening and closing never
// move the keyboard focus, and no key is listened to here. `js/layout` goes on hiding the regions; a region it shows
// for real ends its peek, learnt from the region itself (its `hidden`), never from a push.
// The slide: in from outside its edge and back to it, 150 ms each way (`peek.css`),
// in four states (`in`, `shown`, `out`, `gone`); the pointer back during the out turns it back from where it is. Another
// edge, a panel opened, the setting turned off, a region shown for real end a peek at once; under reduced motion
// nothing moves. Over a panel already open only the left edge opens: the list, from which a row is pressed.
// The lower edge is wider in the pane: the margin under its last line of text belongs to it (`FOOT_PX`), so that a pointer
// need not touch the window's very edge, where a desktop has its dock or its own hold on the window's size.
import { sendCommand } from "./api.js";                              // the one way out: the right edge's read
import * as filepane from "./filepane.js";                          // draws the file a fold put away

const ZONE_PX = 2;                                                   // within this of an edge, the pointer is at it
const FOOT_PX = 8;                                                   // and of the lower one in the pane, in the 100 % scale
const REST_MS = 300;                                                 // resting this long at an edge opens its region
const LEAVE_MS = 300;                                                // out of the peek this long, it closes
const REGIONS = { left: "bar", bottom: "keymenu", right: "filepane" };  // edge → region id
const CORNER_FIRST = ["left", "right", "bottom"];                    // at a corner the side columns win
const PEEK = "peek";                                                 // the class `peek.css` shows a region by
const IN = "peek-in", OUT = "peek-out";                              // the two slides' classes (peek.css)
const MOTION_MS = 150, MARGIN_MS = 250;                              // a slide's length; how late its end may come
const $ = (side) => document.getElementById(REGIONS[side]);          // an edge's region
let on = false;                                                      // the setting as pushed (nothing before a state)
let foot = FOOT_PX;                                                  // the lower edge's zone in the pane, in window pixels
let panelOpen = false;                                               // a panel takes the centre in this page
let open = null;                                                     // the edge whose region is shown, or null
let resting = null;                                                  // {side, timer}: the edge the pointer rests at
let leaving = null;                                                  // the timer that closes the peek
let pointer = null;                                                  // the last place of the pointer in the window
let asked = 0;                                                       // the right edge's last read: older answers drop
let askedHere = false;                                               // the right edge asked once since the pointer came
let phase = "gone";                                                  // `in`, `shown`, `out` or `gone`
let box = null;                                                      // the region's box in place, read at `show`
let ending = null;                                                   // {region, timer, listener}: a slide's end awaited
let calm = false;                                                    // `prefers-reduced-motion: reduce`: no slide

/**
 * Listen to the pointer and to the four regions, once. Every listener is in the capture phase of the window, so that
 * nothing inside the page (the terminal's widget, a list) keeps a move from it.
 */
export function mount() {
  window.addEventListener("pointermove", onMove, true);              // where the pointer is
  window.addEventListener("pointerdown", stopResting, true);         // a press: nothing opens from it
  document.addEventListener("mouseout", (event) => {                 // the pointer left something
    if (event.relatedTarget === null) leftWindow();                  // for nothing: it left the window
  }, true);
  document.addEventListener("ade:panel-shown", (event) => {         // a panel opened or closed in this page
    panelOpen = event.detail !== null;                              // which one is the panel's own business
    if (panelOpen) shut();                                          // none over an open panel
  });
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");  // the person's own setting
  calm = motion.matches;                                             // read once
  motion.addEventListener("change", (event) => { calm = event.matches; });  // and on its change
  const watch = new MutationObserver(shownForReal);                  // a region's `hidden`, whoever sets it
  for (const side of Object.keys(REGIONS)) watch.observe($(side), { attributes: true, attributeFilter: ["hidden"] });
}

/**
 * Take the setting from the pushed state; called at every push. Nothing else of the state is read here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const was = on;                                                    // the setting as last pushed
  on = state.settings.values.edge_peek === "on";                     // `on` at a first start
  foot = FOOT_PX * (Number(state.settings.vars["--zoom"]) || 1);     // as large as the page is drawn
  if (was && !on) shut();                                            // turned off: nothing stays shown
}

/**
 * A move of the pointer: the peek stays while the pointer is in it and closes a moment after it left; an edge the
 * pointer reaches starts its rest, and a move away from it ends the rest.
 * @param {PointerEvent} event the move
 */
function onMove(event) {
  if (event.pointerType !== "mouse") return;                         // a pen or a finger: no edge of its own
  pointer = { x: event.clientX, y: event.clientY };                  // kept for the right edge's late answer
  if (event.buttons) return stopResting();                           // a drag or a selection reached an edge
  if (open && inside(open, pointer)) { turnBack(); return stay(); }  // in the peek: it stays (back in, if going)
  if (open && phase !== "out" && !leaving) leaving = setTimeout(close, LEAVE_MS);  // out of it: gone in a moment
  const side = edgeAt(pointer);                                      // the edge the pointer is at, if any
  if (side !== "right") askedHere = false;                           // away from it: the next stay asks again
  if (resting && resting.side === side) return;                      // resting there: its timer runs
  stopResting();                                                     // another edge, or none
  if (side) resting = { side, timer: setTimeout(() => rested(side), REST_MS) };  // rests from now
}

/**
 * The pointer rested at an edge: its region is shown (the right edge asks for its file first).
 * @param {string} side `left`, `bottom` or `right`
 */
function rested(side) {
  resting = null;                                                    // the rest is over
  if (!can(side)) return;                                            // shown meanwhile, a panel, the setting
  if (side === "right") return askedHere || askFile();              // only the file a fold put away, once a stay
  show(side);                                                        // the region, over the centre
}

/**
 * The right edge: ask the backend which file the last fold put away, and show it when there is one and the pointer
 * is still at that edge.
 */
function askFile() {
  askedHere = true;                                                  // not again until the pointer left the edge
  const mine = ++asked;                                              // this read's number
  sendCommand("folded-file").then((answer) => {                      // the one command a peek sends
    if (mine !== asked || !answer.ok || !answer.result) return;      // overtaken, refused, or nothing put away
    if (!pointer || edgeAt(pointer) !== "right" || !can("right")) return;  // the pointer went, or it cannot open
    filepane.peek(answer.result);                                    // drawn as the pane draws it, as a look
    show("right");                                                   // then shown
  });
}

/**
 * Show an edge's region over the centre (the one peek at a time): it slides in from outside its edge.
 * @param {string} side the edge
 */
function show(side) {
  if (open) end();                                                   // the one before goes at once, an outgoing one too
  const region = $(side);                                            // the region itself
  region.classList.add(PEEK);                                        // peek.css shows it out of the flow
  open = side;                                                       // shown
  box = region.getBoundingClientRect();                              // in place: no slide has started yet
  phase = calm ? "shown" : "in";                                     // no motion under reduced motion
  if (calm) return;                                                  // in place at once
  region.classList.add(IN);                                          // the slide in (peek.css)
  awaitEnd(region, () => { region.classList.remove(IN); phase = "shown"; });  // in place
}

/**
 * Start the peek's slide out; the class goes at its end (at once under reduced motion). A rest at another edge goes on.
 */
function close() {
  stay();                                                            // no close pending any more
  if (!open || phase === "out") return;                              // nothing shown, or going already
  if (calm) return end();                                            // nothing moves: gone at once
  const region = $(open), back = slideOut(region);                   // a slide out turned back, still running
  if (back) back.reverse();                                          // out again, from where it is
  else { region.classList.remove(IN, OUT); void region.offsetWidth; region.classList.add(OUT); }  // a fresh slide out
  phase = "out";                                                     // going
  awaitEnd(region, end);                                             // the class goes at its end
}

/** The pointer came back into a peek that is sliding out: the slide turns back from where it is. */
function turnBack() {
  const region = phase === "out" && $(open), out = region && slideOut(region);  // the slide out under way
  if (!out) return;                                                  // nothing going (its end comes as armed)
  out.reverse();                                                     // back in, from where it is
  phase = "in";                                                      // coming back
  awaitEnd(region, () => { region.classList.remove(OUT); phase = "shown"; });  // in place
}

/** End the peek at once, whatever it is doing: its region back to hidden, in the flow. */
function end() {
  stay();                                                            // no close pending any more
  disarm();                                                          // no slide's end awaited
  if (!open) return;                                                 // nothing shown
  $(open).classList.remove(PEEK, IN, OUT);                           // back to hidden, in the flow
  if (open === "right") filepane.unpeek();                           // the file pane as it was
  [open, phase, box] = [null, "gone", null];                         // gone
}

/**
 * Close the peek at once and forget any rest or read under way (a panel, the setting off): nothing of it is left.
 */
function shut() {
  stopResting();                                                     // nothing opens next
  asked += 1;                                                        // a read still under way is dropped
  end();                                                             // the peek shown, if any, at once
}

/**
 * Wait for a region's slide to end (`animationend`, or a bound: its length and a margin); `done` runs once, for it.
 * @param {HTMLElement} region the region that slides
 * @param {function(): void} done what its end does
 */
function awaitEnd(region, done) {
  disarm();                                                          // one wait at a time
  const finish = () => { if (ending && ending.region === region) { disarm(); done(); } };  // once, this region
  const listener = (event) => { if (event.target === region) finish(); };  // its own slide, not a child's
  region.addEventListener("animationend", listener);                 // the slide's end
  ending = { region, listener, timer: setTimeout(finish, MOTION_MS + MARGIN_MS) };  // or the bound
}

/** Stop waiting for a slide's end. */
function disarm() {
  if (!ending) return;                                               // nothing awaited
  clearTimeout(ending.timer);                                        // the bound
  ending.region.removeEventListener("animationend", ending.listener);  // the end
  ending = null;                                                     // none
}

/**
 * The region's slide out (`peek-out-<edge>`), while the browser has it; undefined otherwise.
 * @param {HTMLElement} region the region
 * @returns {Animation|undefined} its CSS animation
 */
function slideOut(region) {
  return region.getAnimations().find((a) => String(a.animationName).startsWith(OUT));  // the CSS animation
}

/**
 * The pointer is in the peek: a close pending is called off.
 */
function stay() {
  if (leaving) clearTimeout(leaving);                                // no close
  leaving = null;                                                    // none pending
}

/**
 * The rest at an edge ends without opening.
 */
function stopResting() {
  if (resting) clearTimeout(resting.timer);                          // its timer stops
  resting = null;                                                    // no edge rested at
}

/**
 * The pointer left the window: it did not rest at the edge it left by, and it is no longer in the peek.
 */
function leftWindow() {
  stopResting();                                                     // nothing opens
  pointer = null;                                                    // nowhere in the window
  askedHere = false;                                                 // a new stay when it comes back
  if (open && phase !== "out" && !leaving) leaving = setTimeout(close, LEAVE_MS);  // the peek goes in a moment
}

/**
 * A region's `hidden` changed: a region shown for real ends its peek, and the rest at its edge.
 * @param {MutationRecord[]} records the changes
 */
function shownForReal(records) {
  for (const { target } of records) {                                // each region that changed
    if (target.hidden) continue;                                     // still hidden: a peek may stay
    if (open && $(open) === target) end();                           // in the flow now: the peek's classes go at once
    if (resting && $(resting.side) === target) stopResting();        // nothing to open there any more
  }
}

/**
 * Whether an edge's region may open now: the setting on, the region not shown on this page, and no panel open, but
 * at the left edge: the list may cover a panel (a row pressed in it closes the panel first, as everywhere).
 * @param {string} side the edge
 * @returns {boolean} it may open
 */
function can(side) {
  return on && (side === "left" || !panelOpen) && $(side).hidden;    // hidden, whatever hid it
}

/**
 * The edge the pointer is at, among those whose region may open; at a corner the side columns win.
 * @param {{x: number, y: number}} p the pointer, in the window's pixels
 * @returns {string|null} the edge, or null
 */
function edgeAt(p) {
  const under = p.y >= document.getElementById("topbar").getBoundingClientRect().bottom;  // below the top bar
  const at = {                                                       // within the zone of each edge
    left: p.x < ZONE_PX && under,                                    // the first two columns of pixels
    right: p.x >= window.innerWidth - ZONE_PX && under,             // the last two
    bottom: p.y >= window.innerHeight - ZONE_PX || atFoot(p),       // the last two rows, or the pane's margin
  };
  return CORNER_FIRST.find((side) => at[side] && can(side)) || null;  // the first that may open
}

/**
 * Whether the pointer is in the margin under the pane's last line of text. The session alone has none: its text goes to
 * the window's edge.
 * @param {{x: number, y: number}} p the pointer
 * @returns {boolean} in it
 */
function atFoot(p) {
  if (p.y < window.innerHeight - foot || document.getElementById("app").hasAttribute("data-alone")) return false;
  const pane = document.getElementById("pane").getBoundingClientRect();  // read only when the pointer is that low
  return p.x >= pane.left && p.x < pane.right && p.y < pane.bottom;  // its columns; nothing of ours under it
}

/**
 * Whether the pointer is in the peek: over the region's box in place (never the box of a slide under way), or between
 * it and the window's edge it opened from.
 * @param {string} side the edge it opened from
 * @param {{x: number, y: number}} p the pointer
 * @returns {boolean} in it
 */
function inside(side, p) {
  const r = phase === "shown" ? $(side).getBoundingClientRect() : box;  // as drawn in place
  const x = p.x >= (side === "left" ? -1 : r.left) && p.x < (side === "right" ? Infinity : r.right);  // its columns
  const y = p.y >= r.top && p.y < (side === "bottom" ? Infinity : r.bottom);  // its rows
  return x && y;                                                     // both
}
