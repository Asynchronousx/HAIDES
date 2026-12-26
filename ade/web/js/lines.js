// A sign drawn as thin lines, laid on the screen's own pixels: what a drawing says on its grid is moved, by less than a
// pixel, to where a line that is straight fills whole pixels and is sharp, at every zoom and on every screen. Two equal
// sides stay equal: each place is counted from the middle of the grid. Pure: it reads a drawing and answers paths; who
// puts them on the page is `js/cells`, the drawings are `js/line_signs` and what a coding CLI's file says.
// A drawing is `{ grid, parts }`: how high its grid is, or how wide and how high it is, and its parts, each `[tag,
// attributes]` as an SVG has them (`path`, `circle`, `rect`); a part with a `tone` gets a class of its own (an eye).
const NEEDS = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7, Z: 0 };  // the numbers of each command
const GAP = /[\s,]*/y, LETTER = /[a-z]/iy, FLAG = /[01]/y;           // between two; a command; an arc's yes or no
const NUMBER = /[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?/iy;           // as a path may write one
const QUARTER = 0.02;                                                // how near an arc is to a quarter, in units
const read = new WeakMap();                                          // a drawing → its parts' steps, read once

/**
 * The commands of a path with their numbers, as they stand; what is no path ends it.
 * @param {string} d the path's data
 * @returns {Array<[string, number[]]>} the letter and its numbers, once for each group of them
 */
function commandsOf(d) {
  const out = [];
  let at = 0, letter = "";                                           // where it is read; the command that goes on
  const take = (what) => {                                           // the next word of a kind, or null
    GAP.lastIndex = at;
    at += GAP.exec(d)[0].length;
    what.lastIndex = at;
    const found = what.exec(d);
    if (found) at += found[0].length;
    return found && found[0];
  };
  for (;;) {
    const next = take(LETTER);
    letter = next || { m: "l", M: "L", z: "", Z: "" }[letter] || letter;  // more places after a move are lines
    const needs = NEEDS[letter.toUpperCase()];
    if (needs === undefined || (!next && !needs)) return out;        // nothing more, or no path
    const n = [];
    for (let k = 0; k < needs; k += 1) n.push(take(/a/i.test(letter) && (k === 3 || k === 4) ? FLAG : NUMBER));
    if (n.includes(null)) return out;                                // cut short: what stands before it is drawn
    out.push([letter, n.map(Number)]);
  }
}

/**
 * A path in its own units, every place from the grid's corner.
 * @param {string} d the path's data
 * @returns {Array<Array>} steps: `["M", x, y]`, `["L", x, y]`, `["C", …6]`, `["Q", …4]`, `["A", rx, ry, turn, large,
 *   sweep, x, y]`, `["Z"]`
 */
export function stepsOf(d) {
  const out = [];
  let [x, y] = [0, 0], from = [0, 0], turn = null;                   // the pen; where it began; a curve's last handle
  for (const [letter, n] of commandsOf(d)) {
    const up = letter.toUpperCase(), own = letter !== up;            // a small letter counts from the pen
    const all = up === "A" ? [...n.slice(0, 5), ...(own ? [n[5] + x, n[6] + y] : n.slice(5))]
      : up === "H" ? [own ? n[0] + x : n[0], y] : up === "V" ? [x, own ? n[0] + y : n[0]]
        : n.map((v, k) => (own ? v + (k % 2 ? y : x) : v));
    const smooth = (up === "S" || up === "T") && (turn || [x, y]);   // it goes on as the curve before it came
    const as = { H: "L", V: "L", S: "C", T: "Q" }[up] || up;         // one form for each kind
    out.push([as, ...(smooth ? [2 * x - smooth[0], 2 * y - smooth[1]] : []), ...all]);
    const last = out.at(-1);
    turn = as === "C" ? last.slice(3, 5) : as === "Q" ? last.slice(1, 3) : null;
    [x, y] = as === "Z" ? from : last.slice(-2);                     // closed: back where it began
    if (as === "M") from = [x, y];
  }
  return out;
}

/**
 * A box as steps too: its sides and its round corners.
 * @param {string} tag `path` or `rect` (a circle is laid by itself, `round`)
 * @param {object} a its attributes
 * @returns {Array<Array>} steps, as `stepsOf` has them
 */
function partSteps(tag, a) {
  if (tag !== "rect") return stepsOf(a.d);
  const { x, y, width: w, height: h, rx: r = 0 } = a, arc = (to, down) => ["A", r, r, 0, 0, 1, to, down];
  return [["M", x + r, y], ["L", x + w - r, y], arc(x + w, y + r), ["L", x + w, y + h - r], arc(x + w - r, y + h),
    ["L", x + r, y + h], arc(x, y + h - r), ["L", x, y + r], arc(x + r, y), ["Z"]];
}

/**
 * Where each step ends in the box: on the pixels; the two ends of a corner between two straight lines as far from where
 * those meet, so that it is round however its place fell; a closed part begins where its last corner ends.
 * @param {Array<Array>} steps the part, in its own units
 * @param {Array<function(number): number>} place a unit's place in the box, on the pixels: across, and down
 * @param {number} by pixels in a unit
 * @returns {Array<[number, number]>} one a step
 */
function endsOf(steps, place, by) {
  const at = (x, y) => [place[0](x), place[1](y)];
  const ends = steps.map((step) => (step.length > 1 ? at(...step.slice(-2)) : null));  // but for a closing
  let first = 0;                                                     // where the part being read begins
  steps.forEach((step, k) => {
    const before = steps[k - 1], after = steps[k + 1];
    if (step[0] === "M") first = k;
    if (step[0] === "Z" && near(steps[first], before)) ends[first] = ends[k - 1];
    if (step[0] !== "A" || !"ML".includes(before[0]) || (after && !"LZ".includes(after[0]))) return;  // no such corner
    const [, rx, ry, , , sweep] = step, [x, y] = before.slice(-2), [tx, ty] = step.slice(-2);
    if (!isQuarter(rx, ry, tx - x, ty - y)) return;
    const own = (x - tx) * (ty - y) > 0 === !!sweep;                 // the lines meet over or beside where it began
    const [kx, ky] = own ? at(x, ty) : at(tx, y);
    const r = Math.max(1, Math.round(rx * by)), to = [Math.sign(tx - x) * r, Math.sign(ty - y) * r];  // whole pixels
    ends[k - 1] = own ? [kx, ky - to[1]] : [kx - to[0], ky];
    ends[k] = own ? [kx + to[0], ky] : [kx, ky + to[1]];
  });
  return ends;
}

/**
 * One part laid on the pixels of a box.
 * @param {Array<Array>} steps the part, in its own units
 * @param {Array<function(number): number>} place a unit's place in the box, on the pixels: across, and down
 * @param {number} by pixels in a unit
 * @returns {string} the data of a path in the box's pixels
 */
function laid(steps, place, by) {
  const ends = endsOf(steps, place, by);
  let [x, y] = [0, 0], [px, py] = [0, 0], from = [0, 0, 0, 0];       // the pen in units, and in the box; where it began
  return steps.map(([letter, ...n], k) => {
    if (letter === "Z") { [x, y, px, py] = from; return "Z"; }
    const [tx, ty] = n.slice(-2), [qx, qy] = ends[k];                // where this one goes, in units and in the box
    const start = (i) => (i % 2 ? py + (n[i] - y) * by : px + (n[i] - x) * by);  // a handle, from its own end
    const end = (i) => (i % 2 ? qy + (n[i] - ty) * by : qx + (n[i] - tx) * by);
    const own = letter === "C" ? [start(0), start(1), end(2), end(3)]
      : letter === "Q" ? [(start(0) + end(0)) / 2, (start(1) + end(1)) / 2]
        : letter === "A" ? arcOf(n, [tx - x, ty - y], [qx - px, qy - py], by) : [];
    [x, y, px, py] = [tx, ty, qx, qy];
    if (letter === "M") from = [x, y, px, py];
    return `${letter}${[...own, qx, qy].map((v) => +v.toFixed(3)).join(" ")}`;
  }).join("");
}

/**
 * A circle on the pixels: round, its middle on one and its outermost places too.
 * @param {{cx: number, cy: number, r: number}} a its attributes
 * @param {Array<function(number): number>} place a unit's place in the box, on the pixels: across, and down
 * @param {number} by pixels in a unit
 * @returns {string} the data of a path in the box's pixels
 */
function round({ cx, cy, r }, place, by) {
  const [x, y, side] = [place[0](cx), place[1](cy), Math.max(1, Math.round(r * by))];
  return `M${x - side} ${y}a${side} ${side} 0 1 1 ${2 * side} 0a${side} ${side} 0 1 1 ${-2 * side} 0Z`;
}

/** Whether two steps end at one place, in the drawing's units. */
function near(one, other) {
  return Math.abs(one.at(-2) - other.at(-2)) + Math.abs(one.at(-1) - other.at(-1)) < QUARTER;
}

/** Whether an arc is a quarter: as wide as its one radius and as high as the other. */
function isQuarter(rx, ry, dx, dy) {
  return Math.abs(Math.abs(dx) - rx) < QUARTER && Math.abs(Math.abs(dy) - ry) < QUARTER;
}

/**
 * An arc's own numbers once its two ends stand on the pixels: a quarter stays one, so that it meets the straight lines
 * beside it without a corner; any other is as much larger as the way between its ends.
 * @param {number[]} n rx, ry, turn, large, sweep, and its end
 * @param {number[]} way from end to end, in units
 * @param {number[]} now and in the box's pixels
 * @param {number} by pixels in a unit
 * @returns {number[]} the same five
 */
function arcOf([rx, ry, ...flags], [dx, dy], [wx, wy], by) {
  if (isQuarter(rx, ry, dx, dy)) return [Math.abs(wx), Math.abs(wy), ...flags.slice(0, 3)];
  const more = Math.hypot(dx, dy) ? Math.hypot(wx, wy) / Math.hypot(dx, dy) : by;  // its ends together: as the drawing
  return [rx * more, ry * more, ...flags.slice(0, 3)];
}

/**
 * A drawing in a box, on whole pixels.
 * @param {{grid: (number|[number, number]), parts: Array<[string, object]>}} drawing its grid and its parts
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @param {number} weight how thick a line is, whole pixels: an odd one is sharp between two edges, an even one on one
 * @returns {{d: string, tone: string}[]} a path for each part, and its tone, "" for the words' colour
 */
export function linesIn(drawing, wide, high, weight) {
  if (!read.has(drawing)) read.set(drawing, drawing.parts.map(([tag, a]) => tag !== "circle" && partSteps(tag, a)));
  const grid = [drawing.grid].flat(), [across, down] = [grid[0], grid.at(-1)];  // a square one says one number
  const by = Math.min(wide / across, high / down);                   // pixels in a unit
  const place = [[wide, across / 2], [high, down / 2]].map(([side, half]) => {  // the box's side; the grid's middle
    const middle = weight % 2 ? Math.floor((side - 1) / 2) + 0.5 : Math.floor(side / 2);  // the box's, for this weight
    const most = Math.floor(Math.min(middle, side - middle) - weight / 2);  // so far a line is whole in the box
    return (u) => middle + Math.sign(u - half) * Math.min(most, Math.round(Math.abs(u - half) * by));  // both alike
  });
  return drawing.parts.map(([tag, a], k) => ({ tone: a.tone || "",
    d: tag === "circle" ? round(a, place, by) : laid(read.get(drawing)[k], place, by) }));
}
