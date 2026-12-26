'use strict';
/**
 * The application's menu, set once Electron is ready. On the first and the third host there is none: every key reaches
 * the page and, through it, the terminal. On the second host the menu is how the system gives an application its keys:
 * with no Edit entries Command with C, V, X or A does nothing in any of its fields, and Hide, Minimise, Close and Quit
 * are looked for there. So are «Settings…» with Command and the comma, a new one with Command and N, and the Help menu:
 * these three entries are the app's own, and each asks the page for what the page's own key does (`main.js`, `chosen`).
 * Every other entry is a role: its words, its key and what it does are Electron's and the system's.
 *
 * Left out on purpose: the roles that zoom or load the page again (the main key with `+`, `-` and `0` is the page's own,
 * by the key map) and the developer's tools. The full screen stands in the Window menu: there is no View menu, having
 * nothing else to hold.
 */
const { MACOS } = require('./host');                                         // the second host's name

const LINE = { type: 'separator' };                                          // between two groups
const NEW = 'new', SETTINGS = 'settings', HELP = 'help';                     // what the app's own entries ask for

/**
 * The menu's entries, left to right.
 * @param {string} name the product's name: the first menu's, and the help's
 * @param {function(string): void} press told `new`, `settings` or `help` when one of the app's own entries is chosen
 * @returns {object[]} what `Menu.buildFromTemplate` takes
 */
function entries(name, press) {
  const own = (label, word, key) => ({ label, ...(key ? { accelerator: key } : {}), click: () => press(word) });
  return [
    { label: name, submenu: [{ role: 'about' }, LINE, own('Settings…', SETTINGS, 'Command+,'), LINE,  // as the system
      { role: 'services' }, LINE, { role: 'hide' }, { role: 'hideOthers' }, { role: 'unhide' }, LINE,  // orders its own
      { role: 'quit' }] },
    { label: 'File', submenu: [own('New Session…', NEW, 'Command+N'), LINE, { role: 'close' }] },  // then in the dock
    { role: 'editMenu', submenu: [{ role: 'undo' }, { role: 'redo' }, LINE,  // what a field and the terminal live on
      { role: 'cut' }, { role: 'copy' }, { role: 'paste' }, { role: 'selectAll' }] },
    { role: 'window', submenu: [{ role: 'minimize' }, { role: 'zoom' }, { role: 'togglefullscreen' }, LINE,
      { role: 'front' }] },
    { role: 'help', submenu: [own(`${name} Help`, HELP)] },                  // the system adds its search to it
  ];
}

/**
 * Set the application's menu, or none.
 * @param {{buildFromTemplate: function(object[]): object, setApplicationMenu: function(?object): void}} Menu Electron's
 * @param {string} host the host (`host.js`); none: the first
 * @param {string} name the product's name
 * @param {function(string): void} press as `entries`'
 */
function install(Menu, host, name, press) {
  Menu.setApplicationMenu(host === MACOS ? Menu.buildFromTemplate(entries(name, press)) : null);  // the menu, or every
}                                                                            // key to the page

module.exports = { HELP, NEW, SETTINGS, entries, install };                  // read by main.js and the checks
