# The site's film and its pictures

The site has four pages: `site/index.html`, `site/calm.html`, `site/privacy.html` and `site/tour.html`, with one style
sheet. The last one is an address of 0.1.0: it leads to the film on the front page at once. What a visitor reads calls
the film the tour.

This document lives outside `site/` on purpose: GitHub Pages publishes that folder whole.

## The film

One film, a copy of a film build in two encodings, on a screen of its own on the front page (`#tour`):

| files | poster | what names its length |
|---|---|---|
| `site/media/haides.webm`, `site/media/haides.mp4` | `site/media2/film.jpg` | the `max` of its seek bar (`#seek`), the headline over it, the link to it under the first window, the link in `site/tour.html`, and the README's link |

`site/film.js` plays it. It starts by itself, silent, once more than half of it is in view, and nothing of it but its
poster is fetched before; its sound comes when it is asked for and fades as the film leaves the view; pause, back to
the beginning, position and whole screen are its own small controls. Where the system asks for less motion it stands
still with its play button in sight, and without the script the browser's own controls are there.

To swap it, from the repository's root, with `FILM` the folder of the new build:

    cp "$FILM/haides.webm" "$FILM/haides.mp4" site/media/    # the film, in both encodings
    cp "$FILM/film.jpg" site/media2/                         # a picture of it, 1920 × 1080, from its own frames

Then read its length with the tests' own reader (the `mvhd` box, no player needed) and write it in the places of the
table, rounded to the second:

    .venv/bin/python -c "from pathlib import Path; from tests.unit.test_site import film_seconds; \
      print(film_seconds(Path('site/media/haides.mp4')))"

## The first steps

«Easy from the first click» (`#start`) is a recording of the app in 22 seconds, without sound, and beside it four steps:
`site/media2/start.webm` and `site/media2/start.mp4`, with the poster `site/media2/start.webp`. The README's first
animation of «Get started» shows the same recording. `site/start.js` plays it while it is in view and lights the step
that it shows; a press on a step goes there. Each step says in the page at which second the recording comes to it
(`data-from`), and which part of the window a phone shows then (`data-near`: from where, in hundredths, and how near).
When the recording is taken again, read both again on the new one.

## The window that plays, and that can be tried

The first screen and «How many sessions do you have open?» (`#get`) show the app's window step by step, a picture a
step, each taken while the app did exactly that. Nothing on the page draws the app, and nothing of the app runs in it.
Beside the first window stands a terminal of each CLI: a press on one opens its session in the window. The one
that is open is a card pushed into the window's side. The question has
five answers, and an answer has one to three lines, each played in the window or tried by hand.

| script | what it holds |
|---|---|
| `site/plays.js` | the first screen: what happens in the session of each CLI while nobody presses anything |
| `site/live.js` | the first screen: the sessions beside the window, which of them asks, how long it waits for a press, and what a press opens |
| `site/steps.js` | the answers: the steps of each line, their words, and where a person presses |
| `site/stage.js` | the answers: which one is open; it plays a line by itself, or it waits for the visitor, never both |
| `site/guard.js` | the hound on the upper edge of both windows: where he looks, whose eyes are orange, what a press does |
| `site/hand.js` | the pointer that shows what a person does |
| `site/fog.js` | the fog of the page, on the bar too, and its switch: on at every visit, «off» for this visit alone |
| `site/hound.js` | the hound between the words of «Download HAIDES», and the two fires |

`site/mist.js`, `site/dog.js` and `site/gate.js` are the app's own `ade/web/js/start_mist.js`,
`ade/web/js/start_dog.js` and `ade/web/js/start_gate.js`, copied whole.

A place to press is written in hundredths of the picture (`at`, `to`). So when the look of the app changes, every
picture is taken again, all in one go, and each place is read again on the new ones. When one of the three borrowed
modules changes, copy it again.

## The pictures

Each one is the app's own window, captured at two or three pixels a point over recorded sessions and made-up projects.
What stands in a terminal is that CLI's own screen, recorded on its own and laid where the terminal is. The pictures
are made last, after the last change to the look.

- `site/media3/`: the steps, 1760 × 990, named by the scripts above. `near-…` are the first screen's on a phone, cut
  nearer; `use-own-frame.webp` and `use-own-window.webp` are what the pointer carries, and the window it becomes.
- `site/media4/term-….webp`, 500 × 300: the six terminals beside the first window, each cut out of the picture
  `site/media3/live-….webp` of its CLI, from 570, 118 to 1070, 418. They are cut again when those are taken again.
- `site/media4/day-one-today.webp`: the first build of 13 November 2026 beside 1.0, with the same sessions.
- `site/media2/first.webp`: the README's first animation, the six CLIs that walk into one window, a scene of the film.
- `site/media2/loop.webp` and `site/media2/lead.webp`: the two animations of «Get started» in the README, one for its
  first three steps, from the start of the app to the answered question, and one for its fourth.
- `site/media2/card-….webp`, 1200 × 750 or 960 × 600, and `site/media2/yours.webp`: the nine pictures of the README's
  «What you get», each described in the words of the page's line about the same thing.
- `…-still.webp`: the picture that stands in the place of an animation where the system asks for less motion.

The README's pictures are one set for GitHub's light and dark theme. What only the README shows (the wordmark, the row
of signs, the three download buttons, the signs of its table) is in `.github/assets/`, drawn with its words as
outlines. The hound there, `hound-light.svg` and `hound-dark.svg`, is the app's own drawing (`ade/web/js/start_dog.js`)
in the colours of `haides-light` and `haides`, twelve seconds that begin again, still where the system asks for less
motion; `sign-hound.svg` is the app's sign of a session that leads (`ade/web/js/cerberus_cells.js`). The guide's
pictures are made by `tests/shots/guide_images.py` over the tests' fake app.

## Then

    .venv/bin/python -m pytest -q tests/unit/test_site.py tests/unit/test_docs_links.py

`test_the_films_length_stands_in_one_place` fails while the seek bar ends elsewhere than the film, and
`test_every_length_that_is_named_is_the_film_s` while a headline or a link says another length;
`test_each_step_has_its_picture_and_its_place` while a step names a picture that is not there, or a picture is there
that no step names; `test_the_readme_shows_the_sites_features_and_says_the_same_of_their_pictures` while the README and
the page say different things of the same picture; `test_the_site_stays_within_its_size_budget` above 12 MB a file or 40 MB for the
site; `test_the_first_steps_follow_the_recording` while a step begins after the recording's end. Look at the pages once,
served from `site/` on a loopback port, at a wide and a phone-sized window.
