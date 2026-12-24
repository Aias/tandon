"""Finds the same pictures in another printing: match.py <folder> --ppi <resolution> <scan> [<scan> ...]"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

PPI = 110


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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ppi", type=int, required=True)
    parser.add_argument("scans", nargs="+")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    pictures = json.loads((args.folder / "pictures.json").read_text())
    with ThreadPoolExecutor(6) as pool:
        scans = [str(Path(s).resolve()) for s in args.scans]
        pages = {s: f for s, f in zip(scans, pool.map(lambda s: features(cv2.imread(s, 0), args.ppi), scans)) if f}
        for picture, (agree, other) in zip(pictures, pool.map(lambda p: place(p, pages, args.ppi), pictures)):
            picture.pop("other", None)
            if agree >= 14:
                picture["other"] = other
            print(picture["id"], agree, Path(other["scan"]).name if agree >= 14 else "not found")
    (args.folder / "pictures.json").write_text(json.dumps(pictures, ensure_ascii=False, indent=1))
