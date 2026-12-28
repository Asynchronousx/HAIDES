// What the stage shows, line by line: the real window at each step, taken while the app did exactly that. A step:
//   show  its picture; `own` a second window over it, null: gone
//   say   what is seen, under the window
//   at    where a person presses, in hundredths of the window, and `ask` what they do there, `side` where these words stand so that they cover nothing
//         that is read (right of it, if it does not say); `key`: with the return key, so no pointer goes there
//   to    dragged from `at` to there: `row` what is lifted (left, top, width, height), `zone` where letting go counts (left, top, right, bottom), `held` the window then
//   near  the part that a phone shows: from where, and how near (twice, if it does not say)
// `free` is a line where every place can be pressed at any time: its picture is named by what was chosen last in each of the rows.
"use strict";
const STEPS = {
  alone: [
    { show: "live-claude", say: "One session, and the list beside it.", at: [97.2, 8], ask: "Click the corners", side: "left", near: [100, 0, 1.3] },
    { show: "use-own-3", say: "One session, the whole window.", at: [91.6, 2.5], ask: "Click them again", side: "under", near: [100, 0, 1.3] },
    { show: "live-claude", say: "And the list is back.", near: [0, 0, 1.4] },
  ],
  models: [
    { show: "models-1", say: "Pick a CLI, say what to do.", at: [62.5, 43.6], ask: "Click the model", side: "under", near: [100, 38] },
    { show: "models-2", say: "Open weights or closed: what that CLI offers.", near: [100, 38] },
  ],
  yours: [
    { show: "yours-haides-retro", say: "Four palettes.", at: [65, 31.2], near: [70, 22, 1.6] },
    { show: "yours-haides-light-retro", say: "Dark or light.", at: [65, 35.5], near: [70, 22, 1.6] },
    { show: "yours-dark-retro", say: "Two sorts of icons.", at: [81.9, 44.7], near: [70, 22, 1.6] },
    { show: "yours-dark-minimal", say: "Retro, or minimal.", at: [65, 26.9], near: [70, 22, 1.6] },
    { show: "yours-haides-minimal", say: "Or a palette of your own.", near: [70, 22, 1.6] },
  ],
  needs: [
    { show: "needs-1", say: "All at work.", near: [0, 0] },
    { show: "needs-2", say: "One has a question.", at: [19, 18], ask: "Click to open it", near: [0, 0] },
    { show: "needs-3", say: "Its question, in its own terminal.", at: [39, 91.2], ask: "Press Enter for yes", side: "left", key: true, near: [52, 100] },
    { show: "needs-4", say: "And it goes on.", near: [0, 0] },
  ],
  account: [
    { show: "account-1", say: "Your personal account.", at: [74, 14.6], ask: "Click the account", side: "under", near: [100, 0, 1.5] },
    { show: "account-2", say: "Each with its own login.", at: [70, 31], ask: "Click «work»", near: [100, 0, 1.5] },
    { show: "account-3", say: "It moves over.", near: [50, 90, 1.5] },
    { show: "account-4", say: "The same conversation, on the other account.", near: [100, 0, 1.5] },
  ],
  list: [
    { show: "list-1", say: "Nine sessions, six CLIs.", at: [15.4, 6.8], ask: "Click to show the CLIs", near: [0, 0, 1.7] },
    { show: "list-2", say: "Show one CLI or all, or sort by it.", at: [19.9, 10.7], ask: "Click to sort by CLI", near: [0, 0, 1.7] },
    { show: "list-3", say: "One branch per CLI.", at: [13, 39], ask: "Click to fold Codex", near: [0, 12] },
    { show: "list-4", say: "Folded, it can wait.", at: [10.7, 33.2], ask: "Drag it onto the one above", to: [10.7, 27], row: [1.4, 30.2, 23.4, 6], zone: [0, 22.5, 26, 30], held: "list-5", near: [0, 12] },
    { show: "list-6", say: "A group of your own.", near: [0, 12] },
  ],
  own: [
    { show: "live-claude", say: "Each session has its row.", at: [12.9, 23.9], ask: "Drag it out of the list", to: [58, 34], row: [1.85, 20.1, 27.55, 7.6], zone: [31, -20, 130, 130], held: "use-own-1", near: [0, 12, 1.7] },
    { show: "use-own-2", own: "use-own-window", say: "Now it has a window of its own.", near: [0, 12, 1.7] },
  ],
  agent: [
    { show: "agent-1", say: "Any session can lead.", at: [92.5, 7.8], ask: "Click the hound", side: "left", near: [100, 0] },
    { show: "agent-2", say: "Say what you want done.", at: [91.4, 88.6], ask: "Press Enter to send it", side: "over", key: true, near: [100, 100] },
    { show: "agent-3", say: "It asks you first.", at: [95.4, 13.5], ask: "Click to allow it", side: "over", near: [100, 0] },
    { show: "agent-4", say: "It starts two more CLIs.", near: [0, 8] },
    { show: "agent-5", say: "Codex fixes.", near: [80, 12] },
    { show: "agent-6", say: "OpenCode writes the test.", near: [80, 12] },
    { show: "agent-7", say: "It reads both answers.", near: [70, 78] },
    { show: "agent-8", say: "And puts them in a group.", near: [0, 8] },
  ],
  bring: [
    { show: "bring-1", say: "Five run in other terminals.", at: [83.5, 65.1], ask: "Click to open it here", side: "over", near: [86, 60] },
    { show: "bring-2", say: "HAIDES says where it runs now.", at: [65, 65.4], ask: "Click to bring it here", side: "under", near: [62, 72] },
    { show: "bring-3", say: "It moves over, the same conversation.", near: [62, 62] },
  ],
  close: [
    { show: "close-1", say: "Five are at work.", at: [18.5, 7.2], ask: "Click to close HAIDES", near: [0, 0, 1.4] },
    { show: "close-2", say: "They go on working.", at: [44.9, 92.7], ask: "Click to open it again", side: "over", near: [45, 100, 1.4] },
    { show: "close-3", say: "All still here.", near: [0, 8, 1.7] },
  ],
};
/** The line that is free to press: its two rows of choices, where each stands (left, top, width, height; `low` in a light palette, whose panel has one line more). */
const FREE = {
  yours: {
    near: [70, 22, 1.6], begin: ["haides", "retro"], ask: "Click any palette, any icons.",
    rows: [
      { haides: [42.1, 24.7, 45.8, 4.3], "haides-light": [42.1, 29, 45.8, 4.3], dark: [42.1, 33.3, 45.8, 4.3], light: [42.1, 37.6, 45.8, 4.3] },
      { retro: [66.8, 42.7, 9.1, 3.9], minimal: [76.8, 42.7, 10.3, 3.9] },
    ],
    low: (one) => (one.endsWith("light") ? 5.9 : 0), said: ([palette, icons]) => `${palette}, ${icons} icons.`,
  },
};
