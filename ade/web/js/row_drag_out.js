// A session dragged out of the left bar into a window of its own. A row is held and carried as ever (`js/row_drag`); once
// the pointer is right of the bar, or beyond an edge of the window, the list closes up as it was, the row stands dim in
// its place, and what is carried is a small frame with the session's name and «its own window». Let go there, the
// session goes out (`js/apart_out`); back over the bar it is a row again, in the hand; Esc, a second button, a focus that
// leaves the window or a changed window end it, and nothing is sent. A row that has no place to be moved to (the only
// one, or under a filter) goes out by the same way, and so does one that sleeps: it is started in its window. One that
// cannot go out says why in the frame, in the backend's words, asked once a press; let go there, it goes back.
// A session that is out already (`js/row_apart` `mayGo`), a group's line and a finger never change the frame.
//
// The pointer is captured by the frame, so that the page hears it wherever it goes. On X11 a button let go over another
// window of the app is told by the capture's end alone (`lostpointercapture`), so that is the release, whichever comes
// first. What the person holds when the session leaves the list is nothing any more (`check`).
import { show, whyNot } from "./apart_out.js";                       // the way out, or why there is none
import { mute } from "./aria.js";                                    // seen, never read
import { span } from "./look.js";                                    // the look's small builders
import { mayGo } from "./row_apart.js";                              // which session may
import { drawn } from "./row_words.js";                              // a row's dot
import { getState } from "./store.js";                               // the rows as last pushed

const WORDS = "its own window";                                      // what letting go gives
const GRAB = 0.14;                                                   // where the pointer has the frame: this far along
const BACK = { duration: 180, easing: "ease-out" };                  // the way home of one that cannot go
// The frame; the list's side; a press on a row; whether it is out; the frame on its way home.
const s = { box: null, hooks: null, press: null, on: false, home: null };

/**
 * Build the frame once, hidden; listen before the list's own drag does.
 * @param {{leave: function(Element): void, again: function(object, PointerEvent): void, draw: function(): void}} hooks
 *   the row is in the list's hand no more, the keys back to who had them; it is again; draw the list
 */
export function mount(hooks) {
  const bar = document.createElement("div");                         // its one line
  bar.className = "row-out-bar";                                     // order.css
  bar.append(span("row-out-name"), span("dot"));                     // the session's name and its dot
  s.box = mute(document.createElement("div"));                       // a drag is the pointer's
  s.box.className = "row-out";                                       // order.css
  s.box.hidden = true;                                               // until one is carried
  s.box.append(bar, span("row-out-words", WORDS));                   // the line, what it will be
  document.body.append(s.box);                                       // fixed over the page
  s.hooks = hooks;
  window.addEventListener("pointermove", onMove);                    // wherever the pointer goes, from the press on
  window.addEventListener("pointerup", onUp);                        // let go
  s.box.addEventListener("lostpointercapture", onUp);                // or that alone
  for (const kind of ["pointercancel", "blur", "resize"]) window.addEventListener(kind, cancel);  // taken away
  window.addEventListener("contextmenu", (ev) => { if (s.on) taken(ev); }, true);  // a second button; its press
  window.addEventListener("mousedown", (ev) => { if (s.on) ev.preventDefault(); }, true);  // moves no focus
  window.addEventListener("keydown", (ev) => { if (s.on && ev.key === "Escape") taken(ev); }, true);  // Esc first
}

/**
 * A press on the list (`js/row_drag`): the row it may take out.
 * @param {PointerEvent} ev the press, before it moves the focus
 * @param {?string} key the row under it; null: none, another button, a finger
 */
export function press(ev, key) {
  const goes = key !== null && mayGo(rowOf(key));                    // a session, and one that can
  s.press = !goes ? null : { key, id: ev.pointerId, y: ev.clientY,   // whose, and where
    had: document.activeElement, asked: false, why: null };          // who had the keys; what the backend says
}

