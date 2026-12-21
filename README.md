# idwil-matcher

The IDWIL matcher, served by GitHub Pages at https://jakers19.github.io/idwil-matcher/.

Notion is the source of truth. This repo is only delivery, and `index.html` is a
build artifact: never edit it by hand.

## How a build works

```
build/notion/path-profiles.json   snapshot of the Path Profiles database
build/notion/questions.json       snapshot of the Questions database
build/notion/path-pages/*.md      body of each Path Profiles page, one file per page id
build/template.html               page layout, option lists and scoring engine
build/build.py                    fills the snapshot into the template -> index.html
```

1. Refresh the snapshot from live Notion (Claude does this with the Notion connector:
   one query per database, saved as-is with today's date in `captured`, plus one fetch
   per Path Profiles page, saving the page body as-is to `path-pages/<page id>.md`).
2. Run `python3 build/build.py`.
3. Open a pull request with the snapshot and the new `index.html`. Never push to main.

What the build takes from Notion: every door's name, primary mode, value signature,
conditions and essence; each door's "A day in it", "One honest watch-out",
"Experiments to test it", "What it asks you to give up" and "Who this isn't for" (from the
page body; the build stops if any is missing); the depth/breadth and close/scale door lists (parsed from the
Q6.1 and Q6.2 notes); and every question heading. It stops with an error if a Notion
question is missing from the page, if Q3 stops saying "Not used", or if the output would
make a network call.

What still lives only in the template: the answer options (values, energizers, drainers,
forced-choice wording, dial labels), the scoring weights, and the results-page insight
rules (through-line, tensions, shared trait, "why this and not that door"). Those aren't
stored in Notion yet.

## Tester tools

Add `?test` to the URL to show the "Test: random profile" button.
