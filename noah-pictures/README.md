# Noah's picture scripts

These scripts cut the pictures of Webster's 1913 out of its page scans for [Noah](https://github.com/Aias/noah). We copied them here as a starting point for the woodcuts of _The World of the Sea_. They still expect Noah's folders and page numbers, so they need changes before they can read this book.

The copies differ from the originals in where they look for things:

- `NOAH` is an environment variable with the path of a Noah checkout.
- `GEMINI_API_KEY` is an environment variable with the key for the image model.
- The instructions to the image model are written out in `batch.py`, as `CUT`.

## How a batch works

1. `find.py` looks for pictures on the 1907 or 1895 page and matches them with their captions.
2. `register.py` finds the same place on the 1898 page, which has the sharper scan.
3. `batch.py` puts several pictures on a sheet and asks the image model (`gemini-nano-banana-3`) to cut the drawings out. `align.py` lines the answer up with the scan, and `ink.py` takes every dot of the finished picture from the scan. The model decides only which parts of the page belong to the drawing.
4. `owners.py` suggests the dictionary entry for each picture.
5. `sheets.py` lays the scan and the finished picture side by side for checking.
6. A second model reads those sheets with the instructions in [`CHECK.md`](CHECK.md). It answers for every picture whether it is whole and clean, corrects the caption and entry, and writes the description.
7. `mkredo.py` collects the repairs it asked for, and `batch.py` runs again with them.
8. `place.py` writes the pictures and their records into the dictionary.

`batch.sh` runs steps 1 to 5:

```sh
NOAH=~/Code/noah GEMINI_API_KEY=… bash batch.sh <batch> <checkout> <git ref> <page> [<page> …]
```

With `FLAGS=--no-ask` it uses the answers it already has and does not call the image model.

## Other scripts

| Script | Use |
| --- | --- |
| `captions.py` | Reads the captions out of the page transcriptions |
| `clean.py` | Evens out the paper, sets the black and white levels, and saves the transparent picture |
| `haze.py` | Finds gray haze left between the lines |
| `tail.py` | Finds where a picture goes in an entry |
| `addfig.py` | Adds pictures that `find.py` missed, from boxes drawn by hand |
| `missedtop.py` | Looks for drawings on the page that no box covers |
| `lift.py` | Cuts a faded picture again with stronger ink |
| `trim.py`, `split.py` | Trim the top of a picture, or cut one picture in two |
| `one.sh` | Runs a single page of a batch again |
| `merge.sh`, `patchwork.py` | Update the list of pictures after a repair |
| `three.py`, `zoom.py` | Show a picture beside both printings |
| `tiny.py`, `ndi.py` | List small marks that both printings have and the finished picture lost |
| `lonescan.py`, `lostmarks2.py` | Show stray marks we kept, and marks we dropped that the other printing also has |
| `cmpk.py` | Compares pictures before and after a repair |
| `dbg.sh` | Runs a script with NumPy, SciPy, and Pillow through `uv` |
| `vision.swift` | Reads the words on an image with macOS text recognition |

## What they need

The scripts run from `.context/dictionary-audit/pictures-pilot/` in the Noah checkout, where they also write their results. Compile the text recognition there first:

```sh
swiftc -O vision.swift -o vision
```

They read these files, which are not in Noah's repository:

- page scans in `.context/glyphs/pages/` (1907 and 1895) and `.context/glyphs/copies/pages/` (1898)
- recognized words with their positions, in `.context/dictionary-audit/exhaustive/sample-reading-v1/` and `sample-reading-v2/`, or as `.hocr` files beside the scans
- page transcriptions in `.context/dictionary-audit/exhaustive/page-reading-*/`
- captions from those transcriptions in `.context/checks/captions.json`
