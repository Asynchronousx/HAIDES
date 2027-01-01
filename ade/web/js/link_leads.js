// Where a terminal's own link leads (OSC 8: a program puts words over an address), said before it opens. The words may
// say anything, another address among it, so while the pointer rests on them the browser's hint holds the address
// itself, as the browser will read it, and the gesture that opens it. The widget tells when the pointer comes onto a
// link and when it is off it, a row drawn again under a still pointer included (`js/link_open.linkHandler`).
// Such words are no path of the screen's, whatever they look like (`v1.0.0`, `README.md`): the program has said what
// they mean, and the screen's two rules (`js/links`, `js/link_hover`) ask `wordsOpen` before they take them. Words that
// hold an address are the exception: the one a person reads there opens, or none does; never the one behind it.
const HOW = "Shift+click opens it";                                  // the hint's second line: the one gesture
const ADDRESS = /https?:\/\//i;                                      // what words that hold an address have in them
let on = null;                                                       // the widget whose own link is under the pointer

/**
 * The pointer came onto a link: its widget's hint says where it leads.
 * @param {MouseEvent} event the move; the last one again when the widget has drawn that row anew
 * @param {string} uri the link's address: the widget hands over `http` and `https` alone
 * @param {function(MouseEvent): boolean} owned whether the screen opens its own words there (it asks `wordsOpen`)
 */
export function enter(event, uri, owned) {
  on = event.target.closest(".xterm");                               // first: `owned` goes by it
  on.title = owned(event) ? read(uri) : `${read(uri)}\n${HOW}`;      // no gesture that would not hold
}

/** The pointer is off the link, or the link is gone from under it. */
export function leave() {
  on.removeAttribute("title");                                       // the widget says so only after an `enter`
  on = null;                                                         // the words are the screen's again
}

/**
 * Whether the screen may read a text under the pointer as a path or an address of its own.
 * @param {string} text the screen's candidate there
 * @returns {boolean} false on a program's link, unless its words hold an address
 */
export function wordsOpen(text) {
  return on === null || ADDRESS.test(text);                          // what a person reads is never overruled
}

/**
 * An address as the browser reads it: its host in plain letters (a look-alike one is `xn--…`), and without the name and
 * password that may stand before the host and pass for one.
 * @param {string} uri the address as the program wrote it
 * @returns {string} what the hint says
 */
function read(uri) {
  const to = new URL(uri);                                           // the widget has read it the same way
  to.username = to.password = "";                                    // `https://known.site@other.site/`
  return to.href;                                                    // every other letter as `%…`
}
