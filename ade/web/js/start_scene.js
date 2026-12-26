// The start screen's picture on one canvas, from the launch page's first frame (`shell/launch.js`) on, whenever the start
// card is there: a light mist that drifts over the whole window, and in its middle a gate round the mark and the name.
// Those two stand there from the first frame on, drawn by the page itself. The gate builds itself round them while the
// app loads, cell by cell out of the mist, from the ground up; what is missing when the start card is there comes in
// half a second. Then its two fires are lit (js/start_mist, js/start_gate). A classic script with one name,
// `startScene`: the launch page carries it whole; in the page it runs before the first paint, over the launch layer,
// and goes on from the same moment (`began`, the wall clock the shell hands to both). One canvas under the page's words
// (launch.css), one pixel a cell, a cell the mark's 32nd on whole device pixels.
// Ten looks a second for as long as the picture is up, thirty while something gathers or a hand moves: the fires, the
// sparks and the boat go on whatever the pointer does. The words there, the mist slows and stands still within 4.2 s, and
// is drawn again only when it changes. A hand opens the mist where it passes; a press on the mark calls the boat, one on
// a fire lets it flare, one beside sends a ring. The list beside it takes the gate's room: that comes apart and the mist
// stays, and with the room it builds itself once more. A session or a panel is there: it all comes apart and is gone in
// 150 ms, nobody waits for it and nothing runs; the card there again, the gate comes out of the mist in half a second.
// Out of sight nothing is drawn. For a person who asks for less motion one still picture. Decoration: nothing of it is
// told to a reader or takes a press.
"use strict";
{
const { chance, fill, veils, FADE_MS, RING_MS } = globalThis.startMist;
const gate = globalThis.startGate;
const LOOK_MS = 100, QUICK_MS = 33;                                  // between two looks; while something flies
const GATHER = { from: 200, rise: 1500, spread: 160, way: 520 };     // the first cell leaves (the window's first frame
                                                                     // is at 150); the top later; by chance; its way
const GROW = { from: 900, whole: 1300 };                             // the flowers
const LIT_MS = 2400, THERE_MS = 2650;                                // the fires; the second one burns: all is there
const HURRY_MS = 480;                                                // the card there sooner: the rest comes in this
const PLAY_MS = 3000, SLOW_MS = 1200;                                // with the words there; then slower, to a stand
const ASIDE_MS = 120;                                                // out of the way: gone, with its last frame, by 150
const BAR = 36, MENU = 46;                                           // the top bar and the key menu at zoom 100, px
const SLIDE_MS = 260;                                                // to where the card has the mark; a gate with no room goes
const STILL_MS = 60000;                                              // a moment at which everything stands
const MARK = [18, 13];                                               // half the box of the mark's stage, cells
const NAME = { high: 22, gap: 8, wide: 111, soft: 9 };               // the name at zoom 100, px (control.css)
const LOW = 256;                                                     // a door lower than four sessions in their box, px at zoom 100
const STEPS = [1.2, 1.36, 1.58, 2.2, 4.2];                           // the accent in the ground: the contrast of each
const calm = matchMedia("(prefers-reduced-motion: reduce)");         // the person's own setting
const s = { canvas: null, looks: 0 };                                // the one picture; `looks`: counted, for checks

/** How light a colour is, as the contrast of two is counted: [red, green, blue], 0 to 255. */
function light(parts) {
  const [r, g, b] = parts.map((one) => (one /= 255) <= 0.04045 ? one / 12.92 : ((one + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
}

/** The colours, as a canvas's pixels: 0 nothing, 1 to 6 the ground towards the accent and on to white. */
function tonesOf({ ground, accent }) {
  const parts = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
  const [g, a] = [ground, accent].map(parts), white = [255, 255, 255], dark = g[1] < 128;
  const mix = (from, to, share) => from.map((one, i) => Math.round(one + (to[i] - one) * share));
  const step = (wanted) => {                                         // the first share of accent that is so far from it
    let share = 0.02;
    const far = () => light(mix(g, a, share)) / light(g);            // above 1 on a dark ground, else under it
    while (share < 0.9 && Math.max(far(), 1 / far()) < wanted) share += 0.01;
    return mix(g, a, share);
  };
  const all = [...STEPS.map(step), mix(a, white, dark ? 0.55 : 0.75)];
  return new Uint32Array([0, ...all.map(([r, green, b]) => (255 << 24 | b << 16 | green << 8 | r) >>> 0)]);
}

/**
 * Begin, or go on.
 * @param {object} o what: `began`, the wall clock; `ground`, `accent`, `#rrggbb` each; `mark`, the kept one, or none:
 *   its size alone is read, for it stands in the window's middle; `bar`, the top bar's height as drawn: that tells the
 *   zoom
 */
function begin({ began, mark, bar, ...colours }) {
  const size = mark && mark.size > 0 ? mark.size : 128;              // as the launch page draws it
  Object.assign(s, { began, tones: tonesOf(colours), told: "", canvas: document.createElement("canvas"), words: 0,
    rise: began, read: Infinity, free: 0, gone: 0, away: false, hands: [], seen: 0, flare: [0, 0], boat: 0, timer: 0,
    frame: 0, slide: null, slid: 0 });
  s.canvas.className = "start-scene";
  s.canvas.setAttribute("aria-hidden", "true");                      // decoration
  document.documentElement.append(s.canvas);                         // before there is a body
  document.documentElement.dataset.scene = "";                       // the grounds let it through (launch.css)
  place(alone(innerWidth / 2, innerHeight / 2, size, bar));
  addEventListener("resize", resized);
  document.addEventListener("visibilitychange", look);
  soon();                                                            // before the first paint, after what is read now
}

/** The zoom, of what `place` takes: the top bar's height tells it. */
const zoomOf = ({ size, bar }) => (bar > 0 ? bar / BAR : size / 128);

/** What `place` takes before the card is there: nothing is read but the name. */
function alone(x, y, size, bar) {
  return { x, y, size, bar, left: 0, right: innerWidth, under: MENU * zoomOf({ size, bar }), boxes: [] };
}

/** The name's box under a mark, as one of `place`'s `boxes`: as the launch page and the card have it. */
function nameUnder({ x, y, size, bar }) {
  const zoom = zoomOf({ size, bar }), half = NAME.wide * zoom / 2, top = y + size / 2 + NAME.gap * zoom;
  return [x - half, top, x + half, top + NAME.high * zoom, NAME.soft];
}

/** A cell's side for a mark of that size: whole device pixels, px. */
function cellOf(size) {
  const ratio = devicePixelRatio || 1;
  return Math.max(1, Math.round(size / 32 * ratio)) / ratio;
}

/** The gate for the room round a mark: of `place`'s argument all but the `boxes`. */
function planOf({ x, y, size, bar, left, right, under }) {
  const ratio = devicePixelRatio || 1, cell = cellOf(size), [px, py] = [x, y].map((n) => Math.round(n * ratio) / ratio);
  const down = Math.floor((innerHeight - under - py) / cell);        // to the key menu
  return gate.plan({ cell, size, zoom: zoomOf({ size, bar }),
    side: Math.floor(Math.min(px - left, right - px) / cell), up: Math.floor(py / cell), down });
}

/** The window has another size: until the card says where it stands, round the same middle. */
function resized() {
  if (!s.canvas) return;
  if (!s.words) place(alone(innerWidth / 2, innerHeight / 2, s.at.size, s.at.bar));
  look();
}

/**
 * The canvas over the window, its cells on whole device pixels round the mark's centre; the gate for the room there is.
 * @param {object} at the mark's centre `x`, `y`, its `size`; the top `bar`'s height; the free room's `left` and
 *   `right`, and what stands `under` it; the `boxes` of what is read: left, top, right, bottom, how softly each; all in
 *   px
 */
function place(at) {
  const ratio = devicePixelRatio || 1, cell = cellOf(at.size);
  const [x, y] = [at.x, at.y].map((n) => Math.round(n * ratio) / ratio);
  const ox = Math.ceil(x / cell), oy = Math.ceil(y / cell);
  const cols = ox + Math.ceil((innerWidth - x) / cell), rows = oy + Math.ceil((innerHeight - y) / cell);
  const left = x - ox * cell, top = y - oy * cell;
  s.at = { ...at, cell, ox, oy, cols, rows, left0: left, top0: top };
  s.side = Math.max(ox, cols - ox);                                  // to the window's farther edge
  s.plan = planOf(s.at);
  s.stones = s.plan.stands ? gate.stones(s.plan) : [];
  s.high = s.plan.foot + s.plan.lift + 30;                           // from its steps to its top
  const mark = [ox - MARK[0], oy - MARK[1], ox + MARK[0], oy + MARK[1] - 1, 8];  // its own ground
  const cells = ([l, t, r, b, soft]) => [...[l - left, t - top, r - left, b - top].map((n) => n / cell), soft];
  const name = cells(nameUnder(at));
  s.mine = veils({ cols, rows }, [mark, name]);                      // free from the first moment on
  s.veil = veils({ cols, rows }, [mark, name, ...at.boxes.map(cells)]);
  Object.assign(s.canvas, { width: cols, height: rows });            // this clears it
  const px = { left, top, width: cols * cell, height: rows * cell };
  for (const [side, n] of Object.entries(px)) s.canvas.style[side] = `${n}px`;
  s.context = s.canvas.getContext("2d");
  s.image = s.context.createImageData(cols, rows);
  s.pixels = new Uint32Array(s.image.data.buffer);                   // one number a cell
  s.cells = new Uint8Array(cols * rows);
  s.mist = new Uint8Array(cols * rows); s.misty = NaN;                // the mist alone, and the time it was drawn at
  door(s.plan.stands);
}

/**
 * Where the gate's door is, for a box that opens in it (switcher.css): from column to column, under their heads and over their
 * bases; how far that is from the window's four sides, how wide and how high. One too low for a list is as high as the
 * window; without a gate nothing is said, and the box stands in the window's middle.
 * @param {boolean} there whether the gate stands
 */
function door(there) {
  const { style } = document.documentElement, { cell, left0, top0, ox, oy } = s.at, { open, lift, foot } = s.plan;
  const [left, right] = [1 - open, open].map((i) => left0 + (ox + i) * cell);
  const [top, bottom] = [2 - lift, foot - 1].map((j) => top0 + (oy + j) * cell);
  const high = bottom - top >= LOW * zoomOf(s.at), [over, under] = high ? [top, innerHeight - bottom] : [0, 0];
  const said = { "--door": there && `${over}px ${innerWidth - right}px ${under}px ${left}px`,
    "--door-wide": there && `${right - left}px`, "--door-high": there && high && `${bottom - top}px` };
  for (const [name, px] of Object.entries(said)) if (px) style.setProperty(name, px); else style.removeProperty(name);
}

/** The mist's own time, s: the clock's, slower and slower from `PLAY_MS` after the words, and then it stands. */
function drift(now) {
  if (calm.matches) return 4;                                        // one still picture
  const from = s.words ? s.words + PLAY_MS : Infinity, over = Math.min(1, Math.max(0, (now - from) / SLOW_MS));
  return (Math.min(now, from) - s.began + SLOW_MS * (over - over * over / 2)) / 1000;
}

/**
 * The gate's own time, ms, from its beginning (`rise`): the clock's while the app loads. Once the card is there, `read`
 * ms later, what is missing comes in `HURRY_MS`.
 * @param {number} now the clock
 */
function grown(now) {
  if (calm.matches) return STILL_MS;                                 // one still picture
  const ms = now - s.rise;
  return ms <= s.read ? ms : s.read + (ms - s.read) * pace(s.read);
}

/** How much faster the gate goes on, for a card that came `read` ms after the beginning. */
const pace = (read) => Math.max(1, (THERE_MS - read) / HURRY_MS);

/**
 * When the gate's own time is so far, on the clock.
 * @param {number} [of] ms; without it: when all of it is there
 */
function when(of = THERE_MS) {
  return s.rise + (of <= s.read ? of : s.read + (of - s.read) / pace(s.read));
}

/** One look, and the next one's time: for as long as the picture is up. */
function look() {
  clearTimeout(s.timer); s.timer = 0;
  if (!s.canvas || s.away || document.hidden) return;                // aside, or out of sight: at rest
  const now = Date.now();
  if (s.gone && (calm.matches || now - s.gone >= ASIDE_MS)) return leave();
  const quick = s.gone || now < when() + 400 || now - s.slid < SLIDE_MS || now - s.seen < FADE_MS;
  if (s.gone) scatter((now - s.gone) / ASIDE_MS); else compose(now);
  for (let i = 0; i < s.cells.length; i++) s.pixels[i] = s.tones[s.cells[i]];
  s.context.putImageData(s.image, 0, 0);
  s.looks += 1; s.drawn = now;
  const left = s.gone ? Math.max(0, s.gone + ASIDE_MS - now) : Infinity;  // the last one goes on its time
  const wait = quick ? QUICK_MS : LOOK_MS - (now - s.began) % LOOK_MS;  // on one beat
  if (s.gone || !calm.matches) s.timer = setTimeout(look, Math.min(left, wait));  // on while it is up, whatever the pointer does
}

/** The next frame's look, once: under a hand. */
function soon() {
  s.frame ||= requestAnimationFrame(() => { s.frame = 0; look(); });
}

/** Where a cell of the mark's own count is in the room, while the picture slides to its place; or -1. */
function spot(x, y) {
  const i = x + s.at.ox + s.dx, j = y + s.at.oy + s.dy;
  return i < 0 || j < 0 || i >= s.at.cols || j >= s.at.rows ? -1 : j * s.at.cols + i;
}

/**
 * Every cell of this moment.
 * @param {number} now the clock, ms
 */
function compose(now) {
  const ms = calm.matches ? STILL_MS : now - s.began, t = drift(now), of = s.plan;
  const slid = s.slide && !calm.matches ? Math.max(0, 1 - (now - s.slid) / SLIDE_MS) ** 2 : 0;  // to the card's place
  s.dx = Math.round((s.slide ? s.slide[0] : 0) * slid); s.dy = Math.round((s.slide ? s.slide[1] : 0) * slid);
  const put = (x, y, step) => { const at = spot(x, y); if (at >= 0) s.cells[at] = step; };
  const under = (x, y, step) => { const at = spot(x, y); if (at >= 0 && step && !s.cells[at]) s.cells[at] = step; };
  s.cells.fill(0);
  const sail = (x, y, step) => {                                     // the boat comes apart before a word
    const at = spot(x, y);
    if (at >= 0 && s.veil[at] < 0.75 + 0.25 * chance(x, y)) s.cells[at] = step;
  };
  if (now - s.boat < gate.BOAT_MS) gate.boat(sail, of.foot, s.side, now - s.boat);  // behind the gate
  if (of.stands) stand(put, under, now, ms, t);
  else for (const [x, y, step] of slid ? s.slide[2] : []) if (chance(x, y) < slid && free(x, y)) put(x, y, step);  // no room: it goes
  mist(now, ms, of.foot + s.at.oy);
}

/** The mist under all that: drawn again when its time, its share or a hand changes, for it is slow and the dearest part. */
function mist(now, ms, ground) {
  const hands = handsNow(now), beat = Math.floor(ms / LOOK_MS), at = s.began + (calm.matches ? ms : beat * LOOK_MS);
  const thin = s.free ? Math.min(1, (now - s.free) / 300) : 0;       // it makes room as the words come
  const t = drift(hands.length ? now : at), share = Math.min(1, 0.3 + (at - s.began) / 500);  // its time; how much it gathers
  if (hands.length || t !== s.misty || share !== s.shared || thin !== s.thinned) {  // drawn again only when it changes
    s.mist.fill(0);
    const { mine, veil } = s;                                        // what is free from the first moment; all that is
    fill(s.mist, { ...s.at, ground, t, share, mine, veil, hands, thin });
    Object.assign(s, { misty: hands.length ? NaN : t, shared: share, thinned: thin });  // NaN: never the same again
  }
  for (let i = 0; i < s.cells.length; i++) s.cells[i] ||= s.mist[i];
}

/** The hands that still open the mist, and what is left of each. */
function handsNow(now) {
  s.hands = s.hands.filter((one) => now - one.when < (one.press ? RING_MS : FADE_MS));  // the others have closed
  return s.hands.map((one) => ({ ...one, left: 1 - (now - one.when) / (one.press ? RING_MS : FADE_MS) }));
}

/** Whether a cell of the mark's own count is free of words and of the list. */
function free(x, y) {
  const at = spot(x, y);
  return at < 0 || s.veil[at] < 0.3;
}

/** When a cell of the gate leaves the mist, in the gate's own time: from the ground up. */
const leaves = (x, y) => GATHER.from + GATHER.rise * (s.plan.foot + 4 - y) / s.high + GATHER.spread * chance(x, y);

/** The gate: each of its cells on its way out of the mist, or in its place; the flowers, the fires and their light. */
function stand(put, under, now, ms, t) {
  const of = s.plan, own = grown(now);                               // its own time
  const light = (x, y, step) => { if (free(x, y)) under(x, y, step); };  // none on the list, nor on a word
  gate.flowers(put, of, s.side, free, t, Math.min(1, (own - GROW.from) / GROW.whole));  // they grow
  for (const [x, y, step] of s.stones) {
    const part = (own - leaves(x, y)) / GATHER.way;                  // how much of its way
    if (part >= 1) put(x, y, step);                                  // it stands
    else if (part > 0) {                                             // it comes out of the mist, over no word
      const far = (1 - part) ** 3, i = Math.round(x + (chance(x, y + 7) - 0.3) * 80 * far);
      const j = Math.round(y + (chance(x + 7, y) - 0.5) * 44 * far);
      if (free(i, j)) put(i, j, step);
    }
  }
  [-1, 1].forEach((way, n) => {                                      // each fire: lit with a flare, or by a press
    const burns = calm.matches ? STILL_MS : now - when(LIT_MS + n * 90);  // so long: at its own pace
    if (burns < 0) return;                                           // dark until its time
    const since = Math.min(burns, now - s.flare[n]), flares = Math.max(0, 1 - since / gate.FLARE_MS);
    const lit = Math.min(1, burns / 160) * (1 + 0.75 * flares * Math.min(1, since / 120));
    gate.fire(put, way * of.fire, of.rim, of.roof, ms / 1000, lit);
    gate.glow(light, way * of.fire, of.rim - 8, lit);
  });
}

/**
 * The picture as it stood when something took its place, coming apart into its cells.
 * @param {number} part how much of the time has passed, 0 to 1
 */
function scatter(part) {
  const { cols, rows, ox, oy } = s.at;
  s.cells.fill(0);
  for (let at = 0; at < s.last.length; at++) {
    if (!s.last[at]) continue;                                       // the ground
    const i = at % cols, j = (at - i) / cols;
    if (chance(i, j + 900) < part * 1.15) continue;                  // gone
    const x = i + Math.round((chance(i + 3, j) - 0.5) * 34 * part + (i - ox) * 0.1 * part);
    const y = j + Math.round((chance(i, j + 3) - 0.6) * 26 * part + (j - oy) * 0.06 * part);
    if (x >= 0 && y >= 0 && x < cols && y < rows) s.cells[y * cols + x] = s.last[at];
  }
}

/** Aside, until the card is there again: no canvas, the page's grounds whole, and nothing runs. */
function leave() {
  clearTimeout(s.timer); cancelAnimationFrame(s.frame);
  Object.assign(s, { timer: 0, frame: 0, gone: 0, away: true });
  s.canvas.hidden = true;
  delete document.documentElement.dataset.scene;
}

/** The card is there again: out of the mist once more, as at a start whose card comes at once. */
function again(now) {
  Object.assign(s, { began: now, words: now, rise: now, read: 0, free: 1, gone: 0, away: false, hands: [], slide: null });
  s.canvas.hidden = false;
  document.documentElement.dataset.scene = "";
}

/**
 * The card is drawn, or drawn again, or moved: from now on it plays for as long as it is up, and answers a hand.
 * @param {object} card as `place` takes it, with `colours` as `tonesOf` does
 */
function welcome({ colours, ...at }) {
  if (!s.canvas) return;
  const now = Date.now(), back = s.away || s.gone > 0;               // it was aside, or on its way there
  const told = JSON.stringify([at, colours, innerWidth, innerHeight, devicePixelRatio]);
  if (!back && told === s.told) return;                              // drawn so already
  const was = s.at, had = s.plan.stands, own = grown(now) - GATHER.way;  // what stands of the gate already
  const stood = s.stones.filter(([x, y]) => own > leaves(x, y));
  Object.assign(s, { told, tones: tonesOf(colours) });
  place(at);
  const lost = s.plan.stands ? [] : stood;                           // no room for it: it comes apart
  if (back) again(now);
  else if (!s.words) {                                               // the first time: from where it stood until now
    Object.assign(s, { words: now, read: now - s.rise, free: calm.matches ? 1 : now, slid: now,
      slide: [(was.x - at.x) / s.at.cell, (was.y - at.y) / s.at.cell, lost] });
  } else if (had && !s.plan.stands) Object.assign(s, { slid: now, slide: [0, 0, lost] });  // the list came beside it
  else if (!had && s.plan.stands) Object.assign(s, { rise: now, read: 0 });  // and went: it builds itself once more
  look();
}

/** Where a hand is, in the room's cells. */
function cellAt({ clientX, clientY }) {
  return { x: (clientX - s.at.left0) / s.at.cell, y: (clientY - s.at.top0) / s.at.cell, when: Date.now() };
}

/** @param {PointerEvent} event a move over the empty ground */
function touch(event) {
  if (!s.canvas || !s.words || s.gone || s.away || calm.matches) return;
  const at = cellAt(event), last = s.hands.at(-1);
  s.seen = at.when;
  if (last && !last.press && at.when - last.when < 40) s.hands[s.hands.length - 1] = at;  // one a look is enough
  else s.hands = [...s.hands.slice(-11), at];                        // the way behind it closes slowly
  if (!s.timer || at.when - s.drawn >= QUICK_MS) soon();             // in the next frame
}

/** @param {PointerEvent} event a press there: on the mark, on a fire, or beside them */
function press(event) {
  if (!s.canvas || !s.words || s.gone || s.away || calm.matches) return;
  touch(event);
  const at = cellAt(event), x = at.x - s.at.ox, y = at.y - s.at.oy, of = s.plan;
  const flame = of.stands && Math.abs(Math.abs(x) - of.fire) < 9 && y > of.rim - 24 && y < of.rim + 5;
  if (Math.abs(x) < MARK[0] && Math.abs(y) < MARK[1]) {              // the boat comes, once at a time
    if (at.when - s.boat > gate.BOAT_MS) s.boat = at.when;
  } else if (flame) s.flare[Number(x > 0)] = at.when;
  else s.hands = [...s.hands, { ...at, press: true }];               // a ring through the mist
  soon();
}

/** The card is gone or covered: it goes, now. */
function aside() {
  if (!s.canvas || s.away || s.gone) return;                         // none, or aside, or on its way
  Object.assign(s, { gone: Date.now(), last: s.cells.slice() });
  door(false);                                                       // a box that opens now has the window
  look();
}

globalThis.startScene = { aside, begin, planOf, press, seen: s, touch, welcome, when, SLIDE_MS };  // the one name
}
