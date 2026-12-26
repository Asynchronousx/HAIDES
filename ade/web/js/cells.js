// A sign made of cells, drawn so that each cell is a whole number of the screen's own pixels, at every zoom and on every
// screen: no edge is ever blurred, no cell wider than its neighbour. A drawing is a table: the same sign once for each
// size it is drawn at, finest first, each a list of rows of characters, one a cell. `.` is the ground; any other
// character is a tone: its cells have the class `cells-<character>` and the colour of the text, unless a sheet gives that
// class another (an eye). A new drawing is one table changed.
// Of a table the size that fills the box best is taken, one or more pixels a cell, and taken again when the box changes
// (the zoom, another screen, shown at last). Under the pointer a sign grows: where the table has a size a little larger,
// that one is shown in its place, as sharp as the first (cells.css); where it has none, the sign keeps its size.
// For who chose «minimal» (`data-style` on the root, js/theme) the same sign is drawn as thin lines in the same box
// (`js/lines`), all of them equally thick, whatever the box, and grows as a line drawing can. A choice made while the
// page stands draws every sign anew before the next paint.
import { linesIn } from "./lines.js";                                // a line drawing on whole pixels

const SVG = "http://www.w3.org/2000/svg";                            // the namespace of inline drawings
const GROWTH = 1.15;                                                 // how much larger under the pointer (`--grow`)
const MOST = 1.3;                                                    // and never more than this
const SHARE = 14;                                                    // a thin line is a fourteenth of an icon
const kept = new WeakMap();                                          // a sign → its drawings, its box, its groups
const made = new WeakMap();                                          // a drawing → what was drawn of it, by the box
const boxes = new ResizeObserver((all) => {                          // before a paint
  const thick = weight();                                            // once for all of them
  for (const one of all) fit(one.target, one.contentRect, thick);
});

/**
 * How large each size of a table is in a box, with as many pixels a cell as fit.
 * @param {string[][]} table the sizes, finest first
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @returns {{rows: string[], by: number, size: number}[]} one a size: its cells, the pixels a cell has, its longer side
 */
function sizesIn(table, wide, high) {
  return table.map((rows) => {                                       // each size
    const by = Math.floor(Math.min(wide / rows[0].length, high / rows.length));  // whole pixels, 0 when it has no room
    return { rows, by, size: Math.max(rows[0].length, rows.length) * by };
  });
}

/**
 * The size of a drawing for a box, and the one for a sign under the pointer.
 * @param {string[][]} table the sizes, finest first
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @returns {{rest: object, grown: ?object}} `rest` fills the box best, the finer one where two fill it alike (one pixel
 *   a cell of the smallest where none has room); `grown` is the nearest to `GROWTH` times as large, null without one
 */
export function sizesFor(table, wide, high) {
  const fits = sizesIn(table, wide, high).filter((one) => one.by > 0);  // those with room
  const small = table.reduce((a, b) => (b[0].length < a[0].length ? b : a));  // the smallest
  const rest = fits.reduce((a, b) => (b.size > a.size ? b : a), fits[0])  // the first is the finest
    || { rows: small, by: 1, size: Math.max(small[0].length, small.length) };
  const off = (one) => Math.abs(one.size - rest.size * GROWTH);      // how far from the size wanted
  const larger = table.flatMap((rows) => [1, 2, 3, 4, 5, 6].map((by) => (  // every size, at every number of pixels a cell
    { rows, by, size: Math.max(rows[0].length, rows.length) * by })))
    .filter((one) => one.size > rest.size && one.size <= rest.size * MOST);
  return { rest, grown: larger.reduce((a, b) => (off(b) < off(a) ? b : a), larger[0]) || null };
}

/**
 * One size of a drawing, its ink in the middle of the box, on whole pixels: signs beside each other share one middle.
 * Where the ink has an odd number of them and the box an even one, or the other way round, it is half a pixel higher.
 * @param {{rows: string[], by: number}} one the size, and the pixels a cell has
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @param {string} cls the class of the group
 * @returns {SVGElement} a group with one path a tone
 */
