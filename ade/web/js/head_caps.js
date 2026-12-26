// Icons on the capitals of the words beside them: the left bar's heads (task p9c2e1, the person: «sessions label and
// icons are disaligned»), the line over the session (js/topline) and the key menu's right end (js/keymenu). A line
// centres its parts, but its words' capitals do not stand on that middle: the text is drawn on a whole-pixel baseline,
// and a hinted cap height (9 px at 13 px) is odd, so the capitals' middle falls half a pixel off a whole-pixel line's
// middle, and the icons looked half a pixel low; in a font with less room over its letters than under them, 2 px low
// (Liberation Mono at 140 %). `align` measures, on one word of the line, how far the
// capitals' middle stands from the line's middle (the baseline as drawn, rounded to a whole pixel, less half the cap
// height of «H», both from the browser's own text metrics for the word's computed font) and writes it, in half pixels,
// as `--caps-shift`; bar.css and centre.css move the icons by it (their drawings only: no box moves, so nothing else in
// the line shifts). Every head of the bar draws its label in the same font and stands on a whole pixel, so one figure
// on `#bar`, `--head-caps-shift`, serves the three: the bar's other lines have smaller words and go by the page's; any
// other line keeps its own. A hidden line measures nothing and keeps the last.
// The panels' and the menus' lines are many and drawn anew, so `page` writes one figure for them all on the root, from
// the font alone, at each change of the font or the size (js/theme); style.css moves their icons by it.
// A leaf: no import.

let pen = null;                                                      // the browser's text metrics, nothing drawn

/**
 * Measure the capitals' offset on `label` inside `head` and write it: `--head-caps-shift` to the bar for one of its
 * heads, else `--caps-shift` to the line itself.
 * @param {HTMLElement} label the head's label, or a word of the line (its words a text node of its own)
 * @param {HTMLElement} head the line that centres its parts
 */
export function align(label, head) {
  const bar = head.closest("#bar"), owner = bar || head;             // where the figure is written
  const name = bar ? "--head-caps-shift" : "--caps-shift";           // and what it is called there
  const text = [...label.childNodes].find((n) => n.nodeType === 3 && n.textContent.trim());  // the label's words
  if (!text) return;                                                 // no words
  const range = document.createRange();                              // the words' own box
  range.selectNodeContents(text);                                    // the text node
  const box = range.getBoundingClientRect(), line = head.getBoundingClientRect();  // the words; the head
  if (!box.height || !line.height) return;                           // hidden: nothing to measure
  pen = pen || new OffscreenCanvas(1, 1).getContext("2d");           // at the first measure: a file may load without it
  const style = getComputedStyle(label);                             // the label's font as drawn
  pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;  // weight, size, family list
  const m = pen.measureText("H");                                    // a flat capital: its top is the cap height
  const caps = Math.round(box.top + m.fontBoundingBoxAscent) - m.actualBoundingBoxAscent / 2;  // the capitals' middle
  const shift = Math.round((caps - (line.top + line.height / 2)) * 2) / 2;  // from the line's middle, in half pixels
  const value = `${shift}px`;                                        // the variable's value
  if (owner.style.getPropertyValue(name) === value) return;          // as it stands
  owner.style.setProperty(name, value);                              // changed
}

/**
 * The capitals' offset from the middle of any line of the page's own text, on the root. The browser stands the words
 * in their line on a whole pixel (half of what the line leaves free, rounded down, over them) and draws the baseline
 * on one, so a line at a part of a pixel has them up to a quarter higher or half a pixel lower than one at a whole:
 * rounded up to the half pixel, the figure is never more than half a pixel off in either.
 * @param {string} family the family list, as the sheets have it
 * @param {number} size the text's size as drawn, px
 * @param {number} line the line's height, px
 */
export function page(family, size, line) {
  pen = pen || new OffscreenCanvas(1, 1).getContext("2d");           // as for a line
  pen.font = `${size}px ${family}`;                                  // the page's text
  const m = pen.measureText("H"), up = m.fontBoundingBoxAscent;      // its room over the baseline
  const over = Math.floor((line - up - m.fontBoundingBoxDescent) / 2);  // the line's own, over the words
  const off = over + up - m.actualBoundingBoxAscent / 2 - line / 2;  // the capitals' middle from the line's
  document.documentElement.style.setProperty("--caps-shift", `${Math.ceil(off * 2) / 2}px`);  // in half pixels
}
