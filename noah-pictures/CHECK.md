# Checking the pictures of batch b10

The dictionary in the Noah checkout gets every printed picture of Webster's 1913 in the entry it illustrates. A script cut these pictures from the 1898 scan. Nobody has checked them. You check your sheets, one picture at a time, and write one answer for each.

P = `.context/dictionary-audit/pictures-pilot`

## What you have

- `P/b10/sheet-NN.png`: up to 12 pictures. Left, the scan with everything that was left out in red. Right, the finished picture. A blue box marks a dropped mark that may belong to the drawing. "!" after an id means a warning.
- `P/b10/sheets.json`: the ids on each sheet.
- `P/b10/work.jsonl`: one row for each id with the caption, the proposed owner (entry, homograph, sense, compound), that place's text, other possible owners, and the warnings. `rect` is the picture's place on the 1898 page: left, top, right, bottom.
- `src/dict.jsonl`: the entries (`key`, `html`). Read an entry with jq or a short script, never the whole file.
- Page scans: `.context/glyphs/copies/pages/1898-n<leaf>.jpg` (the row's `scan`), and `.context/glyphs/pages/<v1|v2>-n<leaf>.jpg` (the row's `page`).

View every sheet with the Read tool. When a detail is too small, crop the scan and enlarge it with `/usr/bin/python3` (PIL). Save crops in `P/b10/view-<your name>/`.

## What to check for every picture

1. **Whole and clean.** Compare the right side with the left. No part of the drawing, key letter, pointer line, size fraction or distant bird is red or missing, and nothing foreign is left in: page text, a column rule, a piece of the next picture. The size fraction printed on the caption line is caption text and stays out.
2. **Caption.** It has the printed words, spelling, italics and points. Compare it with the scan letter by letter. The 1907 or 1895 page decides where the 1898 page is unclear. A picture with no printed caption has an empty caption. One caption may cover two pictures side by side.
3. **Owner.** The picture belongs to the entry, homograph, sense and compound that it illustrates. Check it against the caption's name and Latin name, the printed line above the picture, and the entry's own text. No warning does not mean that it is right: Aculeate Stem stood beside sense 1 and shows sense 2. If the entry's text names the figure or its letters, follow that. Prefer a compound when the caption names one. If the entry has no separate place for it, use the plain entry.
4. **Alt text.** One sentence, two at most, about 8 to 35 words, that says what the drawing shows to someone who cannot see it. Say what is visible: shape, position, direction, markings, number of figures. Mention key letters only as "Letters mark the parts". Do not repeat the caption, do not start with "Picture of" or "Engraving of", and do not add facts that the drawing does not show. Plain words, no semicolons, no dashes. Examples: "A heart-shaped leaf that narrows to a long, thin point." "A cannon on two large spoked wheels, seen from the side, with a long trail that slopes to the ground."

Use your own reading for all four. Do not generate the alt text from the caption with a script.

## Your answers

Write `P/b10/answers-<your name>.jsonl`, one JSON row for each id on your sheets, and append after every sheet so that a stop loses nothing:

`{"id": "...", "verdict": "ok|redo|drop", "problem": "", "caption": "only if corrected, with the same markup as in work.jsonl", "owner": {"key": "", "homograph": 1, "sense": "", "part": "", "compound": ""}, "certainty": "certain|judged", "alt": "...", "name": "only if changed", "after": "def2 only if the noun rule below applies", "note": ""}`

- `ok`: the picture is right as cut. `alt` is required. Give `caption` and `owner` only if you change them.
- `redo`: the picture needs a repair. Say in `problem` exactly what is missing or left over. Add `"fix"` with one of these, in pixels of the 1898 page: `{}` puts back the marks in blue boxes, `{"boxes": [[l,t,r,b]]}` puts back an area, `{"specks": [[l,t,r,b]]}` removes the marks that lie wholly inside the box and leaves lines that run through it, `{"erase": [[l,t,r,b]]}` clears the whole box, `{"facsimile": true}` cuts from the 1907 or 1895 page, `{"lift": [l,t,r,b]}` cuts the rectangle from the 1898 page with the ink brought back up where it is faded, `{"rect": [l,t,r,b]}` cuts everything in a rectangle. Measure the pixels on the scan. Still give `alt`, and `caption` and `owner` if you change them.
- `name`: the file name in `work.jsonl` comes from the first guess at the owner. If it does not fit the caption or the final owner (`hoosier` for a hop plant), give a short one in lower case with hyphens. It must be free in `public/illustrations/`.
- `drop`: this is not a picture, or it is the same picture twice. Say why in `problem`.
- `certainty` is `judged` when two owners are defensible. Name the other in `note`.

At the end, check with a script that every id on your sheets has exactly one answer and that every owner you changed exists.

## Rules

- Write only in `P/b10/answers-<your name>.jsonl` and `P/b10/view-<your name>/`. Do not edit `src/`, the scripts, git, or another checker's files. Do not call any outside service, and do not start other agents.
- Do not lower the bar to finish sooner. View every picture.
- If you see a kind of fault that other checkers will also meet, add one line to `P/b10/found.md` and read that file between sheets.
- `.context/dictionary-audit/meter.sh "<note>"` shows the usage. Stop at all=93.

## The check picture you should use most

`BATCH=b10 /usr/bin/python3 P/three.py <out.png in your folder> <id> <id> ...` puts three pictures side by side: the 1898 page, the other printing, and the finished picture with all lost ink in red. Run it for every sheet you view, about six ids a call (`Z=1.5` enlarges, `W=1800` sets the width), and read the caption, the fraction, the tips and the small marks from it.

## More faults from the last batch, all without a warning

