// The HAIDES mark and wordmark (the person: «the logo should be always visible somewhere»), drawn here and nowhere
// else. Four drawings: the hand-tuned 16-unit mark (`markIcon`, at `--mark`, its own size: About's line in the help
// panel), the hand-tuned 24-unit mark (`markIconRow`, at `--mark-row`: the top bar's, the person:
// «most importantly the H logo is too small»), both drawn to the 36-unit mark's parts on whole pixels; the
// 36-unit mark (`aboutMark`, the About panel's top) and the wordmark's outlines (`wordmark`). The stem,
// the bar and the quiet pane take `--dim`, the lit square `--accent` with a soft aura of its own colour: the window's
// one glow. Each drawing carries its own aura filter under an id of its own (a `url(#…)` that resolves into another
// drawing, hidden, draws no aura), and lets the glow out of its box (`overflow: visible`: the lit square starts two
// units from the top, the blur reaches about three). `markControl` is the 24-unit mark as a small control, «About
// HAIDES»: a press opens About (`ade:panel-press` with `about`, `js/panel_route`) and never takes the focus, as help's
// does. It has one place, the window's top bar's left end (`js/topbar`), in every layout. One other place is the
// start card's (`js/card_empty`, `cardMark`): the 36-unit mark in colour with its aura, the name under it; it is the
// empty pane's, never a control.
import { control } from "./look.js";                                 // the small control

const SVG = "http://www.w3.org/2000/svg";                            // the namespace of inline drawings
const REST16 = "M2 2H5V14H2ZM5 7H9V9H5ZM10 9H14V14H10ZM11 10V13H13V10Z";  // the stem (3 wide, as the others' part), the bar, the quiet pane (even-odd)
const LIT16 = "M10 2H14V7H10Z";                                      // the lit square, a path of its own
const REST24 = "M3 3H8V22H3Z M8 10H13V14H8Z M15 15H21V22H15Z M17 17V20H19V17Z";  // the same, 24 units (even-odd): the stem 5 wide, as the 36-unit mark's
const LIT24 = "M15 3H21V10H15Z";                                     // its lit square: every edge on a whole pixel
const REST36 = [                                                     // the 36-unit mark: the stem, the bar, the pane
  ["rect", { x: 0, y: 0, width: 9, height: 36, rx: 1.5 }],
  ["rect", { x: 8, y: 14, width: 12, height: 8 }],
  ["path", { "fill-rule": "evenodd", d: "M25.5 22H34.5A1.5 1.5 0 0 1 36 23.5V34.5A1.5 1.5 0 0 1 34.5 36H25.5A1.5 1.5 0 0 "
    + "1 24 34.5V23.5A1.5 1.5 0 0 1 25.5 22ZM27 25V33H33V25Z" }],
];
const LIT36 = { x: 24, y: 0, width: 12, height: 14, rx: 1.5 };       // its lit square
const WORDMARK = [                                                   // HAIDES as outlines (viewBox -6 -112 627.43 124)
  "M70.05 -47.8V0H86.4V-100H70.05V-57.97H16.35V-100H0V0H16.35V-47.8H70.05Z M142.34 -28.3H187.24L200.42",
  "0L217.99 -0L171.42 -100H162.05L119.76 -0L130.25 0L142.34 -28.3Z M146.59 -38.32 163.8 -78.59 182.56",
  "-38.32H146.59Z M253.98 0H270.33V-100H253.98Z M319.78 0H354.95Q365.61 0 375.02 -3.71Q384.43 -7.41 391.5",
  "-14.13Q398.58 -20.85 402.65 -30.06Q406.73 -39.29 406.73 -50.27Q406.73 -60.84 402.8 -69.99Q398.86 -79.15",
  "391.77 -85.81Q384.7 -92.46 374.87 -96.23Q365.05 -100 353.3 -100H319.78Z M336.13",
  "-9.89V-90.11H349.31Q359.07 -90.11 366.54 -86.84Q373.99 -83.57 379 -78.04Q384.03 -72.48 386.65",
  "-65.21Q389.29 -57.91 389.29 -50Q389.29 -42.88 387.04 -35.67Q384.82 -28.55 379.98 -22.8Q375.17 -17.08",
  "367.65 -13.48Q360.14 -9.89 349.31 -9.89H336.13Z M445.19",
  "0H511.13V-11.4H461.54V-47.8H504.12V-57.97H461.54V-88.6H511.13V-100H445.19V0Z M539.56 -26.15Q539.86",
  "-19.77 542.91 -14.55Q545.95 -9.37 551.17 -5.77Q556.31 -2.22 563.22 -0.28Q570.06 1.65 578.16 1.65Q586.41",
  "1.65 593.07 -0.36Q599.8 -2.38 604.62 -6.18Q609.5 -10.03 612.17 -15.5Q614.84 -20.99 614.84 -27.61Q614.84",
  "-36.79 610.17 -42.74Q605.68 -48.46 598.96 -52.29Q592.41 -56.02 584.74 -58.56Q577.33 -61 571.02",
  "-63.72Q564.89 -66.35 560.85 -69.74Q557.28 -72.74 557.28 -77.75Q557.28 -80.59 558.52 -83.07Q559.76 -85.55",
  "562.22 -87.41Q564.77 -89.34 568.58 -90.54Q572.41 -91.76 577.47 -91.76Q585.87 -91.76 591.66 -88.26Q597.12",
  "-84.96 598.09 -77.76L598.32 -76.1H611.6L611.24 -78.33Q610.34 -83.85 607.2 -88.27Q604.1 -92.63 599.39",
  "-95.64Q594.74 -98.63 588.88 -100.14Q583.07 -101.65 576.79 -101.65Q570.19 -101.65 564.23 -99.92Q558.21",
  "-98.18 553.6 -94.82Q548.92 -91.4 546.17 -86.2Q543.41 -80.97 543.41 -74.31Q543.41 -65.51 547.97",
  "-60.03Q552.34 -54.8 558.92 -51.32Q565.32 -47.95 572.76 -45.56Q579.92 -43.26 586.06 -40.36Q591.99 -37.56",
  "595.87 -33.55Q599.45 -29.85 599.45 -23.49Q599.45 -15.62 593.82 -12.07Q587.77 -8.24 577.47 -8.24Q569.22",
  "-8.24 564.36 -10.35Q559.54 -12.44 557.08 -15.27Q554.62 -18.11 553.77 -21.06Q552.87 -24.23 552.74",
  "-26.35L552.64 -28.16H539.47Z",
].join(" ");
let auras = 0;                                                       // aura filters made so far: each id its own

