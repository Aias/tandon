# Checking the pictures

A script cut these pictures out of the scans, and nobody has looked at them yet. Look at every picture on your sheets and write one answer for each.

A sheet (`check-NN.png`) shows the scan on the left and the finished picture on the right. If we have a second printing, it is in the middle. On the scan, everything we left out is red, and a blue box marks something that may belong to the drawing. In the finished picture the caption is blue, because we save it as a picture of its own. An exclamation mark after the id starts a warning. A picture without a warning can still be wrong.

`pictures.json` has the caption and position of each picture. When a detail is too small on the sheet, enlarge that part of the scan.

## Questions for every picture

1. **Is it whole and clean?** Look for missing tips, thin lines, rows of dots, key letters, distant birds, and pale shading. Then look for things that do not belong: words of the page, a line between columns, part of another picture, dirt. If another printing shows the same mark in the same place, it belongs to the engraving.
2. **Is the caption right?** Compare it with the page letter by letter. Text recognition also skips words, and those are red on the scan. Neighbors sometimes swap captions. On a plate, the plate number, the title, and the numbered key are all part of the caption. Key letters and numbers beside the parts of a drawing belong to the picture, not the caption.
3. **What does it show?** Write a sentence for someone who cannot see it, about 8 to 35 words, with the position, direction, markings, and number of things. Do not repeat the caption or add facts that the drawing does not show. For example: "A cannon on two large spoked wheels, seen from the side, with a long trail that slopes to the ground."
4. **Is it signed?** Artists and engravers often signed near the bottom edge. Write down the letters as you see them and where they are, and add a question mark to a letter you are not sure of.

## Your answers

Write `answers-<your name>.jsonl` in the same folder, with one line for each picture:

```json
{"id": "p-063-0", "verdict": "ok", "alt": "…", "signed": "A. Mesnel, lower left"}
{"id": "p-064-1", "verdict": "fix", "problem": "The tip of the left arm is missing.", "fix": {"restore": [[812, 1040, 870, 1105]]}, "alt": "…"}
```

- `verdict` is `ok`, `fix`, or `drop`. Use `drop` for something that is not a picture, and say why in `problem`.
- `caption` is only needed if you correct it. Copy the lines from `pictures.json` and correct them: `[{"text": "PINNA NOBILIS.", "box": [891, 2210, 1160, 2243]}]`. If the caption is still in the picture, this also takes it out. The boxes together have to cover every printed word of the caption, and the lines go in reading order. Write `[]` if none is printed.
- `printed` is only needed if a picture does not stand upright on the page, or stands differently in two editions. For each edition, write how far the printed picture is turned from the way we show it, in degrees clockwise: `{"en": 180, "fr": 0}` is upside down in the English book. We show a picture the way a reader would hold the book to look at it.
- `note` is for anything else.

`fix` tells `cut.py` what to change. A box is left, top, right, bottom, in dots of the scan.

| Fix | Use it to |
| --- | --- |
| `"restore": [box, …]` | put back everything in the boxes |
| `"erase": [box, …]` | clear everything in the boxes, in the picture and in its caption |
| `"specks": [box, …]` | remove the marks that lie wholly inside the boxes, and leave lines that run through them |
| `"rect": box` | cut a different part of the page |
| `"turn": 180` | turn the finished picture counterclockwise by 90, 180, or 270 degrees, when the page is upright and the picture is not |
| `"other": true` | take the picture from the other printing, when that one is clearly better |

At the end, check that every id on your sheets has an answer.