/**
 * Whether a session is carried outside the bar: its row is dim in its place.
 * @param {string} key a row's key
 * @returns {boolean} this one is
 */
export function holds(key) {
  return s.on && s.press.key === key;                                // the one in the hand
}

/**
 * A push, before the rows are drawn from it: what is carried ends with its row, or when it cannot go out any more.
 */
export function check() {
  if (!s.press) return;                                              // nothing pressed
  const row = rowOf(s.press.key);                                    // as pushed
  if (!mayGo(row)) end(); else if (s.on) dress(row);                 // gone, stopped, out already; else as it is now
}

/** @param {string} key a row's key @returns {object|undefined} the row as last pushed */
function rowOf(key) {
  const state = getState();                                          // null before the first push
  return state ? state.rows.find((row) => row.key === key) : undefined;  // or it left
}

/**
 * The pointer moves with a row pressed: past the bar's right edge or out of the window the frame is in the hand, back
 * over the bar the row is. A button found up was let go where the page could not hear it: nothing, never a guess.
 * @param {PointerEvent} ev the move
 */
function onMove(ev) {
  if (!s.press || ev.pointerId !== s.press.id) return;               // not ours
  if (!(ev.buttons & 1)) return cancel();                            // let go unheard
  const away = beyond(ev);                                           // where it is
  if (away && !s.on) begin();                                        // it left the bar
  else if (!away && s.on) return home(ev);                           // it is back
  if (s.on) carry(ev);                                               // under the pointer
}

/**
 * The row leaves the list's hand; the frame is there in its place.
 */
function begin() {
  const { key, id, had } = s.press, from = boxOf(key) || { width: 0, height: 0 };  // the row's: its first size
  if (s.home) s.home.cancel();                                       // the last one is home
  s.box.hidden = false;                                              // seen
  s.box.setPointerCapture(id);                                       // the moves and the release come here
  s.hooks.leave(had);                                                // the rows as they were
  s.on = true;                                                       // after: the list lets go of what it held
  s.box.style.setProperty("--from-w", `${from.width}px`);            // order.css grows it from there
  s.box.style.setProperty("--from-h", `${from.height}px`);
  dress(rowOf(key));                                                 // its name
  says();                                                            // what letting go gives, or why it cannot
  if (!s.press.asked) ask(s.press);                                  // once a press
  document.documentElement.classList.add("row-away");                // the closed hand (order.css)
  s.hooks.draw();                                                    // its row dim
}

/**
 * Ask whether it can go out, and say why when it cannot.
 * @param {object} press the press that carries it
 */
async function ask(press) {
  press.asked = true;                                                // however often it leaves the bar
  press.why = await whyNot(press.key);                               // null: it can
  if (s.on && s.press === press) says();                             // still in the hand
}

/**
 * What the frame says under the name: what letting go gives, or why it cannot go out.
 */
function says() {
  const { why } = s.press;                                           // as asked
  s.box.lastChild.textContent = why || WORDS;                        // one of the two
  s.box.classList.toggle("no", Boolean(why));                        // more words: order.css gives them their room
}

/** @param {string} key a row's key @returns {?DOMRect} where the list has it, or null: not drawn */
function boxOf(key) {
  const el = document.querySelector(`#sessions .row[data-key="${CSS.escape(key)}"]`);  // on the page
  return el && el.getClientRects().length ? el.getBoundingClientRect() : null;
}

/**
 * The frame's words: the session's name and its dot, as the list has them now.
 * @param {object} row `model/state.RowState`
 */
function dress(row) {
  const [name, dot] = s.box.firstChild.children;                     // its line
  name.textContent = row.name;                                       // whole, or cut by the sheet
  dot.className = `dot ${row.tone}`;                                 // its state's
  dot.textContent = drawn(row, false, "").dot;                       // hollow: open in another terminal
}

/**
 * The frame under the pointer, held by its line, and wholly in the page: beyond an edge it waits at that edge.
 * @param {PointerEvent} ev where the pointer is
 */
