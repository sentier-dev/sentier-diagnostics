# Working on sentier-diagnostics

## The page frame is shared

The page of its own (`page.write()`) wears the frame of every Sentier site. Its files are
copies from sentier-dev/sentier-bafu, the frame's source: `site/style.css`, its font and
the font's licence in `site/assets/`, and the other files `site/shared.json` lists with
their checksums.

- The copies stay as they were taken; never edit them here. A change to the frame is a
  pull request to sentier-dev/sentier-bafu. Once it is merged, take its commit here in a
  pull request of its own: `python3 scripts/shared_files.py take ../sentier-bafu --commit COMMIT`.
  `python3 scripts/shared_files.py check` runs in CI and fails on an edited copy.
- `diagnostics.css` is a component a site holds in its own page. It is scoped to
  `.sentier-diagnostics`, and its `--sd-*` tokens take the host's tokens (`--ink`,
  `--index`, `--fail` ...). The page of its own gets them from the shared `style.css`,
  which `write()` puts beside `index.html`.
- `standalone.css` holds the layout of the page of its own and nothing else: its colours,
  tokens, font and ground all come from the frame.
- The page is light only: every style here is light, with `color-scheme: light`.
  `tests/test_frame.py` fails on a style that follows a dark setting of the reader's
  system.

Why the frame is as it is: `site/README.md` in sentier-bafu, under that heading.
