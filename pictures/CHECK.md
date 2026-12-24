# Checking the pictures

A script cut these pictures out of the scans, and nobody has looked at them yet. Look at every picture on your sheets and write one answer for each.

A sheet (`check-NN.png`) shows the scan on the left and the finished picture on the right. If we have a second printing, it is in the middle. On the scan, everything we left out is red, and a blue box marks something that may belong to the drawing. In the finished picture the caption is blue, because we save it as a picture of its own. An exclamation mark after the id starts a warning. A picture without a warning can still be wrong.

`pictures.json` has the caption and position of each picture. When a detail is too small on the sheet, enlarge that part of the scan.

## Questions for every picture

1. **Is it whole and clean?** Look for missing tips, thin lines, rows of dots, key letters, distant birds, and pale shading. Then look for things that do not belong: words of the page, a line between columns, part of another picture, dirt. If another printing shows the same mark in the same place, it belongs to the engraving.
2. **Is the caption right?** Compare it with the page letter by letter. Text recognition also skips words, and those are red on the scan. Neighbors sometimes swap captions. On a plate, the plate number, the title, and the numbered key are all part of the caption. Key letters and numbers beside the parts of a drawing belong to the picture, not the caption.
3. **What does it show?** Write a sentence for someone who cannot see it, about 8 to 35 words, with the position, direction, markings, and number of things. Do not repeat the caption or add facts that the drawing does not show. For example: "A cannon on two large spoked wheels, seen from the side, with a long trail that slopes to the ground."
4. **Is there any lettering in it?** Artists and engravers often signed near the bottom edge, and some drawings have key letters or numbers beside their parts. Write down the letters as you see them and where they are, and add a question mark to a letter you are not sure of. Look in the other printing too, because a publisher sometimes cut the names out of the block.

## Your answers

Write `answers-<your name>.jsonl` in the same folder, with one line for each picture:

```json
{"id": "p-063-0", "verdict": "ok", "alt": "…", "lettering": [{"kind": "signature", "text": "A. Mesnel", "corners": [[790, 2110], [921, 2098], [923, 2124], [792, 2136]]}]}
{"id": "p-064-1", "verdict": "fix", "problem": "The tip of the left arm is missing.", "fix": {"restore": [[812, 1040, 870, 1105]]}, "alt": "…"}
```

- `verdict` is `ok`, `fix`, `same`, or `drop`. Use `drop` for something that is not a picture, and say why in `problem`. Use `same` if the picture is already cut out in the folder of another edition. Then only its caption is cut out here.
- `match` is the id of the picture in the other edition that goes with this one. Write it with `same`, and also if the other edition has a different engraving of the same subject.
- `caption` is only needed if you correct it. Copy the lines from `pictures.json` and correct them: `[{"text": "PINNA NOBILIS.", "box": [891, 2210, 1160, 2243]}]`. If the caption is still in the picture, this also takes it out. The boxes together have to cover every printed word of the caption, and the lines go in reading order. Write `[]` if none is printed.
- `printed` is only needed if a picture does not stand upright on the page, or stands differently in two editions. For each edition, write how far the printed picture is turned from the way we show it, in degrees clockwise: `{"en": 180, "fr": 0}` is upside down in the English book. We show a picture the way a reader would hold the book to look at it.
- `lettering` lists the signatures and labels that are part of the picture. `cut.py` uses it to save a second version of the picture without them. `kind` is `signature` or `label`, and `corners` are the four corners around the writing, clockwise from its own top left, so that slanted writing gets a slanted box. The lines behind the lettering come from the other printing. If that one has the same lettering, or a damaged spot there, add `"fill": true`, and they are copied from beside the lettering instead.
- `note` is for anything else.

`fix` tells `cut.py` what to change. A box is left, top, right, bottom. For `restore`, `tint`, `erase`, and `rect` you can also list the corners of an area, such as `[[812, 1040], [870, 1052], [866, 1105]]`, if a box would take in too much. Boxes and corners are in dots of the scan that `pictures.json` lists for the picture, even if the picture comes from the other printing.

| Fix | Use it to |
| --- | --- |
| `"restore": [box, …]` | put back everything in the boxes |
| `"tint": [box, …]` | put back pale colors that touch a figure, on a color plate with white paper |
| `"erase": [box, …]` | clear everything in the boxes, in the picture and in its caption |
| `"specks": [box, …]` | remove the marks that lie wholly inside the boxes, and leave lines that run through them |
| `"borrow": [box, …]` | replace a blot or a bare spot with the lines that the other printing has there. This does not work on color plates, so use `fill` there |
| `"fill": [box, …]` | replace a blot with lines from beside it, where the drawing is plain ruled lines and the other printing is much lighter |
| `"rect": box` | cut a different part of the page |
| `"turn": 180` | turn the finished picture counterclockwise by 90, 180, or 270 degrees, when the page is upright and the picture is not |
| `"other": {}` | take the picture from the other printing, when that one is clearly better |

The dirt in one printing is not in the other. When you take a picture from the other printing, put the repairs for that printing inside `other`: `{"other": {"specks": [[911, 2608, 940, 2632]]}}`. The ones outside it still apply to the caption, which always comes from the first scan. `restore`, `rect`, and `turn` apply to both. `cut.py` knows where the words are on the first scan only, so any words close to the picture in the other printing need an `erase` box. If that printing's picture reaches a little further, put a larger `rect` inside `other`.

At the end, check that every id on your sheets has an answer.
