// The start card's small dog with three heads, on a stage of 36 × 27 cells, and how it stands from one look to the next. Rows of
// characters, `.` nothing, and one letter a tone: `b` the body, `s` the shade, `l` the light parts, `t` the lit square,
// `o` the eye of a session that needs you, `k` nothing drawn, so that the ground shows between two parts. A drawing is a
// Map from a cell (`cell(x, y)`) to its tone. Pure: the clock, the pointer and the chance are given (`js/start_mark`);
// `js/pixel_art` and `js/pixel_play` hand it on, beside the mark's own drawing and the way between the two.
export const WIDE = 36;                                              // the stage, in cells
export const HIGH = 27;                                              // and down
export const MIDDLE = [18, 13];                                      // the mark's centre: the window's middle
export const HEADS = [[6, 9], [18, 6], [30, 9]];                     // where each head looks from: left, middle, right
const ROW = 64;                                                      // a cell's number: its row times this, and its column
const TURN = [1, 0, 2];                                              // which session each head tells: the middle one first
const FACE = ["...bbbbbb...", ".bbbbbbbbbb.", "sbbbbbbbbbbs", "ssb..bb..bss", "ssb..bb..bss", "ssbbbllbbbss",
  "ssbblkklbbss", "s.bllkkllb.s", "..bllllllb..", "...llkkll..."];  // the middle head, from the front
const SIDE = ["....bbbbb..", "...bbbbbbb.", "..bbbbbbbss", "..b..bbbsss", "..b..bbbsss", "lllbbbbbsss", "kkllbbbbbss",
  "llllbbbbbs.", ".lllbbbbb..", "...bbbbbbb.", ".....bbbbbb"];       // the left head; the right one is it, turned
const BODY = [".....bbbbbbbb.....", "...bbbbbbbbbbbb...", "..bbbbbbbbbbbbbb..", "..bbbbbbbbbbbbbb..",
  "..bbbbbttttbbbbb..", "..bbbbbttttbbbbb..", "..bbbbbttttbbbbb..", "..bbbbbttttbbbbb..", ".bbbbbllllllbbbbb.",
  "bbsbbbbllllbbbbsbb", "bbsbbbsllllsbbbsbb", "bbsbbbs....sbbbsbb", "bbsbbbs....sbbbsbb", "bbblllb....blllbbb"];
const TAILS = [["...bb", "...bb", "..bb.", ".bbb.", "bbb..", "bb..."], [".bb..", ".bb..", "..bb.", ".bbb.", "bbb..",
  "bb..."], ["....b", "...bb", "..bbb", ".bbb.", "bbb..", "bb..."]];  // the tail at rest, to the left, to the right
export const BEAT_MS = 125;                                          // awake: eight looks a second
export const RESTING = { tail: 0, look: [0, 1, 1], lift: [0, 0, 0], shut: [0, 0, 0] };  // the dog as it comes
const WAG = [0, 1, 0, 2];                                            // the tail, one after the other
const BLINK = 0.035;                                                 // how likely a head shuts its eyes at a look
const ABOVE = 4;                                                     // the pointer this far over a head lifts it

/**
 * A cell's number in a drawing.
 * @param {number} x its column
 * @param {number} y its row
 * @returns {number} the key of a drawing's Map
 */
export function cell(x, y) {
  return y * ROW + x;                                                // one number a cell
}

/**
 * Where a cell stands.
 * @param {number} key its number
 * @returns {number[]} its column, its row
 */
export function placeOf(key) {
  return [key % ROW, Math.floor(key / ROW)];                         // `cell`, undone
}

/**
 * Put rows of characters into a drawing.
 * @param {Map<number, string>} drawing changed
 * @param {string[]} rows the part
 * @param {number} x its left column
 * @param {number} y its top row
 * @param {{turned?: boolean, apart?: boolean}} [how] turned left to right; apart from what is under it by an empty line
 */
function put(drawing, rows, x, y, { turned = false, apart = false } = {}) {
  const at = rows.flatMap((row, j) => [...row].map((tone, i) => [x + (turned ? row.length - 1 - i : i), y + j, tone]))
    .filter(([, , tone]) => tone !== ".");                           // the part's own cells
  for (const [i, j] of apart ? at : []) {                            // the ground around it, over what is there
    for (const near of [cell(i + 1, j), cell(i - 1, j), cell(i, j + 1), cell(i, j - 1)]) {
      if (drawing.has(near)) drawing.set(near, "k");                 // never a cell more than was drawn
    }
  }
  for (const [i, j, tone] of at) drawing.set(cell(i, j), tone);      // then the part
}

/**
 * The dog as it stands.
 * @param {object} pose how
 * @param {number} pose.tail 0 at rest, 1 to the left, 2 to the right
 * @param {number[]} pose.look for each head 0 when it looks to the left, 1 to the right
 * @param {number[]} pose.lift for each head 1 when it is one cell higher
 * @param {number[]} pose.shut for each head 1 while its eyes are shut
 * @param {number} need how many sessions need the person: one head's eyes for each, the middle head's first
 * @returns {Map<number, string>} the drawing
 */
export function dog({ tail, look, lift, shut }, need) {
  const drawing = new Map();                                         // nothing yet
  const eye = (head, x, y) => {                                      // two cells by two: the light half looks away
    const open = TURN[head] < need ? "o" : "l";                      // a session's, or none's
    for (const j of [0, 1]) for (const i of [0, 1]) {
      drawing.set(cell(x + i, y + j), shut[head] ? "bk"[j] : i === look[head] ? "k" : open);
    }
  };
  put(drawing, TAILS[tail], 27, 17); put(drawing, BODY, 9, 12);      // behind, then the body
  put(drawing, SIDE, 1, 5 - lift[0], { apart: true }); eye(0, 4, 8 - lift[0]);  // the left head
  put(drawing, SIDE, 24, 5 - lift[2], { turned: true, apart: true }); eye(2, 30, 8 - lift[2]);  // the right one
  put(drawing, FACE, 12, 2 - lift[1], { apart: true });              // the middle one, before both
  eye(1, 15, 5 - lift[1]); eye(1, 19, 5 - lift[1]);                  // its two eyes
  return drawing;
}

/**
 * The dog at the next look.
 * @param {object} pose how it stands (`pixel_art.dog`)
 * @param {object} seen what it sees
 * @param {number} seen.now the clock, ms
 * @param {?{x: number, y: number, over: boolean}} seen.pointer in cells, and whether it is over the stage; null: none
 * @param {boolean} seen.happy just pressed
 * @param {function(): number} seen.chance 0 to 1, for the eyes
 * @returns {object} how it stands then
 */
export function next(pose, { now, pointer, happy, chance }) {
  const beat = Math.floor(now / BEAT_MS);                            // which look
  return {
    tail: happy || (pointer && pointer.over) ? WAG[beat % WAG.length] : 0,  // it wags with somebody there
    look: HEADS.map(([x], n) => (pointer ? Number(pointer.x >= x) : pose.look[n])),  // at the pointer
    lift: HEADS.map(([, y], n) => Number(happy ? beat % HEADS.length === n
      : Boolean(pointer) && pointer.y < y - ABOVE)),               // one after the other; or up, to look above
    shut: pose.shut.map((was) => (was ? 0 : Number(chance() < BLINK))),  // one look long
  };
}
