// The one module that talks to the backend: `fetch` and `WebSocket` appear here and nowhere else.
// Every address is relative to the page's own, so it stays under the secret's path.
// Each of the five sockets opens again by itself after a close, behind the same object (`js/reconnect`'s waits), until
// the caller closes it; its caller hears each close and each open, and the frames of every socket in turn.
import { scoped, speaking } from "./own_window.js";                 // a session's own window: whose
import { keepOpen } from "./reconnect.js";                           // the waits between tries, what the page says

const LATER = "HAIDES was started again since this page was opened: load the page again";  // another start answers
const GONE = "HAIDES does not answer: start it again";               // nobody does
const trees = { drawn: 0, at: new WeakMap() };                       // the number of the state drawn last; the one each
                                                                     // answer was given at

/**
 * The address of one of the page's sockets.
 * @param {string} route `state` or `term`, relative to the page, with its query
 * @returns {string} the same path with the ws scheme
 */
function socketUrl(route) {
  return new URL(route, location.href).href.replace(/^http/, "ws");  // same host, same secret, ws scheme
}

/**
 * Send one command to the table: the ONE place a command leaves the page.
 * @param {string} name a name of the command table, written as a string literal by the caller
 * @param {object} [args] its arguments, by name
 * @returns {Promise<{ok: boolean, result?: *, error?: string}>} the table's answer, unchanged; a request that
 *   could not be made at all answers `{ok: false, error}` too, so a caller never has to catch
 */
export async function sendCommand(name, args = {}) {
  try {
    const response = await fetch(scoped("command"), { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, args: speaking(name, args) }) });                       // relative: under the secret
    const answer = await response.json();                            // {ok, result} or {ok: false, error}
    trees.at.set(answer, Number(response.headers.get("X-Answered-At")) || 0);  // for `isDrawn`
    if (answer.ok && ["hide", "hide-all"].includes(name)) {          // by whichever way: `js/hidden_said` says it
      document.dispatchEvent(new CustomEvent("ade:hidden", { detail: [answer.result.hidden].flat() }));  // rows' keys
    }
    return answer;                                                   // unchanged
  } catch (error) {                                                  // no JSON: a later start of the backend
    return { ok: false, error: error instanceof SyntaxError ? LATER : GONE };  // no answer at all: it is gone
  }
}

/**
 * Whether the page has drawn what a command did. Its answer and the push of the new state come by two ways, either of
 * them first: until then the page still shows, and its keys act on, what was there before.
 * @param {object} answer `sendCommand`'s, that very object
 * @returns {boolean} the state of that moment is drawn, or a later one; true for an answer that names none
 */
export function isDrawn(answer) {
  return (trees.at.get(answer) || 0) <= trees.drawn;
}

const page = { said: new Map(), shown: "", onLink: () => {} };       // each socket's state; the page's; its listener
const count = { sockets: 0 };                                        // numbers each socket the page opens

/**
 * What the page says while sockets cannot be reached: the most serious of their states ("stopped" over
 * "reconnecting" over ""), told to the page's listener (`openState`'s `onLink`) when it changes.
 * @param {number} id the socket's number
 * @param {string} state its state now
 */
function told(id, state) {
  if (state) page.said.set(id, state); else page.said.delete(id);    // kept while it says something
  const all = [...page.said.values()];                               // every socket's
  const worst = all.includes("stopped") ? "stopped" : all.includes("reconnecting") ? "reconnecting" : "";  // the gravest
  if (worst !== page.shown) { page.shown = worst; page.onLink(worst); }  // said on a change only
}

/**
 * One socket on `route` that opens again by itself after each close until the caller's own `close()`.
 * @param {string} route relative to the page
 * @param {function(MessageEvent): void} onMessage each frame, of whichever socket is current
 * @param {{onOpen?: function(): void, onClose?: function(): void}} hooks each open and each close
 * @returns {{isOpen: function(): boolean, send: function(*): void, close: function(): void}}
 */
function lasting(route, onMessage, { onOpen = () => {}, onClose = () => {} }) {
  const id = (count.sockets += 1);                                   // its number, for what the page says
  const held = { socket: null };                                     // the current socket
  const keeper = keepOpen(connect, (state) => told(id, state));      // the tries after a close
  function connect() {
    const socket = new WebSocket(socketUrl(route));                  // a new one at each try
    socket.binaryType = "arraybuffer";                               // bytes as they are (the state socket has none)
    socket.onmessage = onMessage;                                    // its frames, as the first one's
    socket.onopen = () => { keeper.opened(); onOpen(); };            // the waits reset after a good open
    socket.onclose = () => { keeper.closed(); onClose(); };          // the next try, unless the caller closed it
    held.socket = socket;                                            // sends go to it from now on
  }
  connect();                                                         // the first try, at once
  return {
    isOpen: () => held.socket.readyState === WebSocket.OPEN,         // sends are dropped otherwise
    send: (data) => held.socket.send(data),                          // to the current socket
    close: () => { keeper.close(); told(id, ""); held.socket.close(); },  // a page that leaves: never again
  };
}

/**
 * Hear what the page says while any of its sockets cannot reach the backend: "", "reconnecting" (from 2 s after the
 * close that began it) or "stopped" (from 30 s), at each change; the page's one listener.
 * @param {function(string): void} listener called with the new state
 */
export function onPageLink(listener) {
  page.onLink = listener;                                            // replaces the one before
}

/**
 * Open the state socket: the backend pushes the whole state at once and at every change, on each open again.
 * @param {function(object): void} onState called with each pushed state (`model/state.State`)
 * @param {function(): void} [onClose] called at each close (it opens again by itself; `onPageLink` says it)
 * @returns {function(): void} closes the socket
 */
