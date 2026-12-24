"""Straightens the finished pictures: straighten.py <folder>

A picture with four straight sides becomes a rectangle, which undoes both the tilt and the perspective of the photograph.
Any other picture is turned by the average tilt of the lines above and below it, which differ where the page did not lie flat.
A caption is turned until its own letters are level.
The results go into straight/, because the check sheets need the pictures in cut/ to match the scan.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from ink import save
from page import INK, SQUARE, extent, flatten, grow, load, save_list, scale

LEVEL, CAPTION_LEVEL = .3, .1
STRAIGHT = .55
NEAREST = 6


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
    y, x = np.nonzero(ink > .2)
    if max(np.hypot(x - a, y - b).min() for a, b in corners) > 20 * k:
        return None, 0
    return np.array(corners), np.abs(tilts).max()


def rows(boxes):
    """Joins the words that stand side by side into lines."""
    lines = []
    for box in sorted(boxes):
        beside = [line for line in lines if box[1] < line[-1][3] and box[3] > line[-1][1]]
        if beside:
            min(beside, key=lambda line: abs(line[-1][1] + line[-1][3] - box[1] - box[3])).append(box)
        else:
            lines.append([box])
    return lines


def line_tilt(ink, words, k):
    """Returns how far a printed line runs downhill, in degrees, and the likely error, from the tops and bottoms of its letters."""
    letters = np.array([((s[1].start + s[1].stop) / 2 + x0, s[0].start + y0, s[0].stop + y0) for x0, y0, x1, y1 in words
                        for s in nd.find_objects(nd.label(ink[y0:y1, x0:x1], SQUARE)[0]) if s[0].stop - s[0].start > 6 * k])
    if len(letters) < 5:
        return 0, np.inf
    tall = letters[:, 2] - letters[:, 1]
    x, *edges = letters[np.abs(tall - np.median(tall)) < .3 * np.median(tall)].T
    a, b = np.triu_indices(len(x), 1)
    far = np.abs(x[a] - x[b]) > .3 * np.ptp(x)
    slope = np.median([(edge[b] - edge[a])[far] / (x[b] - x[a])[far] for edge in edges])
    near = np.all([np.abs(edge - slope * x - np.median(edge - slope * x)) < 2 * k for edge in edges], 0)
    if near.sum() < 5:
        return 0, np.inf
    x, y = x[near] - x[near].mean(), np.array([edge[near] - edge[near].mean() for edge in edges])
    slope = (y @ x).mean() / (x @ x)
    return np.degrees(np.arctan(slope)), np.degrees((y - slope * x).std() / np.sqrt(2 * x @ x))


def text_tilt(ink, lines, k, sure=.1):
    """Returns the tilt of several printed lines together, or None if they have too few letters to tell."""
    tilts, errors = np.array([line_tilt(ink, words, k) for words in lines]).reshape(-1, 2).T
    weights = 1 / np.maximum(errors, .03) ** 2
    return float(np.average(tilts, weights=weights)) if weights.sum() > sure ** -2 else None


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


def shift(x, y):
    return np.array([[1, 0, x], [0, 1, y], [0, 0, 1]])


def move(points, matrix):
    x, y, w = matrix @ np.append(points, np.ones((len(points), 1)), 1).T
    return np.stack([x / w, y / w], 1)


def straight_copies(images, matrix, quarters):
    """Applies the matrix and some counterclockwise quarter turns to images of the same size, and trims the empty paper around them.

    Also returns the whole change as one matrix.
    """
    height, width = images[0].shape[:2]
    if matrix is None:
        moved, matrix = images, np.eye(3)
    else:
        places = move([(0, 0), (width, 0), (width, height), (0, height)], matrix)
        matrix = shift(*-np.floor(places.min(0))) @ matrix
        width, height = size = tuple(np.ceil(np.ptp(places, 0)).astype(int) + 1)
        back = np.linalg.inv(matrix)
        moved = [np.stack([Image.fromarray(layer).transform(size, Image.PERSPECTIVE, (back / back[2, 2]).ravel()[:8], Image.BICUBIC)
                           for layer in np.moveaxis(np.atleast_3d(ink), 2, 0)], 2).clip(0, 1).reshape(height, width, *ink.shape[2:]) for ink in images]
    for _ in range(quarters % 4):
        matrix, height, width = np.array([[0, 1, 0], [-1, 0, width], [0, 0, 1]]) @ matrix, width, height
    moved = [np.rot90(ink, quarters) for ink in moved]
    x0, y0, x1, y1 = grow(extent(np.maximum.reduce(moved) > .1), 6, (width, height))
    return [ink[y0:y1, x0:x1] for ink in moved], shift(-x0, -y0) @ matrix


def straighten(folder, picture):
    """Straightens a picture and its caption, and records the matrix that takes the scan to each finished picture."""
    source, k = picture["source"], scale(picture["ppi"])
    page, middle = flatten(load(picture["scan"])) < INK, (picture["rect"][1] + picture["rect"][3]) / 2
    lines = sorted(rows(picture["text"]), key=lambda line: abs(line[0][1] - middle))
    above = text_tilt(page, [line for line in lines if line[0][3] < middle][:NEAREST], k)
    below = text_tilt(page, [line for line in lines if line[0][3] >= middle][:NEAREST], k)
    tilts = [t for t in (above, below) if t is not None]
    tilt = float(np.mean(tilts)) if tilts else 0
    if source["scan"] != picture["scan"]:
        (a, _, _), (d, _, _) = source["other"]["matrix"]
        tilt -= float(np.degrees(np.arctan2(d, a)))
    quarters = round(tilt / 90)
    tilt, quarters = tilt - 90 * quarters, quarters + picture["fix"].get("turn", 0) // 90
    names = [picture["id"]] + [picture["id"] + "-plain"] * bool(picture["lettering"])
    images, matrix = [read(folder, name) for name in names], None
    corners, crooked = find_frame(np.atleast_3d(images[-1]).max(2), scale(source["ppi"]))
    if corners is not None:
        matrix = to_rectangle(corners) if crooked >= LEVEL else None
        across = corners[1] - corners[0] + corners[2] - corners[3]
        if tilts and abs(np.degrees(np.arctan2(across[1], across[0])) - tilt) > .6:
            picture["warnings"].append("the frame and the text tilt differently")
    elif abs(tilt) >= LEVEL:
        matrix = turn(tilt)
    images, matrix = straight_copies(images, matrix, quarters)
    matrix = matrix @ shift(-source["rect"][0], -source["rect"][1])
    for piece in picture["lettering"]:
        piece["finished"] = move(piece["corners"], matrix).round(1).tolist()
    picture["matrix"] = matrix.round(8).tolist()
    if picture["caption"]:
        caption = text_tilt(page, rows([line["box"] for line in picture["caption"]]), k, sure=.15)
        caption = (below or 0) if caption is None else caption
        level = turn(caption) if abs(caption) >= CAPTION_LEVEL else None
        (image,), matrix = straight_copies([read(folder, picture["id"] + "-caption")], level, 0)
        picture["captionMatrix"] = (matrix @ shift(-picture["captionRect"][0], -picture["captionRect"][1])).round(8).tolist()
        names, images = [*names, picture["id"] + "-caption"], [*images, image]
    for name, ink in zip(names, images):
        save(ink, folder / "straight" / f"{name}.png")
    return picture


def read(folder, name):
    """Returns the ink that cut.py saved, in three layers if it is in color."""
    image = Image.open(folder / "cut" / f"{name}.png")
    layers = np.asarray(image.convert("RGBA"), "float32") / 255
    return layers[..., 3:] * (1 - layers[..., :3]) if image.mode == "RGBA" else layers[..., 3]


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (folder / "straight").mkdir(exist_ok=True)
    pictures = json.loads((folder / "cut" / "pictures.json").read_text())
    finished = [p for p in pictures if "source" in p]
    with ProcessPoolExecutor(10) as pool:
        results = {p["id"]: p for p in pool.map(straighten, [folder] * len(finished), finished)}
    for picture in results.values():
        if picture["warnings"]:
            print(picture["id"], ", ".join(picture["warnings"]))
    save_list([results.get(p["id"], p) for p in pictures], folder / "straight" / "pictures.json")
