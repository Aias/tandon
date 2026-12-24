# Cutting pictures out of page scans

These scripts take scans of a printed book and save each woodcut or engraving as its own picture on a transparent background. We wrote the first version for [Noah](https://github.com/Aias/noah), our edition of Webster's 1913 dictionary. This version is meant for any book printed on light paper, in black or in color. We have tried it on pages of Webster's dictionary and on all of _The World of the Sea_.

![A page, the box we find on it, and the finished picture](example.png)

Every line in a finished picture comes from a scan. Two AI models help us decide where to cut, and neither one draws anything that we publish.

## The steps

1. **`find.py` finds the pictures.** It sends a small copy of each page to Jev, a model from TypeSafe that answers narrow questions. Jev says whether the page has no picture, one, or several, whether it is in color, whether it stands upright, and roughly where the picture is. If the page is sideways, we save a turned copy and use that from here on. We then read the words on the page with the text recognition in macOS, take them away, and look at the ink that is left. Drawings above one caption become one picture. The exact edges come from the ink, because Jev rounds its boxes to a hundredth of the page.
2. **`match.py` finds the same pictures in another printing**, if we have scans of one. The two copies can then check each other: a small mark on both pages belongs to the engraving, and a mark on only one of them is probably dirt. If the other printing is the better one, we can take the picture from it.
3. **`cut.py` cuts the pictures out.** It evens out the color of the paper, makes the darkest ink on the page black and the paper clear, and removes specks. Where a sky or sea is ruled so finely that the scan can barely separate the lines, making the paper clear leaves stripes, and it evens those out. The printed caption is cut out as a second picture, so we can show it, hide it, or set a translation in its place. By default it cuts everything in the box except the printed words. With `--ask` it first sends the pictures to Google's image model, Nano Banana 3, to find out which marks inside the box belong to the drawing.
4. **`sheets.py` lays out check sheets.** Each one shows the scan beside the finished picture, with the ink we left out in red and the caption in blue.
5. **A person or a model checks every sheet**, following [`CHECK.md`](CHECK.md), and writes down corrections. We run `cut.py` again to apply them. If the answers list signatures or key letters for a picture, `cut.py` then also saves a version without them. The lines behind a name come from the other printing, if the name is missing there. Otherwise they are copied from beside the name, from the spot whose lines fit best. A name on empty paper is just left out. On a color plate, we give the strokes of a name or number the color around them.
6. **`straighten.py` straightens the pictures.** A page photographed at an angle, or not lying flat, gives a crooked picture. If all four sides of a picture are straight, we map its corners to a rectangle. Otherwise we turn it by the average tilt of the lines of text above and below it, which we measure from the tops and bottoms of the letters. Tilts under 0.3° stay as they are. A caption is turned until its own letters are level. This moves the ink of the scan and adds nothing to it. The method follows [Papero's engine](https://github.com/joshpuckett/papero-engine).

## When to use Nano Banana 3

_The World of the Sea_ leaves white space around its pictures, and there the box is enough. Webster's pages are crowded, with words, column rules, and other pictures only a few dots away. That is where `--ask` helps.

We send Nano Banana 3 a sheet with up to 12 pictures and ask for the same drawings without the page around them. It returns a redrawn copy. `align.py` lines that copy up with the scan, and we use it as a stencil: where the copy has a line, we take the ink of the scan. If the copy does not match the scan, we ignore it, cut the box, and add a warning.

## Running them

You need a Mac, [`uv`](https://docs.astral.sh/uv/), and Apple's command line tools. `find.py` reads a TypeSafe key from `TYPESAFE_API_KEY`, and `cut.py --ask` reads a Gemini key from `GEMINI_API_KEY`.

```sh
uv run pictures/find.py work/sea --ppi 400 scans/english/*.jp2
uv run pictures/match.py work/sea --ppi 300 scans/french/*.jpg
uv run pictures/cut.py work/sea
uv run pictures/sheets.py work/sea
uv run pictures/straighten.py work/sea
```

`--ppi` is the resolution of the scans in dots per inch. Use the original page images. The PDF of the same scan on the Internet Archive has lost the finest lines.

Jev costs about 5 cents for 500 pages. Nano Banana 3 costs about 5 cents for each sheet.

## The files they write

Everything goes into the folder you give, here `work/sea`. Git tracks only `pictures.json` and the answers. With those and the scans, `cut.py`, `sheets.py`, and `straighten.py` make the rest again. Run the scripts from the top of the repository, because `pictures.json` has the paths of the scans as you typed them.

- `pictures.json` lists the pictures, one on each line, with their scan, position (`rect`, in dots: left, top, right, bottom), and caption. An ornament that a book prints many times is listed once, with the numbers of all its scans in `pages`. The caption is a list of lines, each with its text and position. `text` has the positions of the printed words around the picture. We keep them because a later version of macOS could read the page a little differently.
- `upright/` has the turned copies of sideways pages. Their pictures have `turned` in `pictures.json`, with the original scan and the turn in degrees, counterclockwise.
- `cut/` has the finished pictures as `<id>.png`, their versions without lettering as `<id>-plain.png`, and their printed captions as `<id>-caption.png`. Its own `pictures.json` adds the results: `source` is the scan and position that the finished picture came from, `captionRect` is the position of the caption picture, and `warnings` lists what to look at.
- `straight/` has the same pictures and captions after `straighten.py`. These are the ones to publish. In its `pictures.json`, `matrix` takes a point on the scan in `source` to the same point in the straight picture, and `captionMatrix` does that for the caption, so its inverse puts either one back on the page. Each piece of `lettering` has its `corners` on that scan and its `finished` corners in the straight picture.
- `check-01.png` and so on are the check sheets.
- `model/` has the sheets we sent to Nano Banana 3 and its answers. `cut.py` uses saved answers again instead of paying twice.
- `answers-<name>.jsonl` has the corrections from each checker.

## Two editions of one book

Give each edition its own folder. When both editions print the same picture, we cut it out in one of the folders. In the other one, its answer says `same` and names the picture in `match`, and the scripts only cut out the caption there. That way a site can show one picture with the caption of either edition.

## Color plates

`pictures.json` lists color plates with `"color": true`. Old paper is yellow, and it makes the inks on it look yellower too. For each dot of the scan, `cut.py` divides the red, the green, and the blue by the color of the paper around the picture. What is left is the color of the ink. The empty paper becomes transparent, and a plate shown on white looks as if it were printed on white paper.

We do not adjust any other color. To test this, we compared three scans of the same five plates, one from an English copy and two from French copies. Without the paper, the English scan and the Marine Biological Laboratory scan are closer in color on all five plates. The Wellcome scan is closer to the English one on two plates and further from it on three, so its colors probably differ in more than the paper.

The pale colors of a plate can be lighter than old paper, so `cut.py` cannot find them by their darkness. A framed scene is easy, because everything inside the frame belongs to it. We give its four corners as `rect` and `restore`. Around figures on white paper, `tint` looks for color that differs from the paper beside it and touches the ink of a figure. That leaves out most brown spots, and we erase the rest by hand.

Two scans of a color plate can still differ, because the inks do. `cut.py` can take a color plate from another printing like any other picture, so compare the colors first.
