'use strict';
/**
 * A window that the third host takes for covered. Chromium follows there which windows stand behind others, and draws
 * no page in one that nobody can see. It may be wrong about it: on Windows 11 the first window after an install stood
 * empty for a minute, once in 14 starts (26 December 2026), with its ground and its three buttons, until it was made
 * larger. So Chromium is told not to follow them, as VS Code tells it
 * (https://github.com/microsoft/vscode/blob/main/src/mainImpl.ts), and a covered window is drawn as on the first host.
 */
const FEATURE = 'CalculateNativeWinOcclusion';                               // its name there, on unless it is turned off
const SWITCH = 'disable-features';                                           // all that is off, with commas between

/** @param {object} commandLine Electron's `app.commandLine`, before the app is ready: Chromium reads it then */
function drawsCovered(commandLine) {
  const off = commandLine.getSwitchValue(SWITCH);                            // what this start was given
  commandLine.appendSwitch(SWITCH, off ? `${off},${FEATURE}` : FEATURE);     // kept, and this one
}

module.exports = { drawsCovered };                                           // called by main.js
