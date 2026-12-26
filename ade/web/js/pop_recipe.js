// The notice's sound as data: one soft, dark wooden tap («Wood soft, dark»), the same for every notice. A tap on E4 with
// two quieter, faster-dying partials above it and a short knock of low noise under the strike. It passes through a
// gentle low-pass, so that nothing sharp is left, and is levelled by its `gain`; the page plays it `trimDb` under that.
// `js/notice_sound` builds the Web Audio graph from these numbers: every number of the
// sound is here and nowhere else. Times are in milliseconds, gains are linear, `hz` is a frequency; a low-pass `q` is
// in dB, as the Web Audio API reads it for that type of filter (−3.0103 dB gives the flat Butterworth response). An
// envelope rises over `attack` along a raised cosine, decays with the time constant `decay`, and fades to exactly zero
// over its last `release`.
export const POP = {
  trimDb: -6,                                                        // the level played, under the levelled tap
  curveRate: 2000,                                                   // envelope points per second
  ms: 520,                                                           // its length
  gain: 0.22261,                                                     // the output gain that levels it
  lowpass: [{ hz: 1200, q: -3.0103 }],                               // the whole tap through this, in series
  tones: [                                                           // sine partials: the bar's modes
    { hz: 329.63, at: 0, peak: 1, attack: 6, decay: 150, length: 500, release: 80 },  // the home note
    { hz: 847.1491, at: 0, peak: 0.08, attack: 6, decay: 45, length: 500, release: 80 },  // its second mode
    { hz: 1318.52, at: 0, peak: 0.05, attack: 6, decay: 30, length: 500, release: 80 },  // its third mode
  ],
  noises: [                                                          // the knock: seeded noise through a low-pass
    { at: 0, seed: 31, hz: 600, q: -3.0103, peak: 0.32, attack: 5, decay: 10, length: 45, release: 15 },  // the tap's
  ],
};
