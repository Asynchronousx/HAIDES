// Drawn signs made into words, for a screen reader: `4m`, `+12,-3`, `↵`, `⇧⌘S`, a middle dot. What the eye reads at a
// glance is spoken as a letter, as a sign's own name or not at all. Pure: words in, words out; nothing is written here.

const UNITS = { m: "minute", h: "hour", d: "day" };                  // the letters of a time the backend writes (`4m`)
const KEYS = { "↑": "up", "↓": "down", "←": "left", "→": "right", "↵": "enter", "⇥": "tab", "⎋": "escape" };  // a sign → its key
const HELD = { "⌃": "control", "⌥": "option", "⇧": "shift", "⌘": "command" };  // the ones held, before the key: the second system's
const MARKS = { "◐": "running", "✓": "done" };                       // a subagent's mark → what it says

/**
 * Drawn words made to be heard: a key's sign by its name, the middle dots between two of them as pauses.
 * @param {string} words as drawn: `again to hide · esc cancel`, `↵ restore · esc close`, `⇧⌘S`
 * @returns {string} `again to hide, esc cancel`; `enter restore, esc close`; `shift command S`
 */
export function aloud(words) {
  const apart = words.replace(/([↑↓←→↵⇥⎋])(?=[↑↓←→↵⇥⎋⌃⌥⇧⌘])/g, "$1 ");  // `↑↓`: two keys
  const held = apart.replace(/[⌃⌥⇧⌘]/g, (sign) => `${HELD[sign]} `);  // each one held, a word before its key
  return held.replace(/[↑↓←→↵⇥⎋]/g, (sign) => KEYS[sign]).replaceAll(" · ", ", ");  // each key, then the pauses
}

/**
 * `+n,-n`, as said.
 * @param {?{added: number, removed: number}} counts the counts as pushed, or null when there are none
 * @returns {string} e.g. `12 lines added, 3 removed`; "" for none
 */
export function countsSaid(counts) {
  const { added = 0, removed = 0 } = counts || {};                   // a side of zero is not drawn
  const plus = added ? `${many(added, "line")} added` : "";          // `+12`
  const minus = removed ? `${plus ? removed : many(removed, "line")} removed` : "";  // `-3`
  return [plus, minus].filter(Boolean).join(", ");                   // one side, or both
}

/**
 * A time as the backend writes it, its unit in a whole word.
 * @param {string} short `4m`, `3d ago`, `just now`
 * @returns {string} `4 minutes`, `3 days ago`, `just now`
 */
export function long(short) {
  return short.replace(/\b(\d+)([mhd])\b/g, (_all, n, unit) => many(Number(n), UNITS[unit]));  // each one
}

/**
 * A subagent as the strip names it, its mark in a word.
 * @param {string} words its type and what it does, as drawn
 * @param {string} mark `◐`, `✓`, a word (`ended`), or "" for none
 * @returns {string} e.g. `Explore: made-up task 1, done`
 */
export function marked(words, mark) {
  return mark ? `${words}, ${MARKS[mark] || mark}` : words;          // no sign is spoken
}

/**
 * How many of something.
 * @param {number} n how many
 * @param {string} what one of them
 * @returns {string} `1 line`, `12 lines`
 */
export function many(n, what) {
  return `${n} ${what}${n === 1 ? "" : "s"}`;                        // one, or many
}
