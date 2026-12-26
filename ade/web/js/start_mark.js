// The start card's mark awake: a canvas over the mark's own drawing (`js/mark`, which stands at rest and keeps its
// box), where its pixels turn into a small dog with three heads and back (`js/pixel_art`, `js/pixel_play`). Under the
// pointer over the stage at any time, until 2.2 s after it has left; and by itself for five seconds: three seconds
// after the start screen's gate stands (js/start_scene), then again and again while the card stays, each time after a
// while that chance makes shorter or longer. A press makes it happy for a moment and does nothing else: it takes no
// focus. Decoration: nothing of it is told to a reader.
// At rest one timer waits for the next time, no frame is asked for, and the canvas is hidden. Awake it is drawn eight
// times a second; only the way between the two drawings asks for frames. Never while the page is hidden, the card is
// not drawn, the person asks for less motion or has chosen the minimal signs: the mark's own drawing then, no timer.
// The canvas's middle is the mark's centre, on whole device pixels. The mark's cells stand where its drawing has them at
// any zoom, each edge on a device pixel, so nothing jumps when one takes the other's place; the dog's cells are all of
// one size. The colours are the palette's (control.css), read when it is placed: at a wake and at each push.
import { HIGH, MIDDLE, WIDE, dog, mark, placeOf } from "./pixel_art.js";  // the two drawings
import { BEAT_MS, RESTING, WAY_MS, next, stand, turned, ways } from "./pixel_play.js";  // what moves, and when

const FIRST_MS = 3000;                                               // the gate stands, then by itself
const SHOWN_MS = 5000;                                               // by itself: this long
const AGAIN = { from: 12000, more: 20000 };                          // then after so long, and by chance so much more
const LEFT_MS = 2200;                                                // after the pointer has left
const HAPPY_MS = 1100;                                               // after a press
const ROOM = 4;                                                      // cells around the stage: the arcs, the aura
const BOX_CELLS = 32;                                                // the mark's box (48 units) in cells
const AURA = { blur: 2.2 / 48, slope: 0.75 };                        // `js/mark`'s aura: of the box; its fade
const TONES = { b: "--dim", t: "--accent", o: "--orange" };          // the shade and the light parts are the canvas's own
const ORDER = ["t", "b", "s", "l", "o"];                             // the lit square's aura under the others
const calm = matchMedia("(prefers-reduced-motion: reduce)");         // the person's own setting
const parts = { svg: null, stage: null, canvas: null };              // built once
const timers = { next: 0, beat: 0, off: 0, frame: 0 };               // 0: none is set
let first = performance.getEntriesByType("navigation")[0]?.type !== "reload";  // a page loaded again is the same start
let drawn = false;                                                   // the card is there
let need = 0;                                                        // the sessions that need the person
let to = 0;                                                          // where it goes or stands: 0 the mark, 1 the dog
let moves = null;                                                    // the pixels' ways, while between the two
let began = 0;                                                       // when that way began
let pose = RESTING;                                                  // the dog as it stands
let pointer = null;                                                  // where the pointer was last, in cells
let happy = 0;                                                       // until when
let place = null;                                                    // the canvas's measures and colours

/**
 * The stage, for the mark's box: the canvas over the mark.
 * @param {SVGElement} svg the mark's own drawing
 * @returns {HTMLElement} placed by the caller, after it (control.css)
 */
export function mount(svg) {
  parts.svg = svg;                                                   // drawn at rest
  parts.stage = document.createElement("div");                       // the 36 × 27 cells
  parts.stage.className = "start-stage";                             // over the mark
  parts.stage.setAttribute("aria-hidden", "true");                   // decoration
  parts.canvas = document.createElement("canvas");                   // wider than the stage by `ROOM`
  parts.canvas.hidden = true;                                        // at rest
  parts.stage.append(parts.canvas);
  parts.stage.addEventListener("pointermove", (event) => { see(event); turn(1); });  // awake under it
  parts.stage.addEventListener("pointerleave", left);                // and not for long after
  parts.stage.addEventListener("pointerdown", pressed);               // a press
  parts.stage.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  document.addEventListener("visibilitychange", () => follow(drawn, need));  // out of sight: at rest
  return parts.stage;
}

/**
 * The card is drawn, moved or gone.
 * @param {boolean} shown whether it is the start card
 * @param {number} waiting the sessions that need the person
 */
