// How a chord of the key map is drawn for the eye. On the first system and the third in words with `+` between
// (`ctrl+q`); on the second in that system's signs with nothing between, the modifiers in the order of its menus
// (Control, Option, Shift, Command), then the key, a letter as its cap shows it (`⇧⌘S`). A key pressed alone is drawn
// the same on each: `n`, `↵`, `esc`. One drawing for the key menu, the help and every text that names a chord through
// them. Pure: the system is the one served (`js/host`) unless another is asked for.
import { host, MACOS } from "./host.js";                             // whose keys these are

const KEYS = { up: "↑", down: "↓", left: "←", right: "→", enter: "↵", tab: "tab", esc: "esc" };  // a named key, pressed alone or in words
const SIGNS = { ...KEYS, tab: "⇥", esc: "⎋" };                       // the same beside the second system's signs
const HELD = [["ctrl", "⌃"], ["alt", "⌥"], ["shift", "⇧"], ["meta", "⌘"]];  // its modifiers, in its menus' order

/**
 * A chord as a person reads it.
 * @param {string} chord the key map's name: `ctrl+q`, `meta+shift+s`, `enter`, `?`, `meta++`
 * @param {string} [on] the system; the one served when left out
 * @returns {string} `ctrl+q`; on the second system `⌃Q`, `⇧⌘S`; a key alone: `↵`, `?`
 */
export function shown(chord, on = host()) {
  const parts = chord.split("+");                                    // modifiers, then the key
  const key = parts.pop() || "+";                                    // `+` itself splits into empty parts
  const held = parts.filter((p) => p);                               // the modifiers, in the key map's order
  if (on !== MACOS || !held.length) return [...held, KEYS[key] || key].join("+");  // in words, or a key alone
  const signs = HELD.filter(([name]) => held.includes(name)).map(([, sign]) => sign);  // in the menus' order
  return signs.join("") + (SIGNS[key] || key.toUpperCase());         // `⌃⇥`, `⌘+`, `⇧⌘S`
}
