// What is done in the window of the first screen while a session is open: one thing for each CLI, so that chance, which says who asks next, says
// what is seen next too. Every picture is the real window, taken while the app did exactly that; each play ends as it began. A step:
//   say    the word under the window
//   at     where the pointer goes and presses, in hundredths of the window; `of: "own"`: of the second window
//   to     and where it drags what it holds, `held` the window meanwhile, `carries` the app's own small frame
//   show   the window then (`slow`: as softly as a dawn); `own` a second window, null: gone; `gone` HAIDES closed; `wait` how long it stands, ms
const PLAYS = {
  claude: [
    { say: "Drag a session out.", at: [12.9, 23.9], to: [58, 34], held: "use-own-1", carries: "use-own-frame", show: "use-own-2", own: "use-own-window", wait: 2600 },
    { say: "One click, and it is back.", at: [90.1, 4.5], of: "own", own: null, show: "live-claude", wait: 900 },
  ],
  codex: [
    { say: "Settings.", at: [94.1, 2.4], show: "use-palette-1", wait: 1100 },
    { say: "Four palettes, or your own.", at: [65, 22], show: "use-palette-2", wait: 1100 },
    { at: [65, 31.2], show: "use-palette-3", slow: true, wait: 3000 },
    { say: "And back.", at: [65, 26.9], show: "use-palette-2", slow: true, wait: 1500 },
    { at: [94.1, 2.4], show: "live-codex", wait: 600 },
  ],
  opencode: [
    { say: "Settings.", at: [94.1, 2.4], show: "use-look-1", wait: 1100 },
    { say: "Minimal icons.", at: [81.9, 27.4], show: "use-look-2", wait: 2400 },
    { say: "Or retro ones.", at: [71.4, 27.4], show: "use-look-1", wait: 1100 },
    { at: [94.1, 2.4], show: "live-opencode", wait: 600 },
  ],
  agy: [
    { say: "Close HAIDES. The work goes on.", at: [98.2, 2.1], gone: true, wait: 2600 },
    { say: "Open it again.", show: "use-close-1", wait: 1100 },
    { say: "All still here.", show: "use-close-2", wait: 1900 },
    { at: [50, 75.3], show: "live-agy", wait: 600 },
  ],
  pi: [
    { say: "Drag one onto another.", at: [12.9, 23.9], to: [12.9, 16.3], held: "use-group-1", show: "use-group-2", wait: 1500 },
    { say: "A group.", show: "use-group-3", wait: 1900 },
    { say: "Fold it away.", at: [15.6, 14.6], show: "use-group-4", wait: 1900 },
    { say: "Or ungroup them.", at: [15.6, 14.6], show: "use-group-3", wait: 900 },
    { show: "live-pi", wait: 700 },
  ],
  dcode: [
    { say: "One list.", at: [18.6, 8.2], show: "use-by-1", wait: 1100 },
    { say: "Sorted by CLI.", at: [23.9, 12.8], show: "use-by-2", wait: 2600 },
    { say: "One list again.", at: [23.9, 12.8], show: "use-by-1", wait: 900 },
    { at: [18.6, 8.2], show: "live-dcode", wait: 600 },
  ],
};
