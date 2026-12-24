"""Finds the pictures on page scans: find.py <folder> --ppi <resolution> <scan> [<scan> ...]"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from jev import look
from page import INK, SQUARE, box_of, compile_reader, find_rules, flatten, grow, label_sums, load, overlap, paint, read_words, scale, union

PALE = 200


def text_words(words, ink, k):
    """Leaves out words that the text recognition saw inside a drawing, where the ink runs on past the word."""
    labels, _ = nd.label(ink, SQUARE)
    boxes = [box_of(s) for s in nd.find_objects(labels)]
    out = []
    for word in words:
        x0, y0, x1, y1 = word["box"]
        parts = np.unique(labels[y0:y1, x0:x1])
        reach = max((boxes[i - 1][3] - boxes[i - 1][1] for i in parts if i), default=0)
        if 0 < reach < 1.8 * (y1 - y0) + 6 * k:
            out.append(word)
    return out


def text_lines(words):
    """Joins words into lines, and starts a new line at a wide gap, as between two captions side by side."""
    lines = []
    for word in sorted(words, key=lambda w: w["box"][0]):
        x0, y0, x1, y1 = word["box"]
        for line in lines:
            a = line["box"]
            if abs(y0 + y1 - a[1] - a[3]) < .9 * (y1 - y0) and x0 - a[2] < 2 * (y1 - y0):
                line["box"], line["text"] = union([a, word["box"]]), line["text"] + " " + word["text"]
                break
        else:
            lines.append({"box": word["box"], "text": word["text"]})
    return sorted(lines, key=lambda r: r["box"][1])


def below(box, lines, k):
    """The lines under a picture, down to a wide gap or a full line of running text, which is taller than a caption.

    On a page without running text, such as a plate, every line under the picture belongs to it."""
    sizes = [(r["box"][2] - r["box"][0], r["box"][3] - r["box"][1]) for r in lines]
    full = .85 * max(sizes, default=(0, 0))[0]
    heights = [height for width, height in sizes if width > full]
    tall = .8 * np.median(heights) if len(heights) > 2 else np.inf
    bottom, gap, found = box[3], 110 * k, []
    for line in lines:
        x0, y0, x1, y1 = line["box"]
        if y0 > box[3] - 14 * k and box[0] - 60 * k < (x0 + x1) / 2 < box[2] + 60 * k:
            if tall < np.inf and (y0 - bottom > gap or (x1 - x0 > full and y1 - y0 > tall)):
                break
            found.append(line)
            bottom, gap = y1, y1 - y0
    return found


def separate(a, b, lines, k):
    """Tells whether two drawings are two pictures: text stands between them, or each has a caption of its own."""
    upper, lower = sorted((a, b), key=lambda q: q[1])
    if any(r["box"][1] > upper[3] - 14 * k and r["box"][3] < lower[1] + 14 * k and min(r["box"][2], max(a[2], b[2])) > max(r["box"][0], min(a[0], b[0])) for r in lines):
        return True
    ours, theirs = below(a, lines, k), below(b, lines, k)
    return bool(ours and theirs) and ours[0] is not theirs[0]


def gap(pair):
    a, b = pair
    return max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])


def group(boxes, lines, k):
    """Joins the drawings of one picture, nearest first."""
    for a, b in sorted(combinations(boxes, 2), key=gap):
        if not separate(a, b, lines, k):
            return group([c for c in boxes if c is not a and c is not b] + [union([a, b])], lines, k)
    return boxes


def between_text(rough, inked, lines, k):
    """Trims the rough box where it runs over the lines above and below the ink."""
    above = [r["box"][3] for r in lines if r["box"][3] < inked[1] + 14 * k]
    under = [r["box"][1] for r in lines if r["box"][1] > inked[3] - 14 * k]
    return [rough[0], max([rough[1], *above]), rough[2], min([rough[3], *under])]


def drawings(flat, rules, words, k):
    """Finds the clusters of ink that are not words."""
    drawn = (flat < PALE) & ~rules
    paint(drawn, [w["box"] for w in words], False, by=round(4 * k))
    labels, count = nd.label(drawn, SQUARE)
    edge = np.unique(np.concatenate([labels[:3].ravel(), labels[-3:].ravel(), labels[:, :3].ravel(), labels[:, -3:].ravel()]))
    drawn = (label_sums(drawn, labels, count) > 5 * k * k)[labels] & ~np.isin(labels, edge)
    near, count = nd.label(nd.uniform_filter(drawn.astype(float), int(23 * k)) > 1e-6, SQUARE)
    near[~drawn] = 0
    amount = label_sums(drawn, near, count)
    return [box_of(s) for i, s in enumerate(nd.find_objects(near), 1)
            if s and min(s[0].stop - s[0].start, s[1].stop - s[1].start) > 45 * k and amount[i] > 700 * k * k]


def turn_upright(scan, folder):
    """Saves a copy of a sideways page, turned the way that lets us read the most words. Returns its path and the turn."""
    folder.mkdir(exist_ok=True)
    page, tries = Image.open(scan), []
    for degrees in (90, 180, 270):
        copy = folder / f"{Path(scan).stem}-{degrees}.png"
        page.rotate(degrees, expand=True).save(copy)
        tries.append((sum(not w["upsideDown"] for w in read_words(copy)), degrees, copy))
    _, degrees, best = max(tries)
    for *_, copy in tries:
        if copy != best:
            copy.unlink()
    return best, degrees


def find(scan, folder, ppi):
    stem, turned = Path(scan).stem, {}
    count, color, upright, rough = look(scan)
    if count == "none":
        return []
    if not upright:
        copy, degrees = turn_upright(scan, folder / "upright")
        turned = {"turned": {"scan": str(Path(scan).resolve()), "degrees": degrees}}
        scan = copy
        count, color, _, rough = look(scan)
    gray, k = load(scan), scale(ppi)
    flat = flatten(gray)
    rules = find_rules(flat < INK, k)
    words = text_words(read_words(scan), (flat < INK) & ~rules, k)
    boxes = drawings(flat, rules, words, k)
    if count == "one":
        inked = union(boxes or [rough])
        boxes = [union([inked, between_text(rough, inked, text_lines(words), k)])]
    lines = text_lines([w for w in words if not any(overlap(w["box"], b) > .5 for b in boxes)])
    out = []
    for n, box in enumerate(sorted(group(boxes, lines, k), key=lambda b: (b[1], b[0]))):
        nearby = grow(box, 200 * k, gray.size)
        out.append({
            "id": f"{stem}-{n}", "scan": str(Path(scan).resolve()), **turned, "ppi": ppi, "rect": grow(box, 7 * k, gray.size),
            "color": color,
            "caption": below(box, lines, k),
            "text": [w["box"] for w in words if overlap(w["box"], nearby) and overlap(w["box"], box) < .5],
        })
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ppi", type=int, required=True)
    parser.add_argument("scans", nargs="+")
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    compile_reader(args.scans[0])
    with ProcessPoolExecutor(8) as pool:
        pictures = [p for page in pool.map(partial(find, folder=args.folder, ppi=args.ppi), args.scans) for p in page]
    (args.folder / "pictures.json").write_text(json.dumps(pictures, ensure_ascii=False, indent=1))
    for p in pictures:
        print(p["id"], p["rect"], " ".join(line["text"] for line in p["caption"]) or "(no caption)", "(color)" * p["color"])
