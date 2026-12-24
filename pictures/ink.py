"""Takes the ink of a picture from its scan, and leaves dirt behind.

A small mark is hard to judge alone. It stays when it is close to other marks of the drawing,
when it is thin like an engraved line, or when another printing has a mark in the same place.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd

from page import INK, SQUARE, flatten, grow, label_sums, load, paint

WHITE = 222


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
            part = ours[top:bottom, left:right].ravel()
            if part.std() < 8:
                continue

            def fit(downs, acrosses):
                return max((np.corrcoef(part, theirs[top + pad + v:bottom + pad + v, left + pad + u:right + pad + u].ravel())[0, 1], v, u) for v in downs for u in acrosses)

            _, v, u = fit(range(-12, 13, 3), range(-12, 13, 3))
            score, v, u = fit(range(v - 2, v + 3), range(u - 2, u + 3))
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


def save(ink, path):
    """Saves black ink on a transparent background."""
    image = Image.fromarray(np.round(ink * 255).astype("uint8")).convert("P")
    image.putpalette([0] * 768)
    image.save(path, optimize=True, transparency=bytes(range(256)))
