"""Takes the ink of a picture from its scan, and leaves dirt behind.

A small mark is hard to judge alone. It stays when it is close to other marks of the drawing,
when it is thin like an engraved line, or when another printing has a mark in the same place.
"""
from itertools import product

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

from page import INK, SQUARE, box_around, extent, flatten, grow, label_sums, load, paint

WHITE, REACH = 222, 14


def even(gray, rect):
    """Fits a plane to the paper around the picture, so that dark drawings do not count as shade."""
    x0, y0, x1, y1 = rect
    paper = np.asarray(gray.resize((gray.width // 4, gray.height // 4), Image.BILINEAR).filter(ImageFilter.MaxFilter(9)), float)
    paper = paper[max(0, y0 // 4 - 15):y1 // 4 + 15, max(0, x0 // 4 - 15):x1 // 4 + 15]
    rows, columns = np.mgrid[:paper.shape[0], :paper.shape[1]]
    points = np.stack([np.ones(paper.size), columns.ravel() * 4 + max(0, x0 // 4 - 15) * 4, rows.ravel() * 4 + max(0, y0 // 4 - 15) * 4], 1)
    values = paper.ravel()
    bright = values > np.percentile(values, 40)
    for _ in range(12):
        plane = np.linalg.lstsq(points[bright], values[bright], rcond=None)[0]
        bright = values > points @ plane - 5
    rows, columns = np.mgrid[y0:y1, x0:x1]
    return np.clip(np.asarray(gray, float)[y0:y1, x0:x1] * 255 / (plane[0] + plane[1] * columns + plane[2] * rows), 0, 255)


def line_up(part, theirs, y, x, known=None):
    """Finds how far a part of the picture has to move to fit the other printing. Returns the agreement and the shift."""
    height, width = part.shape
    window = theirs[y - REACH:y + height + REACH, x - REACH:x + width + REACH]
    scores = cv2.matchTemplate(window.astype("float32"), part.astype("float32"), cv2.TM_CCOEFF_NORMED, mask=known)
    _, score, _, (across, down) = cv2.minMaxLoc(np.nan_to_num(scores, posinf=0))
    return score, down - REACH, across - REACH


def other_ink(other, rect, view):
    """Returns the ink of the other printing at every point of the picture, and where the two printings agree."""
    pad, block = 24, 48
    x0, y0, x1, y1 = rect
    height, width = y1 - y0, x1 - x0
    (a, b, c), (d, e, f) = other["matrix"]
    left, top = x0 - pad, y0 - pad
    page = Image.fromarray(flatten(load(other["scan"])).astype("float32"))
    laid = page.transform((width + 2 * pad, height + 2 * pad), Image.AFFINE, (a, b, a * left + b * top + c, d, e, d * left + e * top + f), Image.BICUBIC, fillcolor=255.)
    laid = 255 - np.clip(np.asarray(laid), 0, 255)
    theirs, ours = nd.gaussian_filter(laid, 1.2), nd.gaussian_filter(255 - view, 1.2)
    ink, agree = np.zeros((height, width)), np.zeros((height, width), bool)
    for y in range(0, height, block):
        for x in range(0, width, block):
            top, bottom, left, right = max(0, y - 30), min(height, y + block + 30), max(0, x - 30), min(width, x + block + 30)
            part = ours[top:bottom, left:right]
            if part.std() < 8:
                continue
            score, v, u = line_up(part, theirs, top + pad, left + pad)
            if score > .6:
                h, w = ink[y:y + block, x:x + block].shape
                ink[y:y + block, x:x + block] = laid[pad + y + v:pad + y + v + h, pad + x + u:pad + x + u + w]
                agree[y:y + block, x:x + block] = True
    return nd.gaussian_filter(ink, .8), agree


class OtherPrinting:
    """Looks up marks in the other printing, and lays it over the picture on the first question."""

    def __init__(self, other, rect, view):
        self.other, self.rect, self.view, self.found = other, rect, view, None

    def mark(self, y, x, alone=False):
        """Returns how dark the other printing is here, or None if it cannot tell."""
        if not self.other:
            return None
        if self.found is None:
            self.found = other_ink(self.other, self.rect, self.view)
        ink, agree = self.found
        if not agree[y, x]:
            return None
        top, left = max(0, y - 3), max(0, x - 3)
        near = ink[top:y + 4, left:x + 4]
        value = float(near.max() - np.percentile(ink[max(0, y - 9):y + 10, max(0, x - 9):x + 10], 25))
        if alone:
            row, column = np.unravel_index(near.argmax(), near.shape)
            row, column = row + top, column + left
            ring = [ink[np.clip(row + r, 0, ink.shape[0] - 1), np.clip(column + c, 0, ink.shape[1] - 1)]
                    for r, c in ((-5, 0), (5, 0), (0, -5), (0, 5), (-4, -4), (4, 4), (-4, 4), (4, -4))]
            return value if ink[row, column] - sorted(ring)[-2] > 12 else 0.
        return value


class Marks:
    """The connected marks of an image, with the measurements that tell dots from lines."""

    def __init__(self, ink):
        self.labels, self.count = nd.label(ink > .03, SQUARE)
        self.index = np.arange(1, self.count + 1)
        self.amount = label_sums(ink, self.labels, self.count)[1:]
        self.peak = np.asarray(nd.maximum(ink, self.labels, self.index)) if self.count else np.zeros(0)
        self.at = np.array(nd.center_of_mass(ink, self.labels, self.index)).astype(int).reshape(-1, 2) if self.count else np.zeros((0, 2), int)
        self.length = np.array([max(s[0].stop - s[0].start, s[1].stop - s[1].start) for s in nd.find_objects(self.labels)])

    def mask(self, chosen):
        return np.concatenate([[False], chosen])[self.labels]


def distance_to(mask):
    return nd.distance_transform_edt(~mask) if mask.any() else np.full(mask.shape, np.inf)


def lost_dots(outside, body, near_drawing, printing, k):
    """Finds dots that the mask left out although the drawing surrounds them and the other printing has them."""
    marks, found = Marks(outside), np.zeros_like(body)
    if not marks.count:
        return found
    clear = distance_to(marks.mask((marks.amount > 15 * k * k) | (marks.length > 12 * k))) > 8 * k
    reach = int(22 * k)
    dots = (marks.amount >= .8 * k * k) & (marks.amount <= 15 * k * k) & (marks.length <= 12 * k) & (marks.peak >= .3)
    for i in np.where(dots)[0]:
        y, x = marks.at[i]
        up, left = max(0, y - reach), max(0, x - reach)
        around = body[up:y, left:x], body[up:y, x:x + reach], body[y:y + reach, left:x], body[y:y + reach, x:x + reach]
        if clear[y, x] and near_drawing[y, x] and all(q.any() for q in around) and (printing.mark(y, x) or 0) > 30:
            found |= marks.labels == i + 1
    return found


def drop_dirt(ink, seen_by_model, near_drawing, kept_by_hand, printing, k):
    marks = Marks(ink)
    if not marks.count:
        return ink
    y, x = marks.at.T
    small, dot = marks.amount < 3 * k * k, marks.amount < 15 * k * k
    by_hand = kept_by_hand[y, x]
    crowd = np.zeros_like(ink)
    np.add.at(crowd, tuple(marks.at[dot & (marks.peak >= .15)].T), 1)
    window = int(31 * k) | 1
    neighbors = nd.uniform_filter(crowd, window)[y, x] * window * window
    gap = distance_to(marks.mask(~small))[y, x]
    thin = (marks.length >= 4 * k) & (marks.amount < .17 * marks.peak * marks.length ** 2) & (marks.peak >= .1) & (gap <= 12 * k)
    in_answer = np.asarray(nd.maximum(seen_by_model & (ink > .03), marks.labels, marks.index)) > 0
    drop = np.zeros(marks.count, bool)
    for i in np.where(~by_hand & ~thin)[0]:
        point = marks.at[i]
        if not small[i]:
            stray = not in_answer[i] and marks.amount[i] < 60 * k * k and neighbors[i] - dot[i] < 2
            drop[i] = stray and not (near_drawing[tuple(point)] and (printing.mark(*point) or 0) > 30)
        elif marks.peak[i] < .15:
            drop[i] = True
        elif neighbors[i] < 2.5:
            alone = gap[i] > 4 * k
            theirs = printing.mark(*point, alone)
            faint = marks.peak[i] < (.5 if alone else .3) if theirs is None else theirs < (30 if alone else 15)
            drop[i] = gap[i] > 8 * k or faint
    ink = np.where(marks.mask(drop), 0, ink)
    groups, count = nd.label(nd.uniform_filter((ink > .03).astype(float), 2 * int(12 * k) + 1) > 1e-6)
    ink[(label_sums(ink, groups, count) < 30 * k * k)[groups] & ~kept_by_hand] = 0
    return ink


def remove_specks(ink, boxes, rect):
    """Clears the marks that lie wholly inside the boxes, and leaves lines that run through them."""
    labels, _ = nd.label(ink > .3, SQUARE)
    spans = nd.find_objects(labels)
    for x0, y0, x1, y1 in boxes:
        x0, y0, x1, y1 = max(0, x0 - rect[0]), max(0, y0 - rect[1]), x1 - rect[0], y1 - rect[1]
        through = [i + 1 for i, s in enumerate(spans) if s[0].start < y0 or s[1].start < x0 or s[0].stop > y1 or s[1].stop > x1]
        area = np.zeros_like(ink, bool)
        area[y0:y1, x0:x1] = True
        ink[area & ~nd.binary_dilation(np.isin(labels, through), SQUARE)] = 0


def steady(ink, view, k):
    """Evens out the stripes that the white level leaves in finely ruled skies and seas, where the lines are only a few dots apart."""
    lines, area = (cv2.GaussianBlur(image.astype("float32"), (0, 0), 4 * k) for image in (ink, 1 - view / 255))
    ruled = np.where(lines > .05, np.clip((.65 - lines) / .25, 0, 1), 0).astype("float32")
    lost = area / np.maximum(lines, .05)
    usual = cv2.GaussianBlur(lost * ruled, (0, 0), 35 * k) / np.maximum(cv2.GaussianBlur(ruled, (0, 0), 35 * k), .001)
    return np.minimum(ink * (1 + ruled * (np.clip(lost / np.maximum(usual, .01), .8, 1.25) - 1)), 1)


def draw(gray, flat, rules, rect, mask, seen_by_model, picture, fix, k):
    """Returns the darkness of the finished picture, from 0 for paper to 1 for ink."""
    x0, y0, x1, y1 = rect
    view = even(gray, rect)
    page = flat.copy()
    page[y0:y1, x0:x1] = view
    black = np.percentile(page[(page < INK) & ~rules], 4)
    left, top, right, bottom = around = grow(rect, 40 * k, gray.size)
    outside = even(gray, around)
    blank = distance_to(outside < 205) > 9 * k
    blank[y0 - top:y1 - top, x0 - left:x1 - left] = False
    paper = outside[blank]
    white = max(WHITE, np.percentile(paper, .5)) if paper.size > 5000 else WHITE
    raw = 1 - np.clip((view - black) / (white - black), 0, 1)
    printing = OtherPrinting(picture.get("other"), rect, view)
    by_hand = np.zeros_like(mask)
    paint(by_hand, fix.get("restore", ()), True, (x0, y0), by=1)
    by_hand &= mask
    near_drawing = distance_to(raw * (seen_by_model & mask) > .3) < 8 * k
    body = nd.binary_dilation(raw * mask > .3, SQUARE)
    mask = mask | lost_dots(raw * ~mask, body, near_drawing, printing, k)
    ink = drop_dirt(raw * mask, seen_by_model, near_drawing, by_hand, printing, k)
    remove_specks(ink, fix.get("specks", ()), rect)
    return ink


def in_color(scan, rect, ink, whole, tinted, k):
    """Returns how much of the red, green, and blue light of the paper the picture takes away.

    It counts wherever there is ink, everywhere in the areas to restore, and in the tinted areas also where the color
    differs from the paper nearby, if that color touches real ink. A brown spot of old paper does not.
    """
    light = 1 - np.stack([even(band, rect) for band in Image.open(scan).convert("RGB").split()], 2) / 255
    shade, inked = light.max(2).astype("float32"), ink > .1
    paper = cv2.GaussianBlur(cv2.erode(cv2.GaussianBlur(shade, (0, 0), 6 * k), np.ones((round(80 * k),) * 2)), (0, 0), 20 * k)
    pale = tinted & (cv2.GaussianBlur(shade, (0, 0), 2 * k) - paper > .035)
    parts, count = nd.label(inked | pale, SQUARE)
    pale &= np.append(False, nd.maximum(ink, parts, range(1, count + 1)) > .5)[parts]
    return light * nd.binary_fill_holes(nd.binary_dilation(inked, SQUARE, iterations=3) | whole | pale)[..., None]


def lay_over(other, rect):
    """Returns the other printing in the place of the picture, from 0 for paper to 1 for ink."""
    x0, y0, x1, y1 = rect
    (a, b, c), (d, e, f) = other["matrix"]
    gray = load(other["scan"])
    left, top, right, bottom = place = grow(box_around([(a * x + b * y + c, d * x + e * y + f) for x in (x0, x1) for y in (y0, y1)]), 8, gray.size)
    view = even(gray, place)
    black = np.percentile(view[view < INK], 4)
    image = Image.fromarray((1 - (view - black) / (WHITE - black)).astype("float32"))
    matrix = a, b, a * x0 + b * y0 + c - left, d, e, d * x0 + e * y0 + f - top
    return np.asarray(image.transform((x1 - x0, y1 - y0), Image.AFFINE, matrix, Image.BICUBIC)).clip(max=1)


def area_of(corners, size, room):
    """Returns the box around the corners with some room, and which of its points lie between the corners."""
    area = Image.new("L", size)
    ImageDraw.Draw(area).polygon([tuple(c) for c in corners], fill=255)
    x0, y0, x1, y1 = box = grow(box_around(corners), room, size)
    return box, np.asarray(area)[y0:y1, x0:x1] > 0


def bare(ink, inside, k):
    """Tells whether the paper right around an area is empty."""
    return not (ink[nd.binary_dilation(inside, SQUARE, iterations=round(3 * k)) & ~inside] > .2).any()


def heal(ink, inside, k):
    """Takes lettering out of a color picture. The colors around its strokes run on across them, with the grain of the spot beside them."""
    x0, y0, x1, y1 = grow(extent(inside), 30 * k, ink.shape[1::-1])
    ink, inside = ink[y0:y1, x0:x1], inside[y0:y1, x0:x1]
    if bare(ink, inside, k):
        ink[inside] = 0
        return
    shade = np.round(cv2.GaussianBlur(ink.mean(2), (0, 0), .8) * 255).astype("uint8")
    contrast = cv2.absdiff(shade, cv2.medianBlur(shade, 2 * round(9 * k) + 1))
    left = nd.binary_dilation(nd.binary_fill_holes(inside & (contrast > .4 * np.percentile(contrast[inside], 99.5))), SQUARE, iterations=2)
    clean = np.repeat(~left[..., None], 3, 2).astype("float32")
    color = cv2.GaussianBlur(ink * clean, (0, 0), 2 * k) / np.maximum(cv2.GaussianBlur(clean, (0, 0), 2 * k), .001)
    grain = ink - color
    color = cv2.inpaint(np.round(color * 255).astype("uint8"), left.astype("uint8"), 4 * k, cv2.INPAINT_TELEA) / 255
    ink[left] = color[left]
    for by in product((0, 12, -12, 24, -24), repeat=2):
        beside = [round(step * k) for step in by]
        found = left & (np.roll(clean, beside, (0, 1))[..., 0] > 0)
        ink[found] = (color + np.roll(grain, beside, (0, 1)))[found].clip(0, 1)
        left &= ~found


def fill(ink, corners, dirty, k):
    """Covers the area between the corners in pieces, each copied from the nearby clean spot whose lines best continue the ones around it."""
    (x0, y0, x1, y1), inside = area_of(corners, ink.shape[1::-1], 230 * k)
    ink, dirty = ink[y0:y1, x0:x1], dirty[y0:y1, x0:x1].astype("float32")
    left, source, clean = nd.binary_dilation(inside, SQUARE), ink.copy(), ink.copy()
    first, top, last, bottom = extent(left)
    columns, rows = (np.array_split(np.arange(a, b), max(1, round((b - a) / (34 * k)))) for a, b in ((first, last), (top, bottom)))
    for down, across in product(rows, columns):
        part = np.zeros_like(left)
        part[down[0]:down[-1] + 1, across[0]:across[-1] + 1] = left[down[0]:down[-1] + 1, across[0]:across[-1] + 1]
        if not part.any():
            continue
        l, t, r, b = grow(extent(part), 14 * k, ink.shape[1::-1])
        ours, theirs = (nd.gaussian_filter(image, (.8, .8, 0)[:ink.ndim]).astype("float32") for image in (ink, source))
        around, new = ~left[t:b, l:r], 0
        clean[:] = ink
        clean[left] = 0
        if not bare(clean, part & inside, k):
            misfit = cv2.matchTemplate(theirs, ours[t:b, l:r], cv2.TM_SQDIFF, mask=around.astype("float32"))
            v, u = np.indices(misfit.shape)
            misfit += .01 * np.hypot(v - t, u - l)
            misfit[cv2.matchTemplate(dirty, part[t:b, l:r].astype("float32"), cv2.TM_CCORR) > .5] = np.inf
            v, u = np.unravel_index(misfit.argmin(), misfit.shape)
            new = source[v:v + b - t, u:u + r - l]
        edge = np.maximum(nd.gaussian_filter(part[t:b, l:r].astype("float32"), 1), part[t:b, l:r]).reshape(b - t, r - l, *ink.shape[2:] and [1])
        ink[t:b, l:r] = ink[t:b, l:r] * (1 - edge) + new * edge
        left &= ~part


def patch(ink, theirs, corners, k):
    """Replaces the area between the corners with the other printing, after matching the place and darkness of the lines around it."""
    (x0, y0, x1, y1), inside = area_of(corners, ink.shape[::-1], 40 * k)
    around = ~nd.binary_dilation(inside, SQUARE, iterations=3)
    ours, laid, down, across = nd.gaussian_filter(ink[y0:y1, x0:x1], 1), np.pad(theirs, REACH), 0, 0
    if ours[around].std() > .03:
        score, v, u = line_up(ours, nd.gaussian_filter(laid, 1), y0 + REACH, x0 + REACH, around.astype("float32"))
        down, across = (v, u) if score > .5 else (0, 0)
    new = np.clip(laid[y0 + REACH + down:y1 + REACH + down, x0 + REACH + across:x1 + REACH + across], 0, 1)
    new = np.minimum(new * np.clip(ink[y0:y1, x0:x1][around].mean() / max(new[around].mean(), .01), 1, 2), 1)
    edge = nd.gaussian_filter(inside.astype("float32"), 1)
    ink[y0:y1, x0:x1] = ink[y0:y1, x0:x1] * (1 - edge) + np.where(new < .1, 0, new) * edge


def save(ink, path):
    """Saves ink on a transparent background. Ink in color has three layers, which take away red, green, and blue light."""
    if ink.ndim == 3:
        cover = ink.max(2, keepdims=True)
        image = np.concatenate([1 - ink / np.maximum(cover, .001), cover], 2)
        return Image.fromarray(np.round(image * 255).astype("uint8")).save(path, optimize=True)
    image = Image.fromarray(np.round(ink * 255).astype("uint8")).convert("P")
    image.putpalette([0] * 768)
    image.save(path, optimize=True, transparency=bytes(range(256)))