/**
 * An SVG element with its attributes.
 * @param {string} name the element's name
 * @param {object} attrs its attributes
 * @returns {SVGElement} the element
 */
function node(name, attrs) {
  const el = document.createElementNS(SVG, name);                    // in the SVG namespace
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));  // each attribute
  return el;                                                         // placed by the caller
}

/**
 * A drawing's box: its grid, its class, hidden from a screen reader (its control or its panel carries the words).
 * @param {string} viewBox the grid
 * @param {string} cls its class (sized and filled by the sheets)
 * @returns {SVGElement} the empty drawing
 */
function drawing(viewBox, cls) {
  return node("svg", { viewBox, class: cls, "aria-hidden": "true" }); // the box
}

/**
 * The lit square's aura: a blur of its own colour at three quarters, merged under it, in a filter of the drawing's own.
 * @param {SVGElement} svg the drawing that holds it
 * @param {number} blur the blur's deviation, in the drawing's units
 * @returns {string} the filter's reference, `url(#…)`
 */
function aura(svg, blur) {
  auras += 1;                                                        // a new id
  const id = `mark-aura-${auras}`;                                   // unique in the page
  const filter = node("filter", { id, x: "-80%", y: "-80%", width: "260%", height: "260%" });  // room for the glow
  const fade = node("feComponentTransfer", { in: "b", result: "s" }); // the blur at three quarters
  fade.append(node("feFuncA", { type: "linear", slope: 0.75 }));     // alpha × 0.75
  const merge = node("feMerge", {});                                 // the glow under the square
  merge.append(node("feMergeNode", { in: "s" }), node("feMergeNode", { in: "SourceGraphic" }));  // glow, then square
  filter.append(node("feGaussianBlur", { in: "SourceGraphic", stdDeviation: blur, result: "b" }), fade, merge);
  const defs = node("defs", {});                                     // the drawing's own definitions
  defs.append(filter);                                               // the one filter
  svg.append(defs);                                                  // inside this drawing
  return `url(#${id})`;                                              // what the lit square refers to
}

