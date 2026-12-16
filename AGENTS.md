# Working on sentier-diagnostics

## The page frame is shared

The page of its own (`page.write()`) wears the frame of every Sentier site. Its files are
copies from sentier-dev/sentier-bafu, the frame's source: `site/style.css`, its font and
the font's licence in `site/assets/`, and the other files `site/shared.json` lists with
their checksums.

The copy that #61 took is the one exception to the rule below. Its commit, 3a58729, is on
the branch `eaternity/integration` of the fork mklarmann/sentier-bafu, not yet on
sentier-dev/sentier-bafu's main. Issue #66 takes the frame again from there.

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
- The page of its own is light only (`color-scheme: light`). No style sheet here follows
  a dark setting of the reader's system, and `tests/test_frame.py` fails on one.
  `diagnostics.css` keeps its colours for a dark host page (`data-sd-scheme="dark"`),
  which the script sets from the host's own colours: keep them.

Why the frame is as it is: `site/README.md` in sentier-bafu, under that heading.

## Agent skills

### Issue tracker

Issues live in GitHub Issues for `sentier-dev/sentier-diagnostics`, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels, each named after its role: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
