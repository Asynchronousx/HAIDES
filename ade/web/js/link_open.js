// How a link on a terminal opens: only a click that carries Shift, through the backend (`open-link`), which checks the
// one string and lets only http and https addresses leave the app (anything else is refused there, said on the key
// menu's line). The screen's addresses (`js/links`) and a terminal's own links (OSC 8: a program makes a word a link)
// follow this one rule. `linkHandler` is the one handler every terminal widget is given (the session's, `js/terminal`;
// the shells', `js/shell_widget`) in place of the library's own, which asks `confirm` and then opens a window: a
// plain click on such a link does nothing and asks nothing. The library hands it only http and https links
// (`allowNonHttpProtocols` is never set), and says when the pointer is on one: where it leads is then told
// (`js/link_leads`). A screen whose own Shift+click listener opens the text under the pointer says so with `opensOwn`,
// so that one click opens once.
import { sendCommand } from "./api.js";                              // the one way out
import { say } from "./keymenu.js";                                  // the page's message line
import { enter, leave } from "./link_leads.js";                      // where a program's link leads

const owners = [];                                                   // screens that open their own text on Shift+click

/**
 * Open a clicked link when the click carries Shift: send `open-link` with it and say the answer; otherwise nothing.
 * @param {MouseEvent} event the click (or the release the widget took as one)
 * @param {string} text the address, or the screen's candidate as it stands
 */
export function activate(event, text) {
  if (event.shiftKey) open(text);                                    // a plain click is never a link here
}

/**
 * Open a link: send `open-link` with it and say the answer.
 * @param {string} text the address, or the screen's candidate as it stands
 */
export function open(text) {
  sendCommand("open-link", { text }).then((answer) => {              // checked and opened by the backend
    say(answer.ok ? came(answer.result) : answer.error);             // what came of it, or refused, with why
  });
}

/**
 * What a followed link came to, in words: the browser may come up behind the window, so its opening is said too.
 * @param {{opened: ?string, problem: ?object}} result the answer of `open-link` or `reveal-link`
 * @returns {string} the problem, «opened in your browser», or "" for what the window itself shows
 */
export function came({ opened, problem }) {
  if (problem) return problem.message;                               // a browser that could not be started
  return opened === "browser" ? "opened in your browser" : "";       // a file is in the pane: seen
}

/**
 * A screen opens the text under the pointer itself on Shift+click: `test(event)` is true where it does.
 * @param {function(MouseEvent): boolean} test whether the screen's own listener opens the text at the event's place
 */
export function opensOwn(test) {
  owners.push(test);                                                 // asked at each link the pointer comes onto, and
}                                                                    // at each activation

/**
 * Whether a screen opens its own text at an event's place.
 * @param {MouseEvent} event a move or a release over a terminal's own link
 * @returns {boolean} true: the link behind the text stays closed
 */
function owned(event) {
  return owners.some((own) => own(event));                           // any of them
}

/** The widgets' link handler: a terminal's own link opens as `activate` says, unless its screen opens the text there;
 * while the pointer is on it, it says where it leads. */
export const linkHandler = {
  activate: (event, uri) => {                                        // the library's call: event, address, range
    if (!owned(event)) activate(event, uri);                         // one click, one open
  },
  hover: (event, uri) => enter(event, uri, owned),                   // the pointer came onto it
  leave,                                                             // and is off it
};