/**
 * The 16-unit mark at `--mark`: the rest in `--dim`, the lit square in `--accent` with its aura (blur 0.9).
 * @returns {SVGElement} the drawing
 */
export function markIcon() {
  const svg = drawing("0 0 16 16", "mark-svg");                      // never `icon`: help's is the line's first icon
  const filter = aura(svg, 0.9);                                     // its own aura
  svg.append(node("path", { class: "mark-rest", "fill-rule": "evenodd", d: REST16 }),
    node("path", { class: "mark-lit", d: LIT16, filter }));          // the rest, then the lit square over it
  return svg;                                                        // placed by the caller
}

/**
 * The 24-unit mark at `--mark-row`, hand-tuned on its own grid (the box 3..21 × 3..22, every edge on a whole pixel): the
 * rest in `--dim`, the lit square in `--accent` with its aura, in proportion to the 16-unit's (blur 0.9 × 1.5).
 * @returns {SVGElement} the drawing
 */
export function markIconRow() {
  const svg = drawing("0 0 24 24", "mark-svg mark-row");             // sized by `.mark-row` (control.css)
  const filter = aura(svg, 1.35);                                    // its own aura
  svg.append(node("path", { class: "mark-rest", "fill-rule": "evenodd", d: REST24 }),
    node("path", { class: "mark-lit", d: LIT24, filter }));          // the rest, then the lit square over it
  return svg;                                                        // placed by the caller
}

/**
 * The 36-unit mark in a box of 48 units around it, its class given; with an aura of its own (blur in its units), or
 * none (`blur` 0).
 * @param {string} cls its classes (sized and filled by the sheets)
 * @param {number} blur the aura's deviation, 0 for none
 * @returns {SVGElement} the drawing
 */
function mark36(cls, blur) {
  const svg = drawing("-6 -6 48 48", cls);                           // the drawing 42 units wide inside 48
  const filter = blur ? aura(svg, blur) : null;                      // its own aura, or none
  const rest = node("g", { class: "mark-rest" });                    // the stem, the bar, the pane
  for (const [name, attrs] of REST36) rest.append(node(name, attrs)); // each shape
  svg.append(rest, node("rect", { ...LIT36, class: "mark-lit", ...(filter ? { filter } : {}) }));  // the lit square
  return svg;                                                        // placed by the caller
}

/**
 * The 36-unit mark for the About panel's top, in a box of 48 units around it (`--about-mark`), the aura's blur 2.2.
 * @returns {SVGElement} the drawing
 */
export function aboutMark() {
  return mark36("about-mark", 2.2);                                  // in colour, with its aura
}

/**
 * The start card's mark: in colour with its aura (`--first-mark`, blur 2.2), whatever the list holds.
 * @returns {SVGElement} the drawing
 */
export function cardMark() {
  return mark36("card-mark card-first", 2.2);                        // in colour, with its aura
}

/**
 * The wordmark: HAIDES as outlines, `--wordmark` high, in `--text`; named for a screen reader.
 * @param {string} name the product's name, as `about` answered it
 * @returns {SVGElement} the drawing
 */
export function wordmark(name) {
  const svg = node("svg", { viewBox: "-6 -112 627.43 124", class: "wordmark", role: "img", "aria-label": name });
  svg.append(node("path", { d: WORDMARK }));                         // the outlines
  return svg;                                                        // placed by the caller
}

/**
 * The mark as a small control, «About HAIDES», drawn at 24 px: a press opens About and never takes the focus.
 * @returns {HTMLElement} the control, placed by the caller (which adds its place's class)
 */
export function markControl() {
  const el = control(markIconRow(), "About HAIDES", () => document.dispatchEvent(new CustomEvent("ade:panel-press", {
    detail: "about" })));                                            // About, or it closes (`js/panel_route`)
  el.dataset.opens = "about";                                        // told as open while it is
  el.classList.add("mark-ctl");                                      // named for the sheets and the checks
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  return el;                                                         // placed by the caller
}
