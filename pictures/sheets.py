"""Lays out the finished pictures for checking: sheets.py <folder>

Each picture has the scan on the left, with the ink we left out in red and marks that may be missing in blue boxes,
the other printing in the middle if there is one, and the finished picture on the right with its caption in blue.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy import ndimage as nd

from page import SQUARE, box_of, find_rules, flatten, grow, label_sums, load, paint, scale, union

WIDTH, HEIGHT, EACH, GAP = 1900, 2000, 12, 14


def compare(folder, picture):
    gray, k = load(picture["source"]["scan"]), scale(picture["source"]["ppi"])
    x0, y0, x1, y1 = rect = picture["source"]["rect"]
    in_view = (lambda scan: Image.open(scan).convert("RGB")) if picture["color"] else load
    layers = [("", rect)]
    if picture["captionRect"] and picture["source"]["scan"] == picture["scan"]:
        layers.append(("-caption", picture["captionRect"]))
    left, top, right, bottom = view = grow(union([place for _, place in layers]), 60 * k, gray.size)
    finished = Image.new("RGB", (right - left, bottom - top), "white")
    for name, place in layers:
        layer = Image.open(folder / "cut" / f"{picture['id']}{name}.png").convert("RGBA")
        finished.paste((0, 90, 255) if name else layer, (place[0] - left, place[1] - top, place[2] - left, place[3] - top), layer)
    kept = np.asarray(finished).min(-1) < 255
    page_ink = flatten(gray) < 150
    missing = page_ink[top:bottom, left:right] & ~nd.binary_dilation(kept, SQUARE)
    known = find_rules(page_ink, k)[top:bottom, left:right]
    paint(known, picture["source"]["text"], True, (left, top), by=5)
    labels, count = nd.label(missing, SQUARE)
    large = label_sums(missing, labels, count) >= 22 * k * k
    mostly_known = label_sums(known & missing, labels, count) > .4 * label_sums(missing, labels, count)
    boxes = [box_of(s) for i, s in enumerate(nd.find_objects(labels), 1) if large[i] and not mostly_known[i]]
    inside = [b for b in boxes if b[2] > x0 - left and b[0] < x1 - left and b[3] > y0 - top and b[1] < y1 - top]
    scan = np.asarray(in_view(picture["source"]["scan"]).crop(view).convert("RGB")).copy()
    scan[missing] = 255, 40, 40
    scan = Image.fromarray(scan)
    for box in inside:
        ImageDraw.Draw(scan).rectangle(grow(box, 5, scan.size), outline=(0, 90, 255), width=3)
    panels = [scan]
    if other := picture["source"].get("other"):
        (a, b, c), (d, e, f) = other["matrix"]
        placed = in_view(other["scan"]).transform(scan.size, Image.AFFINE, (a, b, a * left + b * top + c, d, e, d * left + e * top + f), Image.BICUBIC, fillcolor="white")
        panels.append(ImageOps.autocontrast(placed, 1, preserve_tone=True).convert("RGB"))
    panels.append(finished)
    z = min(.62, (WIDTH - 6 * len(panels)) / (scan.width * len(panels)), 1100 / scan.height)
    size = round(scan.width * z), round(scan.height * z)
    marks = picture["warnings"] + ["possible missing mark"] * bool(inside)
    title, font = picture["id"] + ("  ! " + ", ".join(marks) if marks else ""), ImageFont.load_default(19)
    cell = Image.new("RGB", (max((size[0] + 6) * len(panels), int(font.getlength(title)) + 8), size[1] + 26), (200, 215, 235))
    ImageDraw.Draw(cell).text((3, 1), title, fill=(0, 0, 150), font=font)
    for i, panel in enumerate(panels):
        cell.paste(panel.resize(size, Image.LANCZOS), (i * (size[0] + 6), 26))
    return cell


def arrange(cells):
    x = y = row = 0
    places = []
    for cell in cells:
        if x and x + cell.width > WIDTH:
            x, y, row = 0, y + row + GAP, 0
        places.append((x, y))
        x, row = x + cell.width + GAP, max(row, cell.height)
    return places, y + row


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    pictures = [p for p in json.loads((folder / "cut" / "pictures.json").read_text()) if "source" in p]
    with ProcessPoolExecutor(10) as pool:
        cells = list(pool.map(compare, [folder] * len(pictures), pictures))
    sheets = [[]]
    for cell in cells:
        if sheets[-1] and (len(sheets[-1]) == EACH or arrange(sheets[-1] + [cell])[1] > HEIGHT):
            sheets.append([])
        sheets[-1].append(cell)
    for old in folder.glob("check-*.png"):
        old.unlink()
    for n, sheet in enumerate(sheets, 1):
        places, height = arrange(sheet)
        image = Image.new("RGB", (WIDTH, height), "white")
        for cell, place in zip(sheet, places):
            image.paste(cell, place)
        image.save(folder / f"check-{n:02d}.png", optimize=True)
    print(len(pictures), "pictures on", len(sheets), "sheets")