export function follow(shown, waiting) {
  drawn = shown;                                                     // for `may`
  need = waiting;                                                    // the eyes, at the next look
  if (!may()) return rest();                                         // and nothing is waited for
  if (!to && !moves) return void wait();                             // at rest, until the next time
  measure(); paint(performance.now());                               // awake: where the mark stands now
}

/** Whether it may move: the card laid out, the page in sight, neither less motion nor thin lines asked for. */
function may() {
  return drawn && !document.hidden && !calm.matches && document.documentElement.dataset.style !== "minimal"
    && parts.stage.getClientRects().length > 0;
}

/** The mark stands: it turns by itself after a while, the first time soon after the gate stands. */
function wait() {
  if (timers.next) return;                                           // one at a time
  const scene = globalThis.startScene, stands = scene && scene.seen.canvas ? scene.when() - Date.now() : 0;
  const left = first ? FIRST_MS + Math.max(0, stands) : AGAIN.from + AGAIN.more * Math.random();
  timers.next = setTimeout(byItself, left);
}

/** It turns, for a moment. */
function byItself() {
  timers.next = 0;                                                   // it has come
  if (turn(1)) timers.off = setTimeout(() => turn(0), SHOWN_MS);     // unless the pointer comes meanwhile
}

/**
 * Where the pointer is, in the stage's cells.
 * @param {PointerEvent} event over the stage
 */
function see(event) {
  const box = parts.stage.getBoundingClientRect();                   // the stage
  pointer = { x: (event.clientX - box.left) / box.width * WIDE, y: (event.clientY - box.top) / box.height * HIGH,
    over: true };
  clearTimeout(timers.off);                                          // it stays awake
}

/**
 * A press on the stage: happy for a moment, and nothing else.
 * @param {PointerEvent} event the press
 */
function pressed(event) {
  see(event);                                                        // where: a finger does not move there first
  happy = performance.now() + HAPPY_MS;                              // until then
  turn(1);                                                           // awake, if it was not
}

/** The pointer has left the stage: awake a little longer. */
function left() {
  if (!to) return;                                                   // it was not
  if (pointer) pointer.over = false;                                 // still looked at, no longer wagged at
  clearTimeout(timers.off);                                          // from now
  timers.off = setTimeout(() => { pointer = null; turn(0); }, LEFT_MS);
}

/**
 * Go to the dog, or back to the mark: from the drawing that stands, or from where the pixels are.
 * @param {number} way 1 the dog, 0 the mark
 * @returns {boolean} whether it goes there or stands there
 */
function turn(way) {
  if (!may()) { rest(); return false; }                              // it stays the mark
  if (to === way) return true;                                       // there already
  const now = performance.now();                                     // the way's clock
  to = way;                                                          // from now on
  first = false;                                                     // it has been seen
  clearTimeout(timers.next); timers.next = 0;                        // counted anew once it is the mark again
  clearTimeout(timers.beat);                                         // no look while it moves
  if (parts.canvas.hidden) wake();                                   // the canvas takes the mark's place
  began = moves ? turned(began, now) : now;                          // turned round, or a new way
  moves = moves || ways(mark(), dog(pose, need));                    // the same ones, both ways
  if (!timers.frame) frame(now);                                     // drawn at once, then at each frame
  return true;
}

/** The canvas in the mark's place. */
function wake() {
  measure();                                                         // where the mark stands
  parts.canvas.hidden = false;
  parts.svg.style.visibility = "hidden";                             // its box stays: the window's look reads it
}

/** The mark's own drawing again, and nothing that runs. */
function rest() {
  for (const name of ["next", "beat", "off"]) clearTimeout(timers[name]);  // no timer
  cancelAnimationFrame(timers.frame);                                // no frame
  Object.assign(timers, { next: 0, beat: 0, off: 0, frame: 0 });
  if (parts.canvas.hidden) return;                                   // it was at rest
  to = 0; moves = null; pose = RESTING; pointer = null; happy = 0;   // as before the first time
  parts.canvas.hidden = true;
  parts.svg.style.visibility = "";                                   // the sheet's
}

/**
 * The canvas over the mark, on whole device pixels, and its colours.
 */
