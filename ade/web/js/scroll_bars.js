// Thin thumbs over the page's scrolled regions (the person: «why dont we have a scrolling bar in our sessions?»).
// Chromium's own bars take width on Linux (every row narrows, or the width jumps when a region starts to overflow),
// so the regions keep `scrollbar-width: none` and this module draws a thumb over each one's right edge: shown while
// the pointer is over the region or its thumb, and for 500 ms after a scroll (as xterm's own bar in the shells), then
// faded by scroll_bars.css; never while the content fits. A drag on a thumb scrolls its region. Every thumb lives in
// one layer, a direct child of `body` made here, never inside a region: a change inside the bar wakes its lists'
// observer (`js/scroll_native`), which would put each notch back. The layer is the only part of the page this module
// changes. It has no wheel or key listener and takes no focus: the browser keeps scrolling each region by its own
// distance. A frame is asked only after a scroll, a resize, a pointer move that changed what is hovered, or a change of
// a region's own box, hidden by a key say: its thumb goes with it. Nothing runs at rest. The lists of
// `js/scroll.makeList` hide rows and say `… n more`; they are not scrolled, and get none.
// The left bar's two lists get none either (the person: «the scroll bar on the left side … needs to go»): they
// scroll by the wheel and show no thumb; the Diff tab, the file pane, the panels and a subagent's view keep theirs.
import { mute } from "./aria.js";                                    // what a reader is told: nothing here

const SCROLLERS = ".diff-scroll, .file-body, #panel, #session-tab .agent-view .items";  // the regions
const SHOWN_MS = 500;                                                // shown after a scroll, as xterm's bar
const MIN_THUMB = 4;                                                 // a thumb is at least four widths high
const layer = { el: null, bars: new Map(), over: null, drag: null, asked: false, boxes: null };  // the thumbs, the
                                                                     // pointer, who says that a region's box changed

/**
 * Make the layer and listen on the document, once (`js/main`).
 */
export function mount() {
  layer.el = document.createElement("div");                          // every thumb's parent
  layer.el.className = "scroll-bars";                                // scroll_bars.css: over everything
  mute(layer.el);                                                    // the pointer's: a reader scrolls by reading
  document.body.append(layer.el);                                    // outside every region
  document.addEventListener("scroll", scrolled, { capture: true, passive: true });  // any region's scroll
  document.addEventListener("pointermove", moved, { capture: true, passive: true });  // what the pointer is over
  document.documentElement.addEventListener("pointerleave", () => hover(null));  // out of the window
  window.addEventListener("resize", ask);                            // the regions' boxes moved
  layer.boxes = new ResizeObserver(ask);                             // or one alone: hidden, shown, wider
}

/**
 * A region scrolled: its thumb shown for `SHOWN_MS`, and a frame asked when that time ends.
 * @param {Event} ev the scroll, captured on the document
 */
function scrolled(ev) {
  const el = ev.target;                                              // what scrolled
  if (!(el instanceof Element) || !el.matches(SCROLLERS)) return;    // the document, or another element
  const bar = barOf(el);                                             // its thumb
  bar.until = performance.now() + SHOWN_MS;                          // shown until then
  clearTimeout(bar.timer);                                           // one end at a time
  bar.timer = setTimeout(ask, SHOWN_MS + 20);                        // hidden then, unless hovered
  ask();                                                             // placed at the next frame
}

/**
 * The pointer moved: a drag in progress scrolls its region; else the region (or thumb) under it is noted, and a frame
 * asked only when that changed.
 * @param {PointerEvent} ev the move
 */
function moved(ev) {
  if (layer.drag) return dragTo(ev);                                 // a thumb held
  const at = ev.target instanceof Element ? ev.target : null;        // what is under the pointer
  const thumb = at && at.closest(".scroll-thumb");                   // one of the thumbs
  hover(thumb ? thumb.scroller : (at && at.closest(SCROLLERS)) || null);  // its region, or the one under it
}

/**
 * The region the pointer is over now (or none): a frame when it changed.
 * @param {Element|null} el the region
 */
function hover(el) {
  if (el === layer.over) return;                                     // nothing changed: no frame
  layer.over = el;                                                   // noted
  if (el) barOf(el);                                                 // its thumb made, when it has none
  ask();                                                             // drawn at the next frame
}

/**
 * The thumb of a region, made once in the layer: hidden, with no pointer events, until it is placed.
 * @param {Element} el the region
 * @returns {{thumb: HTMLElement, until: number, timer: number}} its thumb and when it hides
 */