- **Fractions.** ⅔ was read as ⅜ in every caption that has it. A lower figure with a flat top is ⅕, not ⅙ or ⅛, because the 5 closes up with ink.
- **Faint key letters and small dots beside a drawing** can be dropped although both printings show them, such as the v of a bivalve or a letter beside the size fraction.
- **Neighbors swap captions** (two on one page), a caption can be empty or joined to the next one, and a guessed owner is then wrong too. A key set under a title line can be missing from the caption.
- **Creased, stained or worn 1898 pages.** Compare tips and thin lines with the other printing.
- **An older picture in the entry.** Search the entry for `<img`. If the new cut shows the same thing, say in the note that it replaces the older one, and use the older file name.
- **Two pictures with a caption each, for two compounds** (Rampant gardant and Rampant regardant): answer once, and give both captions, both owners and two alt texts in the note. We cut it in two.
- **"Description of Illustration".** The page prints this heading and a key of lettered parts beside some pictures, apart from the caption (Ear, Larynx, Hydroidea). It is not part of the caption. Check whether the entry's text has it. If not, copy the key exactly into the note, letters in `<i>`.
- **Names.** `v-n` is a placeholder. Give such a picture a real name.

## Tools and lessons from the last two batches

- **`P/tiny.py`** is already run for every sheet: `P/b10/tiny-NN.txt` lists small marks that both printings show and the finished picture lost, as `(left, top, right, bottom, size, ink, ink in the other printing)`, and `P/b10/tiny-NN.png` shows them (1898, other printing, finished). Most are specks of paper or bits of the column text. Ask for a `boxes` fix when the mark is part of the drawing or its letters: the dot of an i, a dash of a ground line, rows of dots under the drawing. `BATCH=b10 /usr/bin/python3 P/zoom.py out.png id,left,top,right,bottom,scale ...` enlarges any place in all three versions.
- **Bottom rows of dots.** The finished picture can stop short of the last rows of a dotted shadow, close above the caption. Look for red dots under the drawing in `three.py`. The fix is a `rect` that reaches them, with one `boxes` entry of the same size.
- **Dark animals and dark plates** (leopard, Palmette, Silhouette, Varix) clog or fade on the 1898 page. Compare every one with the other printing and use `facsimile` when that shows more.
- **Leftovers above a picture.** A sign or letter of the text line above can be left in black (a plus sign, an A). Use `erase`.
- **Worn fractions**: ⅓ is read as ⅛, ⅔ as ⅜. The 3 is open at the lower left with a ball, the 8 is closed.
- **Primes** on key letters (n′) are dropped from captions and pictures.

## Report

Keep it short: counts of ok, redo and drop, captions corrected, owners changed (with the class of mistake), pictures where you are least sure, and faults the script gave no warning for.

## Faults the last batch had without a warning

- **Dirt.** The other printing decides: a mark on both pages belongs to the plate and stays, a mark on one page only is dirt. `P/b10/faint-NN.png` shows the faint and lone marks we kept (ours, 1898, other printing). `P/b10/loose-NN.png` shows lone marks we dropped that the other printing also has. Judge the rows of your ids.
- **Owner.** 64 of 410 were wrong, mostly without a warning. Look at every place in the entry, not only the proposed one.
- **Captions.** Italics get lost: field labels such as (<i>Her.</i>), a genus alone in parentheses, key letters and primed key letters. Captions of two neighbors can be glued together, or a picture can have its neighbor's caption. Fractions are misread both ways (⅛, ⅓, ⅔): enlarge them, and compare with the other printing.
- **Letters beside the column text** can be dropped as text. Count the key letters in the caption against the finished picture.
- **Stained pages.** If a picture is paler than its neighbors, compare it with the other printing and use `facsimile` when that one is clearly better.
- **Words under parts of a drawing** are labels, not a caption (Bar, under a staff). They stay in the picture.
- **A `rect`** blanks everything that was read as a word. Give the letters inside it as `boxes` too.
- **Noun after an adjective.** When one headword gives an adjective, then "— noun" with its own definition, and the picture shows the thing itself (Carabid, Spatangoid), add `"after": "def2"` to the answer.
- **`part` needs its parentheses**, "(b)". For a noun with several headwords (Pump, Punch, Rose) check the homograph number.
- **Faded or crisp?** Our 1898 scan is sharper than the other one. When part of a picture is pale or washed out but its lines can still be seen on the 1898 page, ask for `lift` with the true bounds of the drawing, without any page text inside. It saved the leaf shading of Trailing Arbutus and the right bay of Arcade. Ask for `facsimile` only when the 1898 page is clogged with ink, scratched, or has lost the lines.
- **Dark or stained 1898 pages.** Compare every very dark, very pale or blotchy picture with the other printing (Gibbon, Yapock, the shields Purpure and Sable) and use `facsimile` when that one shows more.
- **Cut short.** Follow long, thin things to their ends on the page (Clarinet), and compare the number of figures in the caption with the picture. Rows marked "found by caption" lost their tops most often.
- **Small marks at the edges.** A dot or hair beside the drawing that both printings show belongs in the picture. Compare the edges of every picture with both pages, on every sheet.
- **For a `rect`,** give the true bounds of the whole drawing, without the caption line.

- **Joined or shifted captions on one page.** v1-n931:0 shows the bivalve "One of the Lamellibranchiata" and v1-n931:1 the beetle's antenna, but the captions moved by one. When one picture on a page has the wrong caption, check all the others on that page.
- **A compound our entry has lost.** If the caption names a compound that the printed page defines under this headword and our entry does not have, say so in the note with the exact printed text.
- **Signatures.** If you happen to see an engraver's signature or initials in a picture ("W. Hopson" runs up the rail of the toboggan slide), write "signed: ..." and its place in `note`. It is part of the drawing. Do not search for them.