function drawn({ rows, by }, wide, high, cls) {
  const inked = rows.map((row) => row.search(/[^.]/)), has = (at) => at >= 0;  // where each row's ink begins, -1: it has none
  const first = inked.findIndex(has), last = inked.findLastIndex(has), from = Math.min(...inked.filter(has));  // its edges
  const to = Math.max(...rows.map((row) => row.replace(/\.+$/, "").length));  // one past the last column with any
  const left = Math.floor((wide - (from + to) * by) / 2), top = Math.floor((high - (first + last + 1) * by) / 2);  // whole
  const tones = {};                                                  // a tone → the outline of its cells
  rows.forEach((row, y) => {                                         // runs of one tone, a box each
    for (const run of row.matchAll(/([^.])\1*/g)) {
      const long = run[0].length * by;                               // the run's width
      tones[run[1]] = `${tones[run[1]] || ""}M${left + run.index * by} ${top + y * by}h${long}v${by}h${-long}z`;
    }
  });
  const group = document.createElementNS(SVG, "g");                  // shown or not by cells.css
  group.setAttribute("class", tones.s ? `${cls} cells-toned` : cls);  // three tones: the sheet mixes them
  group.dataset.over = Math.abs(high - (first + last + 1) * by) % 2 / 2;  // how much higher, of a pixel
  for (const [tone, d] of Object.entries(tones)) {                   // each tone
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("class", `cells-${tone}`);                     // the text's colour, or a sheet's
    path.setAttribute("d", d);
    group.append(path);
  }
  return group;
}

/**
 * A line drawing in a box: a path for each part.
 * @param {object} drawing as `js/lines` has one
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @param {number} thick how thick its lines are, in the same
 * @returns {SVGElement} a group, stroked in the colour of the text unless a sheet gives a tone another
 */
function lined(drawing, wide, high, thick) {
  const group = document.createElementNS(SVG, "g");
  group.setAttribute("class", "lines");                              // cells.css: round ends
  group.setAttribute("stroke-width", thick);                         // one unit is one pixel of the screen
  group.dataset.over = ((high - thick) % 2) / 2;                     // its middle line is on whole pixels too, as `drawn`
  for (const { d, tone } of linesIn(drawing, wide, high, thick)) {   // each part
    const path = document.createElementNS(SVG, "path");
    if (tone) path.setAttribute("class", `lines-${tone}`);           // an eye; what is filled
    path.setAttribute("d", d);                                       // numbers alone, whatever the drawing said
    group.append(path);
  }
  return group;
}

/**
 * What is drawn of a table, or of a line drawing, for a box, made at the first sign of it that needs it: a list has the
 * same sign many times.
 * @param {string[][]|object} drawing the sizes in cells, finest first, or a line drawing
 * @param {number} wide the box, in the screen's pixels
 * @param {number} high and down
 * @param {number} thick how thick a line is; 0: cells
 * @returns {SVGElement[]} the group at rest and, where a sign in cells grows, the larger one: to be cloned
 */
function groupsFor(drawing, wide, high, thick) {
  if (!made.has(drawing)) made.set(drawing, new Map());              // nothing drawn of it yet
  const all = made.get(drawing), at = `${wide} ${high} ${thick}`;    // by the box
  if (!all.has(at)) {
    const { rest, grown } = thick ? {} : sizesFor(drawing, wide, high);  // the two sizes
    all.set(at, thick ? [lined(drawing, wide, high, thick)]
      : [drawn(rest, wide, high, "cells-rest"), ...(grown ? [drawn(grown, wide, high, "cells-grown")] : [])]);
  }
  return all.get(at);                                                // kept
}

/**
 * How thick every thin line of the window is, on this screen at this zoom: one weight, a sign's own box does not count.
 * @returns {number} whole pixels of the screen, at least one
 */
