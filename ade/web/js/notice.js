// The notice at the top of the window: while the page is in front, a session that is not the pane's and that needs
// you, ended its turn or failed is named in one line at the top, centred on the window, over the content: its dot as
// the list draws it, its name as the event says it (its id and its folder while it has none), «needs you», «ready» or
// «failed». Which events exist and what they say is the backend's (`model/notify`, `state.events`); `js/notify` hands
// this module, at every push while the page is in front, the events not shown yet (nothing at the page's load; hidden
// or behind, the desktop's bubble instead). The pane's session is `state.view.selected`, what the line over the session
// names: its event draws nothing, nor does one of a row no
// longer listed. A line lives about six seconds, held while the pointer is over it and given six seconds again when it
// leaves; one line in every layout (it stands in the top bar's row, notice.css, where a second would stand over the
// tabs or the terminal): a newer event takes the shown line's place. At a push,
// the line of a session that became the pane's or left the list goes. A press on a line opens its session as a press
// on its row does (`js/keys`'s `openRow`: an open panel closed first, the keys held until the answer, then the
// terminal's once that row's pty is drawn) and the line goes; the terminal's focus is let go first, so that the keys
// typed before the answer are held instead of reaching the session being left. A press never takes the focus and a
// line takes no key: typing goes on into the terminal; a screen reader is told each session a call names, with what it
// waits for (`js/told`), and the focus stays. The layer is index.html's `#notice` (so that `js/topbar` can
// write the room it leaves before the first line); it takes no pointer, its lines do (notice.css). Nothing is sent but the press's `select`. With the setting
// `sound` on, the lines one call draws bring one soft tap (`js/notice_sound`), the same whatever they say (a line
// replaced in the same call still counts: it only takes the shown line's place).
import { show as showWindow } from "./apart_out.js";                // a session's own window, to the front
import { mute, write } from "./aria.js";                            // what a reader is told
import { openRow } from "./keys.js";                                 // a row's press: the open, the keys after it
import { span } from "./look.js";                                    // a span with its classes
import { comes, goes } from "./message_moves.js";                    // how a line comes and goes
import { play } from "./notice_sound.js";                           // the soft tap with the lines
import { isOut } from "./own_window.js";                            // which sessions are out
import { getState } from "./store.js";                              // whether a pressed one is out
import { tell } from "./told.js";                                    // the line a screen reader hears

const LIFE_MS = 6000;                                                // a line's life while the pointer is away
const MOST = 1;                                                      // lines at once, in every layout: the newest
const WORDS = { needs: "needs you", finished: "ready", failed: "failed" };  // what each kind of event says
const timers = new Map();                                            // a drawn line → the timer that ends it
let layer = null;                                                    // the lines' layer, made at the first call

/**
 * Draw the events not shown yet and drop the lines whose session is now the pane's or is no longer listed; called
 * by `js/notify` at every push while the page is in front. Nothing is decided here but the page's own drawing.
 * @param {object} state `model/state.State`
 * @param {object[]} fresh `model/state.EventState`, the events not shown yet on this page, in their order
 */
export function render(state, fresh) {
  if (!layer) layer = document.getElementById("notice");             // index.html's layer, over the window
  for (const el of [...layer.children]) if (!other(state, el.dataset.key)) drop(el);  // the pane's now, or gone
  const drawn = fresh.map((event) => draw(state, event));            // each new one, the last shown
  const lines = drawn.filter((el) => el !== null);                   // every event that drew, even one replaced since
  if (lines.length && state.settings.values.sound === "on") play();  // one tap
}

/**
 * Whether the row `key` is listed and is not the pane's session: a line may name it. One selected here that is in a
 * window of its own is not in the pane.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {boolean} true when a line may stand for it
 */
function other(state, key) {
  const here = key === state.view.selected && !isOut(state, key);   // its terminal is in the pane
  return !here && state.rows.some((row) => row.key === key);        // listed, not in the pane
}

/**
 * One event: its row's line, in place of the line shown (the row's own older one, or another's).
 * @param {object} state `model/state.State`
 * @param {object} event `model/state.EventState`
 * @returns {HTMLElement|null} the line drawn, its event's kind on it; null when none is
 */
function draw(state, event) {
  const row = state.rows.find((r) => r.key === event.key);           // the row as pushed
  if (!row || !WORDS[event.kind] || !other(state, row.key)) return null;  // gone, unknown, or the pane's: nothing
  const old = [...layer.children].find((el) => el.dataset.key === row.key);  // its line already drawn
  if (old) drop(old);                                                // replaced
  const el = line(row, event.name, WORDS[event.kind]);               // the new one
  el.dataset.kind = event.kind;                                      // `needs`, `finished` or `failed`
  layer.prepend(el);                                                 // on top
  comes(el, "top");                                                  // from the window's edge
  live(el);                                                          // its life starts
  const why = event.kind === "needs" ? row.words : "";               // `needs approval`, as its row says it
  tell(`${event.name}, ${why || WORDS[event.kind]}`);                // whom, and what it waits for: heard once
  while (layer.children.length > MOST) drop(layer.lastElementChild);  // the older one goes
  return el;                                                         // for the tap
}

/**
 * The line of a row: its dot as the list draws it, its name, the event's words, dim, or orange where it needs you.
 * @param {object} row `model/state.RowState`
 * @param {string} name what the event calls it
 * @param {string} words «needs you», «ready» or «failed»
 * @returns {HTMLElement} the line, placed by the caller
 */
function line(row, name, words) {
  const el = document.createElement("div");                          // one line
  el.className = "notice-line";                                      // notice.css's
  el.dataset.key = row.key;                                          // the row it names
  const dot = span(`dot ${row.tone}`, row.group === "interactive" ? "○" : "●");  // the list's dot, its tone
  el.append(mute(dot), span("notice-name", name), span(row.tone === "orange" ? "orange" : "dim", words));
                                                                     // dot, name, words: orange: it needs you
  write(el, { role: "button", "aria-label": `${name}, ${words}` });  // a press opens it
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  el.addEventListener("click", () => press(el));                     // its session opened
  el.addEventListener("pointerenter", () => clearTimeout(timers.get(el)));  // held under the pointer
  el.addEventListener("pointerleave", () => live(el));               // six seconds again once it leaves
  return el;                                                         // placed on top
}

/**
 * Start a line's life again: it goes after `LIFE_MS` unless the pointer comes over it.
 * @param {HTMLElement} el a drawn line
 */
function live(el) {
  if (!el.isConnected) return;                                       // already gone
  clearTimeout(timers.get(el));                                      // the older timer, if any
  timers.set(el, setTimeout(() => drop(el), LIFE_MS));               // the new one
}

/**
 * A line goes: its timer stopped, its element removed.
 * @param {HTMLElement} el a drawn line
 */
function drop(el) {
  clearTimeout(timers.get(el));                                      // nothing pending
  timers.delete(el);                                                 // forgotten
  goes(el, "top");                                                   // the way it came
  el.remove();                                                       // off the window
}

/**
 * A press on a line: the line goes, the terminal's focus is let go (the keys typed before the answer are held, not
 * sent to the session being left), then the row's own press: `select … now`, the keys to its terminal after.
 * @param {HTMLElement} el the line pressed
 */
function press(el) {
  const key = el.dataset.key;                                        // the row it names
  drop(el);                                                         // gone at once
  if (isOut(getState(), key)) return showWindow(key);               // its own window, to the front
  const focused = document.activeElement;                            // the terminal's field, or anything else
  if (focused instanceof HTMLElement && focused.closest("#term")) focused.blur();  // the key map holds keys now
  openRow(key);                                                      // as a press on its row in the list
}