function carry(ev) {
  const { offsetWidth: w, offsetHeight: h } = s.box, line = s.box.firstChild.offsetHeight;  // as drawn now
  const x = Math.max(0, Math.min(ev.clientX - w * GRAB, window.innerWidth - w));  // along
  const y = Math.max(0, Math.min(ev.clientY - line / 2, window.innerHeight - h));  // down
  s.box.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;  // there
}

/**
 * Back over the bar: the row is in the hand again, from where it was pressed; the press goes on, so it may leave again.
 * @param {PointerEvent} ev the move that brought it back
 */
function home(ev) {
  hide();                                                            // no frame
  s.hooks.draw();                                                    // the row as it was
  s.hooks.again({ ...s.press }, ev);                                 // lifted, where it can be moved at all
}

/**
 * The button is up, or the frame lost the pointer: outside the bar, the session goes out.
 * @param {PointerEvent} ev the release
 */
function onUp(ev) {
  if (!s.press || ev.pointerId !== s.press.id) return;               // not ours
  if (!s.on) {                                                       // a row's own press, or a drag in the list
    if (ev.type === "pointerup") s.press = null;                     // over; a capture given to the list is not
    return;
  }
  const { key, why } = s.press, from = s.box.getBoundingClientRect();  // whose window; where the frame is
  cancel();                                                          // the hand open, the row as it was
  if (why) homeward(from, boxOf(key)); else show(key);               // back to its row; or opened, a refusal said
}

/**
 * The frame of one that cannot go out slides back onto its row and is gone; at once for less motion.
 * @param {DOMRect} from where it was let go
 * @param {?DOMRect} to its row, or null
 */
function homeward(from, to) {
  if (!to || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;  // the person's own setting
  const at = (box, opacity) => ({ transform: `translate(${box.x}px, ${box.y}px)`, width: `${box.width}px`,
    height: `${box.height}px`, opacity });                           // one end of the way
  s.box.hidden = false;                                              // seen for that long
  s.home = s.box.animate([at(from, 0.99), at(to, 0)], BACK);            // out of the hand already
  s.home.onfinish = s.home.oncancel = () => { s.home = null; s.box.hidden = !s.on; };  // unless another is carried
}

/**
 * It ends here, with nothing sent: the list drawn as it was.
 */
function cancel() {
  const was = s.on;                                                  // outside the bar, or a press alone
  end();                                                             // first: the draw reads it
  if (was) s.hooks.draw();                                           // its row not dim
}

/**
 * Nothing in the hand any more.
 */
function end() {
  hide();                                                            // no frame
  s.press = null;                                                    // no press
}

/**
 * The frame gone, the pointer free.
 */
function hide() {
  if (!s.on) return;                                                 // none is there
  s.on = false;                                                      // first: the capture's end is no release
  s.box.hidden = true;                                               // out of sight
  document.documentElement.classList.remove("row-away");             // the hand open
  if (s.box.hasPointerCapture(s.press.id)) s.box.releasePointerCapture(s.press.id);  // to whom it belongs
}

/**
 * An event that ends it and is nobody else's: Esc, a second button.
 * @param {Event} ev the event
 */
function taken(ev) {
  ev.preventDefault();                                               // no menu of the browser's
  ev.stopImmediatePropagation();                                     // no panel closed, no byte to the terminal
  cancel();                                                          // nothing sent
}

/**
 * Whether the pointer is out of the list for good: right of the bar, or beyond any edge of the page.
 * @param {PointerEvent} ev where it is
 * @returns {boolean} true: let go there, the session goes out
 */
function beyond({ clientX: x, clientY: y }) {
  const edge = document.getElementById("bar").getBoundingClientRect().right;  // the bar's own, or the peek's
  return x > edge || x < 0 || y < 0 || y > window.innerHeight;       // the right of the page is right of the bar
}