function weight() {
  const icon = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--icon"));  // zoomed already
  return Math.max(1, Math.round((icon || 16) * (window.devicePixelRatio || 1) / SHARE));
}

/**
 * Draw a sign for the box it has now, in the style the window has now.
 * @param {SVGElement} svg the sign
 * @param {{width: number, height: number}} box its box, in the page's pixels, before any growth
 * @param {number} thick what a thin line has (`weight`)
 */
function fit(svg, box, thick) {
  const ratio = window.devicePixelRatio || 1, of = kept.get(svg);    // the screen's pixels in one of the page's
  const wide = Math.round(box.width * ratio), high = Math.round(box.height * ratio);  // whole already (cells.css)
  const line = of.lines && (of.style || document.documentElement.dataset.style) === "minimal" ? thick : 0;  // 0: none
  if (!wide || !high || of.at === `${wide} ${high} ${line}`) return;  // not shown, or drawn already
  of.at = `${wide} ${high} ${line}`;
  const groups = groupsFor(line ? of.lines : of.table, wide, high, line).map((one) => one.cloneNode(true));  // drawn once
  svg.setAttribute("viewBox", `0 0 ${wide} ${high}`);                // one unit is one pixel of the screen
  svg.style.setProperty("--over", groups[0].dataset.over);           // for a sheet that moves it by whole pixels
  svg.classList.toggle("grows", groups.length > 1);                  // cells.css: the second in place of the first
  svg.classList.toggle("lined", line > 0);                           // cells.css: stroked, and it may be stretched
  for (const old of of.groups) old.remove();                         // what else the caller put in it stays
  svg.prepend(...groups);                                            // under that
  of.groups = groups;
}

/** Draw the signs on the page again where something else than their box changed; the others as they get a box. */
function again() {
  const all = [...document.querySelectorAll("svg.cells")].filter((svg) => kept.has(svg)), thick = weight();
  const at = all.map((svg) => { const css = getComputedStyle(svg);   // read before any is drawn; before any growth
    return { width: parseFloat(css.width) || 0, height: parseFloat(css.height) || 0 }; });
  all.forEach((svg, k) => fit(svg, at[k], thick));
}

/** Tell the sheets how large one of the screen's pixels is, now and whenever the window goes to another screen, where a
 * sign whose box stays as it is in the page's pixels is drawn again. */
function followScreen() {
  const ratio = window.devicePixelRatio || 1;                        // this screen's
  document.documentElement.style.setProperty("--pixel", `${1 / ratio}px`);  // cells.css: a box of whole ones
  again();
  matchMedia(`(resolution: ${ratio}dppx)`).addEventListener("change", followScreen, { once: true });
}
followScreen();                                                      // once, for every sign
new MutationObserver(again).observe(document.documentElement, { attributeFilter: ["data-style"] });  // the other hand

/**
 * A sign, drawn as soon as it has a box, before it is painted.
 * @param {string[][]} table its sizes in cells, finest first; every row of one size equally long
 * @param {string} cls its classes (its box and colour by the sheets, as `icon` gives them)
 * @param {string} name what `data-icon` calls it
 * @param {?object} [lines] the same sign as thin lines (`js/lines`); left out: it is in cells either way
 * @param {string} [style] `retro` or `minimal`, for a sign that shows one of the two; left out: as the window
 * @returns {SVGElement} hidden from a screen reader: the words are its control's
 */
export function cellSign(table, cls, name, lines = null, style = "") {
  const svg = document.createElementNS(SVG, "svg");                  // its box
  svg.setAttribute("class", `${cls} cells`);                         // filled, never stroked (cells.css)
  svg.setAttribute("aria-hidden", "true");
  svg.dataset.icon = name;                                           // which drawing it is, for the checks
  kept.set(svg, { table, lines, style, at: "", groups: [] });        // not drawn yet
  boxes.observe(svg);                                                // told of its box, now and at each zoom
  return svg;                                                        // placed by the caller
}
