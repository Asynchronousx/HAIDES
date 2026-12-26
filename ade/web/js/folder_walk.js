// Tab's walk through the rows under New session's folder field, as the person's shell walks its menu under the line: each
// Tab writes the next row in the field and lights it, Shift+Tab the previous, and ↓ ↑ do the same while it lasts, around
// the list's ends. A typed key goes on from what the field holds (`js/folder_complete` ends the walk then). The rows,
// their order and what precedes them are the backend's answer (`folders`); nothing is decided here.

/**
 * One step of the walk. The row reached is written after the directory as
 * typed (`typed_directory`: `~/…` stays under `~`; empty for whole paths), with no `/` after it, so that a typed
 * `/` goes into it.
 * @param {object} s the field's state (`js/folder_complete`): the answer listed, its highlight `at`, its field
 * @param {number} delta +1 the next row, -1 the previous
 * @param {function(object, string): void} write puts a text in the field without taking it for typing
 */
export function step(s, delta, write) {
  const r = s.listed;                                                // the answer the list holds
  s.walk = true;                                                     // from here until a key is typed
  const n = r.names.length;                                          // the rows listed
  s.at = s.at < 0 ? (delta > 0 ? 0 : n - 1) : (s.at + delta + n) % n;  // the next one, around the ends
  write(s, `${r.typed_directory}${r.names[s.at]}`);                  // its path, in the form typed
}
