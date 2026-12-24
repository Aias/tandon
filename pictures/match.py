"""Finds the same pictures in another printing: match.py <folder> --ppi <resolution> <scan> [<scan> ...]"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from page import save_list

PPI, SMALL = 110, 60


def features(image, ppi):
    small = cv2.resize(image, None, fx=PPI / ppi, fy=PPI / ppi, interpolation=cv2.INTER_AREA)
    points, marks = cv2.SIFT_create(nfeatures=1500, contrastThreshold=.03).detectAndCompute(small, None)
    if len(points) < 10:
        return None
    marks = np.sqrt(marks / (marks.sum(1, keepdims=True) + 1e-6)).astype("float32")
    return np.float32([p.pt for p in points]) * ppi / PPI, marks


def place(picture, pages, pages_ppi):
    """Lays the picture over each page and returns the page where most points agree."""
    x0, y0, x1, y1 = picture["rect"]
    found = features(cv2.imread(picture["scan"], 0)[y0:y1, x0:x1], picture["ppi"])
    best = (0, None)
    for scan, page in pages.items() if found else ():
        pairs = [m for m in cv2.BFMatcher().knnMatch(found[1], page[1], k=2) if len(m) == 2 and m[0].distance < .8 * m[1].distance]
        if len(pairs) < 10:
            continue
        here = found[0][[m[0].queryIdx for m in pairs]] + [x0, y0]
        there = page[0][[m[0].trainIdx for m in pairs]]
        matrix, agree = cv2.estimateAffinePartial2D(here, there, ransacReprojThreshold=4 * pages_ppi / PPI, maxIters=5000)
        if matrix is not None and .5 < np.hypot(*matrix[:, 0]) * picture["ppi"] / pages_ppi < 2:
            best = max(best, (int(agree.sum()), {"scan": scan, "ppi": pages_ppi, "matrix": matrix.round(5).tolist()}), key=lambda b: b[0])
    return best


def slide(picture, scans, pages_ppi, scale):
    """Slides the picture over each page, for plain outlines that have too few points to match."""
    def shrink(image, by):
        return cv2.GaussianBlur(cv2.resize(image, None, fx=by, fy=by, interpolation=cv2.INTER_AREA).astype("float32"), (0, 0), 1)

    x0, y0, x1, y1 = picture["rect"]
    drawing, best = cv2.imread(picture["scan"], 0)[y0:y1, x0:x1], (0, None)
    turned = []
    for size in np.arange(.96, 1.05, .02) * scale * SMALL / pages_ppi:
        small = shrink(drawing, size)
        height, width = small.shape
        for degrees in np.arange(-1.5, 1.6, .5):
            turn = cv2.getRotationMatrix2D((width / 2, height / 2), degrees, 1)
            back = turn @ np.float64([[size, 0, -size * x0], [0, size, -size * y0], [0, 0, 1]])
            turned.append((cv2.warpAffine(small, turn, (width, height), borderValue=float(np.median(small))), back))
    for scan in scans:
        page = shrink(cv2.imread(scan, 0), SMALL / pages_ppi)
        for small, matrix in turned:
            if all(np.less(small.shape, page.shape)):
                _, score, _, corner = cv2.minMaxLoc(cv2.matchTemplate(page, small, cv2.TM_CCOEFF_NORMED))
                if score > best[0]:
                    placed = (matrix + [[0, 0, corner[0]], [0, 0, corner[1]]]) * pages_ppi / SMALL
                    best = score, {"scan": scan, "ppi": pages_ppi, "matrix": placed.round(5).tolist()}
    return best


def slide_missing(pictures, scans, pages_ppi, pool):
    """Looks for the pictures without a match on the pages between their neighbors."""
    found = [(i, scans.index(p["other"]["scan"]), np.hypot(*p["other"]["matrix"][0][:2])) for i, p in enumerate(pictures) if "other" in p]
    scale = np.median([f[2] for f in found])

    def look(i):
        near = [page for _, page, _ in sorted(found, key=lambda f: abs(f[0] - i))[:6]]
        return i, *slide(pictures[i], scans[max(0, min(near) - 4):max(near) + 5], pages_ppi, scale)

    for i, score, other in pool.map(look, [i for i, p in enumerate(pictures) if "other" not in p]):
        if score > .85:
            pictures[i]["other"] = other
        print(pictures[i]["id"], round(score, 2), Path(other["scan"]).name if score > .85 else "not found")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ppi", type=int, required=True)
    parser.add_argument("scans", nargs="+")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    pictures = json.loads((args.folder / "pictures.json").read_text())
    with ThreadPoolExecutor(10) as pool:
        pages = {s: f for s, f in zip(args.scans, pool.map(lambda s: features(cv2.imread(s, 0), args.ppi), args.scans)) if f}
        for picture, (agree, other) in zip(pictures, pool.map(lambda p: place(p, pages, args.ppi), pictures)):
            picture.pop("other", None)
            if agree >= 20:
                picture["other"] = other
                print(picture["id"], agree, Path(other["scan"]).name)
        slide_missing(pictures, args.scans, args.ppi, pool)
    save_list(pictures, args.folder / "pictures.json")
