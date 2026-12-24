"""Straightens the finished pictures: straighten.py <folder>

A picture with four straight sides becomes a rectangle, which undoes both the tilt and the perspective of the photograph.
Any other picture is turned by the average tilt of the text above and below it, which differ where the page did not lie flat.
A caption is turned until it is level itself.
The results go into straight/, because the check sheets need the pictures in cut/ to match the scan.
"""
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from ink import save
from page import INK, box_of, flatten, grow, load, paint, scale

LEVEL = .3
STRAIGHT = .55


def fit_side(along, edge, k):
    """Fits a line to the outermost ink of one side. Returns its slope and start, and how much of the side is on it."""
    random, best = np.random.default_rng(0), np.zeros(len(along), bool)
    for i, j in random.integers(0, len(along), (600, 2)):
        if abs(along[i] - along[j]) > .3 * len(along):
            slope = (edge[j] - edge[i]) / (along[j] - along[i])
            near = np.abs(edge - edge[i] - slope * (along - along[i])) < 3 * k
            best = max(best, near, key=np.sum)
    return (*np.polyfit(along[best], edge[best], 1), best.mean()) if best.any() else (0, 0, 0)


def find_frame(ink, k):
    """Returns the four corners of a picture with straight sides, clockwise from the top left, and its largest tilt."""
    sides = []
    for image in (ink > .2, ink.T > .2):
        length = image.shape[1]
        along = np.arange(int(.04 * length), int(.96 * length))
        along = along[image[:, along].any(0)]
        for edge in (image.argmax(0), image.shape[0] - 1 - image[::-1].argmax(0)):
            sides.append(fit_side(along, edge[along].astype(float), k))
    top, bottom, left, right = sides
    tilts = np.degrees(np.arctan([side[0] for side in sides]))
    if min(side[2] for side in sides) < STRAIGHT or np.ptp(tilts * (1, 1, -1, -1)) > 2.5:
        return None, 0
    corners = []
    for (across, y0, _), (down, x0, _) in ((top, left), (top, right), (bottom, right), (bottom, left)):
        y = (across * x0 + y0) / (1 - across * down)
        corners.append((down * y + x0, y))
    return np.array(corners), np.abs(tilts).max()


def text_tilt(ink, words, k):
    """Returns how far the printed words run downhill, in degrees, or None if there are too few of them."""
    around = np.zeros_like(ink)
    paint(around, words, True)
    y, x = np.nonzero(around & ink)
    if len(x) < 1500 * k * k or np.ptp(x) < 200 * k:
        return None

    def sharpness(degrees):
        rows = y - x * np.tan(np.radians(degrees))
        profile = nd.gaussian_filter1d(np.bincount((rows - rows.min()).astype(int)).astype(float), 1.5 * k)
        return (np.diff(profile) ** 2).sum()

    rough = max(np.arange(-3, 3.01, .1), key=sharpness)
    return float(max(np.arange(rough - .1, rough + .11, .02), key=sharpness))


def to_rectangle(corners):
    """Returns the matrix that takes four corners to a rectangle with sides of their average length."""
    a, b, c, d = corners
    width, height = (np.linalg.norm(b - a) + np.linalg.norm(c - d)) / 2, (np.linalg.norm(d - a) + np.linalg.norm(c - b)) / 2
    rows, values = [], []
    for (x, y), (u, v) in zip(corners, ((0, 0), (width, 0), (width, height), (0, height))):
        rows += [x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]
        values += u, v
    return np.append(np.linalg.solve(rows, values), 1).reshape(3, 3)


def turn(degrees):
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def move(ink, matrix):
    """Applies the matrix to a picture, and trims the empty paper around the result."""
    height, width = ink.shape
    x, y, w = matrix @ np.array([(0, 0, 1), (width, 0, 1), (width, height, 1), (0, height, 1)]).T
    left, top = np.floor([min(x / w), min(y / w)])
    size = int(np.ceil(max(x / w) - left)), int(np.ceil(max(y / w) - top))
    back = np.linalg.inv(np.array([[1, 0, -left], [0, 1, -top], [0, 0, 1]]) @ matrix)
    moved = np.asarray(Image.fromarray(ink).transform(size, Image.PERSPECTIVE, (back / back[2, 2]).ravel()[:8], Image.BICUBIC)).clip(0, 1)
    x0, y0, x1, y1 = grow(box_of(nd.find_objects((moved > .2).astype(int))[0]), 6, size)
    return moved[y0:y1, x0:x1]


def straighten(folder, picture):
    """Straightens a picture and its caption. Returns what was done, and a warning if the frame and the text disagree."""
    source, k = picture["source"], scale(picture["source"]["ppi"])
    page_ink, middle = flatten(load(source["scan"])) < INK, (source["rect"][1] + source["rect"][3]) / 2
    above = text_tilt(page_ink, [b for b in source["text"] if b[3] < middle], k)
    below = text_tilt(page_ink, [b for b in source["text"] if b[3] >= middle], k)
    tilts = [t for t in (above, below) if t is not None]
    tilt = float(np.mean(tilts)) if tilts else 0
    corners, crooked = find_frame(read(folder, picture["id"]), k)
    done, warnings, matrix = None, [], None
    if corners is not None:
        matrix = to_rectangle(corners) if crooked >= LEVEL else None
        done = {"corners": (corners + source["rect"][:2]).round(1).tolist()} if crooked >= LEVEL else None
        across = corners[1] - corners[0] + corners[2] - corners[3]
        if tilts and abs(np.degrees(np.arctan2(across[1], across[0])) - tilt) > .6:
            warnings = ["the frame and the text tilt differently"]
    elif abs(tilt) >= LEVEL:
        matrix, done = turn(tilt), {"degrees": round(tilt, 2)}
    for name, change in ((picture["id"], matrix), (picture["id"] + "-caption", turn(below) if below and abs(below) >= LEVEL else None)):
        if change is not None and (folder / "cut" / f"{name}.png").exists():
            save(move(read(folder, name), change), folder / "straight" / f"{name}.png")
        elif (folder / "cut" / f"{name}.png").exists():
            shutil.copy(folder / "cut" / f"{name}.png", folder / "straight")
    return done, warnings


def read(folder, name):
    return np.asarray(Image.open(folder / "cut" / f"{name}.png").convert("RGBA").getchannel("A"), "float32") / 255


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (folder / "straight").mkdir(exist_ok=True)
    record = folder / "pictures.json"
    pictures = json.loads(record.read_text())
    finished = [p for p in pictures if "source" in p]
    with ProcessPoolExecutor(10) as pool:
        results = list(pool.map(straighten, [folder] * len(finished), finished))
    for picture, (done, warnings) in zip(finished, results):
        picture["straightened"] = done
        picture["warnings"] = [w for w in picture["warnings"] if "tilt" not in w] + warnings
        print(picture["id"], done or "", ", ".join(warnings))
    record.write_text(json.dumps(pictures, ensure_ascii=False, indent=1))
