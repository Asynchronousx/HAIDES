/*
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// The signs of the page as thin lines, for who chose «minimal» in Settings (the setting `style`): one drawing for each
// name of `js/signs`, in one hand. Those of Lucide 1.88.0 (lucide.dev), under the licences above, carried whole (ISC;
// MIT for the icons derived from Feather), are copied element by element and attribute by attribute from its
// `icons/<name>.svg`. The app's own stand after them, on the same grid of 24: what Lucide has no sign for, and what it
// draws otherwise than the family in cells does, so that a sign shows the same thing both ways. How thick a line is and
// where it falls on the screen's pixels, `js/lines` and `js/cells` say for all of them alike.
const LUCIDE = {                                                     // name → its elements, as Lucide draws them
  "git-branch": [                                                     // the Files head's opener of the worktrees
    ["path", { d: "M15 6a9 9 0 0 0-9 9V3" }],
    ["circle", { cx: 18, cy: 6, r: 3 }],
    ["circle", { cx: 6, cy: 18, r: 3 }],
  ],
  folders: [                                                          // that opener where there is no branch
    ["path", { d: "M20 5a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h2.5a1.5 1.5 "
      + "0 0 1 1.2.6l.6.8a1.5 1.5 0 0 0 1.2.6z" }],
    ["path", { d: "M3 8.268a2 2 0 0 0-1 1.738V19a2 2 0 0 0 2 2h11a2 2 0 0 0 1.732-1" }],
  ],
  plus: [                                                             // a new session; the drawer's second shell
    ["path", { d: "M5 12h14" }],
    ["path", { d: "M12 5v14" }],
  ],
  minus: [                                                            // one step less, in Settings
    ["path", { d: "M5 12h14" }],
  ],
  pencil: [                                                           // the list's edit mode
    ["path", { d: "M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 "
      + "4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" }],
    ["path", { d: "m15 5 4 4" }],
  ],
  "rotate-ccw-clock": [                                               // the history of hidden sessions
    ["path", { d: "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" }],
    ["path", { d: "M3 3v5h5" }],
    ["path", { d: "M12 7v5l4 2" }],
  ],
  search: [                                                           // the filter of the sessions
    ["path", { d: "m21 21-4.34-4.34" }],
    ["circle", { cx: 11, cy: 11, r: 8 }],
  ],
  activity: [                                                         // the filter's line «Working»
    ["path", { d: "M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 "
      + "8.36A2 2 0 0 1 4.49 12H2" }],
  ],
  "chevron-left": [                                                   // hides the left bar
    ["path", { d: "m15 18-6-6 6-6" }],
  ],
  "chevron-right": [                                                  // a folded folder or group
    ["path", { d: "m9 18 6-6-6-6" }],
  ],
  "chevron-down": [                                                   // an open folder or group; hides the key menu
    ["path", { d: "m6 9 6 6 6-6" }],
  ],
  "chevron-up": [                                                     // keeps the key menu shown
    ["path", { d: "m18 15-6-6-6 6" }],
  ],
  "circle-question-mark": [                                         // help
    ["circle", { cx: 12, cy: 12, r: 10 }],
    ["path", { d: "M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5" }],
    ["path", { d: "M12 17h.01" }],
  ],
  "square-terminal": [                                                // the shell
    ["path", { d: "m7 11 2-2-2-2" }],
    ["path", { d: "M11 13h4" }],
    ["rect", { width: 18, height: 18, x: 3, y: 3, rx: 2, ry: 2 }],
  ],
  "sliders-horizontal": [                                             // settings
    ["path", { d: "M10 5H3" }],
    ["path", { d: "M12 19H3" }],
    ["path", { d: "M14 3v4" }],
    ["path", { d: "M16 17v4" }],
    ["path", { d: "M21 12h-9" }],
    ["path", { d: "M21 19h-5" }],
    ["path", { d: "M21 5h-7" }],
    ["path", { d: "M8 10v4" }],
    ["path", { d: "M8 12H3" }],
  ],
  user: [                                                             // the account (the top bar)
    ["path", { d: "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" }],
    ["circle", { cx: 12, cy: 7, r: 4 }],
  ],
  folder: [                                                           // a folded folder
    ["path", { d: "M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 "
      + "7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" }],
  ],
  "folder-open": [                                                    // an open folder; a folder to choose
    ["path", { d: "m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 "
      + "1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 "
      + "1.67.9H18a2 2 0 0 1 2 2v2" }],
  ],
  x: [                                                                // a close
    ["path", { d: "M18 6 6 18" }],
    ["path", { d: "m6 6 12 12" }],
  ],
  copy: [                                                             // the open file's text to the clipboard
    ["rect", { width: 14, height: 14, x: 8, y: 8, rx: 2, ry: 2 }],
    ["path", { d: "M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" }],
  ],
  check: [                                                            // the copy's answer: written
    ["path", { d: "M20 6 9 17l-5-5" }],
  ],
  pin: [                                                              // a session kept on top of the list
    ["path", { d: "M12 17v5" }],
    ["path", { d: "M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 "
      + "0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z" }],
  ],
  trash: [                                                            // hide, forget
    ["path", { d: "M10 11v6" }],
    ["path", { d: "M14 11v6" }],
    ["path", { d: "M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" }],
    ["path", { d: "M3 6h18" }],
    ["path", { d: "M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" }],
  ],
  "rotate-ccw": [                                                     // restore
    ["path", { d: "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" }],
    ["path", { d: "M3 3v5h5" }],
  ],
  "arrow-up-right": [                                                 // opens a page in the browser
    ["path", { d: "M7 7h10v10" }],
    ["path", { d: "M7 17 17 7" }],
  ],
  "app-window": [                                                     // a published page
    ["rect", { x: 2, y: 4, width: 20, height: 16, rx: 2 }],
    ["path", { d: "M14 4v4" }],
    ["path", { d: "M18 4v4" }],
    ["path", { d: "M2 8h20" }],
  ],
  "book-open": [                                                      // a Markdown file shown formatted
    ["path", { d: "M12 5v16" }],
    ["path", { d: "M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 "
      + "2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z" }],
  ],
  code: [                                                             // its text
    ["path", { d: "m16 18 6-6-6-6" }],
    ["path", { d: "m8 6-6 6 6 6" }],
  ],
  file: [                                                             // a file of no kind
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
  ],
  "file-code": [                                                      // code
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M10 12.5 8 15l2 2.5" }],
    ["path", { d: "m14 12.5 2 2.5-2 2.5" }],
  ],
  "file-text": [                                                      // text
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M10 9H8" }],
    ["path", { d: "M16 13H8" }],
    ["path", { d: "M16 17H8" }],
  ],
  "file-type": [                                                      // a PDF
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M11 18h2" }],
    ["path", { d: "M12 12v6" }],
    ["path", { d: "M9 13v-.5a.5.5 0 0 1 .5-.5h5a.5.5 0 0 1 .5.5v.5" }],
  ],
  "file-image": [                                                     // an image
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["circle", { cx: 10, cy: 12, r: 2 }],
    ["path", { d: "m20 17-1.296-1.296a2.41 2.41 0 0 0-3.408 0L9 22" }],
  ],
  "file-braces": [                                                    // data
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M10 12a1 1 0 0 0-1 1v1a1 1 0 0 1-1 1 1 1 0 0 1 1 1v1a1 1 0 0 0 1 1" }],
    ["path", { d: "M14 18a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1 1 1 0 0 1-1-1v-1a1 1 0 0 0-1-1" }],
  ],
  "file-spreadsheet": [                                               // a table
    ["path", { d: "M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 "
      + "2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M8 13h2" }],
    ["path", { d: "M14 13h2" }],
    ["path", { d: "M8 17h2" }],
    ["path", { d: "M14 17h2" }],
  ],
  "file-archive": [                                                   // an archive
    ["path", { d: "M13.659 22H18a2 2 0 0 0 2-2V8a2.4 2.4 0 0 0-.706-1.706l-3.588-3.588A2.4 2.4 0 0 "
      + "0 14 2H6a2 2 0 0 0-2 2v11.5" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M8 12v-1" }],
    ["path", { d: "M8 18v-2" }],
    ["path", { d: "M8 7V6" }],
    ["circle", { cx: 8, cy: 20, r: 2 }],
  ],
  "file-digit": [                                                     // a binary
    ["path", { d: "M4 12V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.706.706l3.588 3.588A2.4 2.4 0 0 1 20 "
      + "8v12a2 2 0 0 1-2 2" }],
    ["path", { d: "M14 2v5a1 1 0 0 0 1 1h5" }],
    ["path", { d: "M10 16h2v6" }],
    ["path", { d: "M10 22h4" }],
    ["rect", { x: 2, y: 16, width: 4, height: 6, rx: 2 }],
  ],
};
const OWN = {                                                        // the app's own
  clis: [                                                            // the row of the coding CLIs: a small robot
    ["path", { d: "M12 4.5V1.5" }],
    ["rect", { x: 3, y: 4.5, width: 18, height: 16.5, rx: 3 }],
    ["path", { d: "M8.25 11v3.5" }],
    ["path", { d: "M15.75 11v3.5" }],
  ],
  "by-cli": [                                                        // the list by CLI: a heading, its lines under it
    ["path", { d: "M3 4.5h12" }],
    ["path", { d: "M7.5 9.5H21" }],
    ["path", { d: "M7.5 14.5H21" }],
    ["path", { d: "M7.5 19.5H21" }],
  ],
  dots: [                                                            // what the head has no room for
    ["circle", { cx: 4.5, cy: 12, r: 1, tone: "full" }],
    ["circle", { cx: 12, cy: 12, r: 1, tone: "full" }],
    ["circle", { cx: 19.5, cy: 12, r: 1, tone: "full" }],
  ],
  "bar-hide": [                                                      // hides the left bar: to the post at its left
    ["path", { d: "M3 4.5v15" }],
    ["path", { d: "M21 12H7.5" }],
    ["path", { d: "m12 7.5-4.5 4.5 4.5 4.5" }],
  ],
  "panel-left-open": [                                               // brings the left bar back: away from it
    ["path", { d: "M3 4.5v15" }],
    ["path", { d: "M7.5 12H21" }],
    ["path", { d: "m16.5 7.5 4.5 4.5-4.5 4.5" }],
  ],
  "panel-right-open": [                                              // the file alone: away from the post at its right
    ["path", { d: "M21 4.5v15" }],
    ["path", { d: "M16.5 12H3" }],
    ["path", { d: "m7.5 7.5-4.5 4.5 4.5 4.5" }],
  ],
  "panel-right-close": [                                             // the session back beside the file: to it
    ["path", { d: "M21 4.5v15" }],
    ["path", { d: "M3 12h13.5" }],
    ["path", { d: "m12 7.5 4.5 4.5-4.5 4.5" }],
  ],
  "maximize-2": [                                                    // the session alone: four corners, outwards
    ["path", { d: "M8 3H3v5" }],
    ["path", { d: "M16 3h5v5" }],
    ["path", { d: "M21 16v5h-5" }],
    ["path", { d: "M8 21H3v-5" }],
  ],
  "minimize-2": [                                                    // back from it: the corners inwards
    ["path", { d: "M8 3v5H3" }],
    ["path", { d: "M16 3v5h5" }],
    ["path", { d: "M21 16h-5v5" }],
    ["path", { d: "M8 21v-5H3" }],
  ],
  "panel-top": [                                                     // a session in a window of its own: out of the box
    ["path", { d: "M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" }],
    ["path", { d: "M16 3h5v5" }],
    ["path", { d: "m21 3-9 9" }],
  ],
  "panel-left-close": [                                              // its way back: into the box
    ["path", { d: "M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" }],
    ["path", { d: "M12 7v5h5" }],
    ["path", { d: "m21 3-9 9" }],
  ],
};
const GRID = 24;                                                     // the side of the grid both are drawn on
export const LINE_SIGNS = Object.fromEntries(Object.entries({ ...LUCIDE, ...OWN })  // name → its drawing (js/lines)
  .map(([name, parts]) => [name, { grid: GRID, parts }]));