function measure() {
  const ratio = window.devicePixelRatio || 1, svg = parts.svg.getBoundingClientRect();  // the mark's box
  const stage = parts.stage.getBoundingClientRect(), { canvas } = parts;  // what the canvas is placed in
  const exact = svg.width / BOX_CELLS * ratio, cell = Math.max(1, Math.round(exact));  // the mark's cell; the dog's
  const half = [MIDDLE[0] + ROOM, MIDDLE[1] + ROOM].map((n) => n * Math.ceil(Math.max(exact, cell)));  // its middle
  const middle = [svg.left + svg.width / 2, svg.top + svg.height / 2].map((n) => n * ratio);  // the mark's centre
  const near = middle.map(Math.round);                               // on a device pixel
  [canvas.width, canvas.height] = half.map((n) => 2 * n);            // in device pixels: this clears it
  canvas.style.width = `${canvas.width / ratio}px`;                  // the same, in the page's
  canvas.style.height = `${canvas.height / ratio}px`;
  canvas.style.left = `${(near[0] - half[0]) / ratio - stage.left}px`;
  canvas.style.top = `${(near[1] - half[1]) / ratio - stage.top}px`;
  const style = getComputedStyle(canvas);                            // the palette's
  const tones = Object.fromEntries(Object.entries(TONES)
    .map(([tone, name]) => [tone, style.getPropertyValue(name).trim()]));
  place = { ratio, exact, cell, half, off: middle.map((n, i) => n - near[i]), tones: { ...tones, s: style.color, l: style.outlineColor },
    blur: 2 * AURA.blur * svg.width * ratio };                       // a canvas's blur is twice the deviation
}

/**
 * A cell of the dog, or of the mark.
 * @param {number[]} at its column and row
 * @param {boolean} ofMark whose
 * @returns {number[]} left, top, width, height, in the canvas's pixels
 */
function square(at, ofMark) {
  const { exact, cell, half, off } = place;
  const edge = (n, i) => half[i] + (ofMark ? Math.round(off[i] + (n - MIDDLE[i]) * exact) : (n - MIDDLE[i]) * cell);
  const [x, y] = at.map(edge), [right, bottom] = at.map((n, i) => edge(n + 1, i));  // where the next one begins
  return [x, y, right - x, bottom - y];
}

/**
 * The squares of this moment.
 * @param {number} part how much of the way to the dog has passed, 0 to 1
 * @returns {Array} [tone, left, top, width, height] each
 */
function squares(part) {
  if (!moves) return [...dog(pose, need)].map(([key, tone]) => [tone, ...square(placeOf(key), false)]);  // it stands
  return moves.map((one) => {                                        // between the two
    const { along, rise } = stand(one, part);
    const a = square([one.from.x, one.from.y], true), b = square([one.to.x, one.to.y], false);
    const at = a.map((n, i) => Math.round(n + (b[i] - n) * along - (i === 1 ? rise * place.cell : 0)));
    return [along < 0.5 ? one.from.tone : one.to.tone, ...at];       // the other's tone from half the way
  });
}

/**
 * Draw this moment.
 * @param {number} now the clock, ms
 * @returns {boolean} whether the way has ended
 */
function paint(now) {
  const passed = Math.min(1, Math.max(0, (now - began) / WAY_MS));   // of the way
  const all = squares(to ? passed : 1 - passed), context = parts.canvas.getContext("2d");
  context.clearRect(0, 0, parts.canvas.width, parts.canvas.height);  // the ground shows
  for (const tone of ORDER) {
    context.beginPath();                                             // one shape a tone
    for (const [its, ...at] of all) if (its === tone) context.rect(...at);
    context.fillStyle = place.tones[tone];
    if (tone === "t") {                                              // its aura first, as the mark's own
      Object.assign(context, { shadowColor: place.tones.t, shadowBlur: place.blur, globalAlpha: AURA.slope });
      context.fill();
      Object.assign(context, { shadowColor: "transparent", shadowBlur: 0, globalAlpha: 1 });
    }
    context.fill();
  }
  return passed === 1;
}

/**
 * One frame of the way; at its end the dog stands, or the mark's own drawing is back.
 * @param {number} now the clock, ms
 */
function frame(now) {
  timers.frame = 0;                                                  // this one has come
  if (!paint(now)) { timers.frame = requestAnimationFrame(frame); return; }  // still on the way
  if (!to) { rest(); return wait(); }                                // the mark again, until the next time
  moves = null;                                                      // it stands
  timers.beat = setTimeout(look, BEAT_MS);                           // and looks around
}

/** One look: how the dog stands now. */
function look() {
  if (!may()) return rest();                                         // out of sight, or less motion asked for
  const now = performance.now();
  pose = next(pose, { now, pointer, happy: now < happy, chance: Math.random });
  if (window.devicePixelRatio !== place.ratio) measure();            // on another screen
  paint(now);
  timers.beat = setTimeout(look, BEAT_MS);                           // eight a second
}
