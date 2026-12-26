// Cerberus as thin lines, for who chose «minimal» in Settings (js/lead_sign): the same three heads side by side as in
// cells (js/cerberus_cells), in one ink, as `js/lines` draws him: the middle one from the front, his ears up, his muzzle
// short and blunt with a nose; the outer two from the side, half behind him, each a long snout. What makes him a dog is
// the snouts: without them three pairs of ears are three cats. His grid is 27 × 16, as wide as the box that lead.css
// gives him; no two lines run closer than 3 units, or they would be one where a line is two pixels thick (zoom 140).
// His eyes are the tone `eye`: the words' colour, and red where a session leads (lead.css).
const eye = (x, y) => ["path", { d: `M${x} ${y}v1`, tone: "eye" }];  // a short stroke, as the robot's

export const CERBERUS_LINES = {
  grid: [27, 16],
  parts: [
    ["path", { d: "M8.5 1L11.5 4H15.5L18.5 1V8L16.5 11V13L14.5 15H12.5L10.5 13V11L8.5 8Z" }],  // the middle head
    ["path", { d: "M13.5 11.5V11.5" }],                              // his nose
    ["path", { d: "M6.5 4L4.5 2V6L.5 9V12H4.5L8.5 15" }],            // the left one: an ear, the brow, the snout, the throat
    ["path", { d: "M20.5 4L22.5 2V6L26.5 9V12H22.5L18.5 15" }],      // the right one, the same
    eye(11.5, 7), eye(15.5, 7), eye(4.5, 8.5), eye(22.5, 8.5),
  ],
};
