"""Reads a page scan: its paper, its ink, its printed rules, and its words."""
import json
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

INK = 165
SQUARE = np.ones((3, 3))
READER = Path(__file__).with_name("vision")


def load(path):
    return Image.open(path).convert("L")


def save_list(pictures, path):
    """Writes one picture per line, so that a change to one picture changes one line."""
    path.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in pictures) + "\n]\n")


def scale(ppi):
    """The pixel sizes in these scripts were set on scans of 300 pixels per inch."""
    return ppi / 300


def flatten(gray):
    """Divides the page by the brightness of the paper around each point."""
    small = gray.resize((gray.width // 4, gray.height // 4), Image.BILINEAR)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(8)).resize(gray.size, Image.BILINEAR)
    return np.clip(np.asarray(gray, float) * 255 / np.maximum(np.asarray(paper, float), 1), 0, 255)


def find_rules(ink, k):
    """Finds long thin lines, such as those between columns."""
    lines = np.zeros_like(ink)
    for axis in (0, 1):
        length = int(120 * k)
        lines |= nd.maximum_filter1d(nd.minimum_filter1d(ink, length, axis=axis), length, axis=axis)
    labels, _ = nd.label(lines, SQUARE)
    thin = [i + 1 for i, s in enumerate(nd.find_objects(labels)) if max(size(s)) > 12 * min(size(s)) and min(size(s)) < 26 * k]
    return nd.binary_dilation(np.isin(labels, thin), SQUARE)


def compile_reader(scan):
    """Compiles the text reader and runs it once, because macOS fails if several copies start before its first run ends."""
    subprocess.run(["swiftc", "-O", READER.with_suffix(".swift"), "-o", READER], check=True)
    read_words(scan)


def read_words(path):
    words = json.loads(subprocess.run([READER, path], capture_output=True, text=True, check=True).stdout)
    return [w for w in words if re.search(r"\w", w["text"])]


def size(slices):
    return slices[0].stop - slices[0].start, slices[1].stop - slices[1].start


def box_of(slices):
    return [slices[1].start, slices[0].start, slices[1].stop, slices[0].stop]


def extent(mask):
    """Returns the smallest box around everything in the mask."""
    return box_of(nd.find_objects(mask.astype(int))[0])


def grow(box, by, limit):
    return [max(0, int(box[0] - by)), max(0, int(box[1] - by)), min(limit[0], int(box[2] + by)), min(limit[1], int(box[3] + by))]


def union(boxes):
    lefts, tops, rights, bottoms = zip(*boxes)
    return [min(lefts), min(tops), max(rights), max(bottoms)]


def box_around(points):
    """Returns the smallest box around some points."""
    xs, ys = zip(*points)
    return [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]


def overlap(a, b):
    """The share of box a that lies in box b."""
    width, height = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return max(width, 0) * max(height, 0) / max(1, (a[2] - a[0]) * (a[3] - a[1]))


def has_corners(place):
    """Tells whether a place is a list of corners rather than a box."""
    return isinstance(place[0], list)


def paint(mask, places, value, origin=(0, 0), by=0):
    for place in places:
        if has_corners(place):
            area = Image.new("L", mask.shape[::-1])
            ImageDraw.Draw(area).polygon([(x - origin[0], y - origin[1]) for x, y in place], fill=1)
            mask[np.asarray(area) > 0] = value
            continue
        x0, y0, x1, y1 = place
        mask[max(0, y0 - origin[1] - by):max(0, y1 - origin[1] + by), max(0, x0 - origin[0] - by):max(0, x1 - origin[0] + by)] = value


def label_sums(values, labels, count):
    """Adds up the values of every labeled part. Index 0 is the background."""
    return np.concatenate([[0], nd.sum_labels(values, labels, range(1, count + 1))]) if count else np.zeros(1)