function barOf(el) {
  let bar = layer.bars.get(el);                                      // made already?
  if (bar) return bar;                                               // as it is
  const thumb = document.createElement("div");                       // the thumb
  thumb.className = "scroll-thumb";                                  // scroll_bars.css
  thumb.scroller = el;                                               // its region, for the pointer
  thumb.addEventListener("pointerdown", (ev) => grab(ev, el));       // a drag scrolls the region
  layer.el.append(thumb);                                            // in the one layer
  bar = { thumb, until: 0, timer: 0 };                               // hidden
  layer.bars.set(el, bar);                                           // kept
  layer.boxes.observe(el);                                           // until it is hidden, or gone
  return bar;                                                        // made
}

/**
 * A region that is not drawn any more, closed or replaced: its thumb goes at once, with no fade over what stands there
 * now, and a drag of it ends. Another is made when the pointer or a scroll asks for one.
 * @param {Element} el the region
 * @param {{thumb: HTMLElement, timer: number}} bar its thumb
 */
function drop(el, bar) {
  bar.thumb.remove();                                                // out of the layer
  clearTimeout(bar.timer);                                           // no frame for it
  layer.boxes.unobserve(el);                                         // nor for its box
  layer.bars.delete(el);                                             // forgotten
  if (layer.over === el) layer.over = null;                          // the pointer is over something else
  if (layer.drag && layer.drag.el === el) layer.drag = null;         // the thumb it held is gone
}

/**
 * Ask one frame for the thumbs, once.
 */
function ask() {
  if (layer.asked) return;                                           // asked already
  layer.asked = true;                                                // once
  requestAnimationFrame(draw);                                       // at the frame
}

/**
 * Place every thumb: a region hidden or gone from the page loses its thumb; a thumb is shown over its region's right
 * edge while the region overflows and is hovered, held, or was scrolled less than `SHOWN_MS` ago; else hidden.
 */
function draw() {
  layer.asked = false;                                               // a new frame may be asked
  const now = performance.now(), size = barSize();                   // the time; the thumb's width
  for (const [el, bar] of layer.bars) {                              // every region seen
    if (!el.getClientRects().length) { drop(el, bar); continue; }    // closed, or redrawn as another one
    const fits = el.scrollHeight <= el.clientHeight + 1;             // nothing to scroll
    const held = layer.drag && layer.drag.el === el;                 // its thumb dragged
    const shown = !fits && (held || layer.over === el || now < bar.until);  // wanted on screen
    if (shown) place(el, bar.thumb, size);                           // over its right edge
    bar.thumb.classList.toggle("shown", shown);                      // drawn, or faded out
  }
}

/**
 * Put a thumb over its region's right edge: its height the share of the region's content in view, its top the share
 * scrolled past.
 * @param {Element} el the region
 * @param {HTMLElement} thumb its thumb
 * @param {number} size the thumb's width, px
 */
function place(el, thumb, size) {
  const r = el.getBoundingClientRect(), room = el.clientHeight;      // where the region is; its visible height
  const h = Math.max(MIN_THUMB * size, room * room / el.scrollHeight);  // the share in view, not too short
  const top = r.top + el.clientTop + (room - h) * el.scrollTop / (el.scrollHeight - room);  // the share scrolled
  thumb.style.transform = `translate(${r.right - size}px, ${top}px)`; // at the right edge
  thumb.style.height = `${h}px`;                                     // its length
}

/**
 * A press on a shown thumb: held, the region scrolled by the pointer's moves until it is released.
 * @param {PointerEvent} ev the press
 * @param {Element} el the thumb's region
 */
function grab(ev, el) {
  ev.preventDefault();                                               // no focus moves, no text is selected
  ev.target.setPointerCapture(ev.pointerId);                         // its moves come here wherever it goes
  layer.drag = { el, y: ev.clientY, top: el.scrollTop };             // where it started
  const end = () => { layer.drag = null; ask(); };                   // released
  ev.target.addEventListener("pointerup", end, { once: true });      // let go
  ev.target.addEventListener("pointercancel", end, { once: true });  // or taken away
}

/**
 * A held thumb moved: its region scrolled so that the thumb follows the pointer.
 * @param {PointerEvent} ev the move
 */
function dragTo(ev) {
  const { el, y, top } = layer.drag, room = el.clientHeight;         // the region; where the drag started
  const h = Math.max(MIN_THUMB * barSize(), room * room / el.scrollHeight);  // the thumb's length
  el.scrollTop = top + (ev.clientY - y) * (el.scrollHeight - room) / Math.max(1, room - h);  // the content follows
}

/**
 * The thumb's width as drawn: `--bar-size` on `body` (scroll_bars.css), in px.
 * @returns {number} px
 */
function barSize() {
  return parseFloat(getComputedStyle(document.body).getPropertyValue("--bar-size")) || 0;  // the measure, zoomed
}