export function openState(onState, onClose = () => {}) {
  const socket = lasting("state", (event) => {                       // a text frame: {type, state, n}
    const frame = JSON.parse(event.data);                            // always JSON on this socket
    if (frame.type !== "state") return;                              // the only frame there is
    trees.drawn = frame.n || 0;                                      // as this one is, in this same turn
    onState(frame.state);
  }, { onClose });                                                   // one per page
  return () => socket.close();                                       // for a page that leaves
}

/**
 * Open the terminal socket: binary frames carry the pty's bytes both ways; text frames carry the size and
 * the three reports one way and `reset`, `owner`, `size` the other. A text frame never reaches the pty.
 * @param {{onOutput: function(Uint8Array): void, onFrame: function(object): void, onClose?: function(): void,
 *   onOpen?: function(): void}} handlers each frame, each close and each open
 * @returns {{sendBytes: function(Uint8Array): void, report: function(object): void, close: function(): void}}
 *   `sendBytes` sends the widget's bytes; `report` sends one text frame (`{type: "resize", cols, rows}`,
 *   `{type: "input"|"visible"|"on_screen", value}`); both are dropped while the socket is not open
 */
export function openTerminal({ onOutput, onFrame, onClose = () => {} }) {
  const { onOpen } = arguments[0];                                   // each open too (the parameters stay as frozen)
  const socket = lasting(scoped("term"), (event) => {                        // from the backend
    if (typeof event.data === "string") onFrame(JSON.parse(event.data));  // reset, owner, size
    else onOutput(new Uint8Array(event.data));                       // the pty's output
  }, { onClose, onOpen });                                           // one per page
  return {
    sendBytes: (bytes) => { if (socket.isOpen()) socket.send(bytes); },  // a binary frame: towards the pty
    report: (frame) => { if (socket.isOpen()) socket.send(JSON.stringify(frame)); },  // a text frame: never the pty
    close: () => socket.close(),                                     // for a page that leaves
  };
}

/**
 * Open the shell socket: as the terminal's, for the drawer's widget. Binary frames carry the shown
 * shell's bytes both ways; the page's text frames are `{type: "resize", cols, rows}`, `{type: "input", value}` and
 * `{type: "ack", n}`, the backend's `reset`, `owner`, `size` and `tail`. A text frame never reaches a shell.
 * @param {{onOutput: function(Uint8Array): void, onFrame: function(object): void, onClose?: function(): void,
 *   onOpen?: function(): void}} handlers each frame, each close and each open
 * @returns {{sendBytes: function(Uint8Array): void, report: function(object): void, close: function(): void}} as
 *   `openTerminal`'s
 */
export function openShell({ onOutput, onFrame, onClose = () => {} }) {
  const { onOpen } = arguments[0];                                   // each open too (the parameters stay as frozen)
  return shellSocket("shell", { onOutput, onFrame, onClose, onOpen });  // the first place's: no place named
}

/**
 * Open the shell socket of one place of the drawer: `openShell`'s socket for the place `slot` (0 or 1; the backend
 * refuses any other), for the widget of that place. Its frames are that place's own: its reset, its tail, its owner
 * and its size; its binary frames reach the shell of that place only.
 * @param {number} slot the place, 0 or 1
 * @param {{onOutput: function(Uint8Array): void, onFrame: function(object): void, onClose?: function(): void,
 *   onOpen?: function(): void}} handlers each frame, each close and each open
 * @returns {{sendBytes: function(Uint8Array): void, report: function(object): void, close: function(): void}} as
 *   `openShell`'s
 */
export function openShellSlot(slot, { onOutput, onFrame, onClose = () => {} }) {
  const { onOpen } = arguments[1];                                   // each open too (the parameters stay as frozen)
  return shellSocket(`shell?slot=${Number(slot)}`, { onOutput, onFrame, onClose, onOpen });  // the place in the query
}

/**
 * Open the Shell tab's socket: `openShell`'s frames, for the tab's one widget, whose shell is the tab's own (one a
 * session, never one of the drawer's). Its address names no place: the backend refuses one.
 * @param {{onOutput: function(Uint8Array): void, onFrame: function(object): void, onClose?: function(): void,
 *   onOpen?: function(): void}} handlers each frame, each close and each open
 * @returns {{sendBytes: function(Uint8Array): void, report: function(object): void, close: function(): void}} as
 *   `openShell`'s
 */
export function openShellTab({ onOutput, onFrame, onClose = () => {} }) {
  const { onOpen } = arguments[0];                                   // each open too (the parameters stay as frozen)
  return shellSocket("shell-tab", { onOutput, onFrame, onClose, onOpen });  // the tab's route
}

/**
 * One shell socket on `route`, with the handlers and the calls `openShell` documents.
 * @param {string} route `shell`, `shell?slot=<n>` or `shell-tab`
 * @param {{onOutput: function(Uint8Array): void, onFrame: function(object): void, onClose: function(): void,
 *   onOpen?: function(): void}} handlers
 * @returns {{sendBytes: function(Uint8Array): void, report: function(object): void, close: function(): void}}
 */
function shellSocket(route, { onOutput, onFrame, onClose, onOpen }) {
  const socket = lasting(route, (event) => {                         // from the backend
    if (typeof event.data === "string") onFrame(JSON.parse(event.data));  // reset, owner, size, tail
    else onOutput(new Uint8Array(event.data));                       // the shell's output
  }, { onClose, onOpen });                                           // one per page and place
  return {
    sendBytes: (bytes) => { if (socket.isOpen()) socket.send(bytes); },  // a binary frame: towards the shell
    report: (frame) => { if (socket.isOpen()) socket.send(JSON.stringify(frame)); },  // a text frame: never a shell
    close: () => socket.close(),                                     // for a page that leaves
  };
}
