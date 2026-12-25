"""Cuts each page scan in two between printed lines, so that a model can read the text at full size.

uv run text/pieces.py work/scans/original/en/worldofsea00moqu_{0049..0068}.jp2 work/en/text/pieces
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

EDGE, GAP = .04, 6


def cut(scan, folder):
    page = Image.open(scan)
    page = page.crop((round(page.width * EDGE), 0, round(page.width * (1 - EDGE)), page.height))
    gray = np.asarray(page.convert("L")).astype("float32")
    ink = gray < .65 * nd.uniform_filter(nd.maximum_filter(gray, 25), 75)
    blank = nd.minimum_filter1d((ink[:, page.width // 8:-page.width // 8].sum(1) < 3).astype("uint8"), 2 * GAP + 1)
    rows = np.flatnonzero(blank)
    middle = int(rows[np.abs(rows - page.height / 2).argmin()])
    for number, (top, bottom) in enumerate(((0, middle), (middle, page.height)), 1):
        page.crop((0, top, page.width, bottom)).save(folder / f"{Path(scan).stem}-{number}.png")
    return middle


if __name__ == "__main__":
    *scans, folder = sys.argv[1:]
    Path(folder).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor() as pool:
        for scan, middle in zip(scans, pool.map(cut, scans, [Path(folder)] * len(scans))):
            print(Path(scan).stem, middle)
