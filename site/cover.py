"""Makes the cover, the browser icon, the bookplate, and the marbled paper from the scans of the two bindings, and saves them in book/cover.

uv run site/cover.py

Nano Banana 3 separated the gold stamp from the cloth and the ink of the bookplate from its paper. Its two answers, in
work/en/cover, only decide which dots belong to the picture. The gold and the ink come from the scan.
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as nd

ROOT = Path(__file__).parent.parent
SCANS, ANSWERS, FOLDER = ROOT / "work/scans/original", ROOT / "work/en/cover", ROOT / "book/cover"
NAVY, DEEP = np.array([24, 59, 102]) / 255, np.array([12, 31, 56]) / 255
GRAY = np.array([.3, .59, .11])


def scan(name):
    return np.asarray(Image.open(SCANS / f"{name}.jp2").convert("RGB")).astype("float32") / 255


def answer(name):
    return np.asarray(Image.open(ANSWERS / f"{name}-answer.webp").convert("L")) / 255


def save(name, color, alpha=None, width=None, turn=0, smaller=()):
    """Saves a picture, cropped to what can be seen of it, and any smaller copies for smaller screens."""
    image = Image.fromarray((np.clip(color if alpha is None else np.dstack([color, alpha]), 0, 1) * 255).round().astype("uint8"))
    image = image.crop(image.getbbox()).rotate(turn, expand=True)
    for size, file in [(width, name), *((size, f"{name}-{size}") for size in smaller)]:
        image.resize((size, round(image.height * size / image.width)), Image.LANCZOS).save(FOLDER / f"{file}.avif", quality=70, max_threads=1)


def stamp(cover):
    """The stamp is crooked on the cover, by 1.02° at the top and 0.27° at the bottom, measured on its water lines."""
    size, zoom = 1200, 2
    y, x = np.mgrid[0:size * zoom, 0:size * zoom].astype("float32") / zoom
    tilt, lean = np.radians(.75 * (y - 130) / 880 - 1.02), np.radians(-.62)
    place = np.dstack([520 + x - lean * (y - size / 2), 1130 + y + tilt * (x - size / 2)]).astype("float32")
    straight = cv2.remap(cover, place, None, cv2.INTER_CUBIC)
    gold, seen = answer("stamp"), np.clip((straight[..., 1] - .36 * straight[..., 0] - .1) / .3, 0, 1)
    alpha = .5 * gold + .5 * np.clip(seen * 1.3, 0, 1) * nd.gaussian_filter(nd.binary_dilation(gold > .5).astype(float), .8)
    # The thinnest lines are tinted by the cloth, so each dot takes the hue of the broad gold around it.
    pure = ((gold > .5) & (seen > .9)).astype("float32")
    hue = np.dstack([nd.gaussian_filter(straight[..., i] * pure, 40) for i in range(3)]) / (nd.gaussian_filter(pure, 40) + 1e-6)[..., None]
    light = np.clip(nd.maximum_filter(straight @ GRAY, 3), .45, 1) / np.maximum(hue @ GRAY, .2)
    save("stamp", hue * light[..., None], np.where(alpha > .02, alpha, 0), 1100, smaller=[600, 900])


def icon():
    """Lays the stamp on the navy. Its gold is stronger here, because thin lines fade into the navy at the size of a browser tab."""
    stamp, icons = Image.open(FOLDER / "stamp.avif"), []
    for size in (96, 48, 32, 16):
        gold = ImageOps.pad(stamp, (size, size), Image.LANCZOS)
        gold.putalpha(gold.getchannel("A").point(lambda seen: min(seen * 1.5, 255)))
        icons.append(Image.new("RGBA", gold.size, tuple((NAVY * 255).round().astype(int))))
        icons[-1].alpha_composite(gold)
    icons[0].save(FOLDER / "favicon.ico", sizes=[icon.size for icon in icons], append_images=icons[1:])


def bookplate(page):
    """The corners are those of the printed border."""
    corners = np.float32([(531.3, 865.8), (1945, 878.3), (1910.9, 2807.2), (501, 2771)])
    border = np.float32([(64.5, 60), (2182.5, 60), (2182.5, 2936), (64.5, 2936)])
    straight = cv2.warpPerspective(page, cv2.getPerspectiveTransform(corners, border), (2247, 2996), flags=cv2.INTER_CUBIC) @ GRAY
    printed = 1 - answer("bookplate")
    paper = nd.gaussian_filter(np.where(printed < .1, straight, 0), 30) / (nd.gaussian_filter((printed < .1).astype(float), 30) + 1e-6)
    ink = np.clip((.94 - straight / np.maximum(paper, .3)) / .6, 0, 1) * np.clip(nd.gaussian_filter(nd.binary_dilation(printed > .4).astype(float), .8), 0, 1)
    save("bookplate", np.full((*ink.shape, 3), (.11, .1, .09)), ink, 1000, smaller=[600, 800])


def relief(page):
    """The light and dark of a surface, without its color or stains and equally strong everywhere."""
    gray = page @ GRAY
    bumps = nd.gaussian_filter(gray, 1) / nd.gaussian_filter(gray, 45) - 1
    return np.clip(bumps / np.sqrt(nd.gaussian_filter(bumps ** 2, 120)), -3, 3)


def dye(color, bumps, depth):
    return color * (1 + depth * bumps[..., None])


def cloth(cover):
    """Saves a piece of the cloth that repeats without a seam, and the embossed frame, upright and turned on its side."""
    bumps, lap = relief(cover), 90
    piece, fade = bumps[2420:3305, 420:1717].copy(), np.sqrt(np.linspace(0, 1, lap))
    for _ in ("across", "down"):
        piece[:, :lap] = piece[:, :lap] * fade + piece[:, -lap:] * fade[::-1]
        piece = piece[:, :-lap].T
    save("cloth", dye(NAVY, piece, .13), width=966)
    frame = nd.gaussian_filter(bumps[12:3636, 45:2195], 1.2)
    y, x = (np.minimum(side, side.max() - side) for side in np.indices(frame.shape))
    border, shells = np.minimum(x, y) < 168, (np.maximum(x, y) < 345) & (x + y < 600)
    seen = nd.gaussian_filter((border | shells).astype(float), 9)
    save("frame-tall", dye(NAVY, frame, .21), seen, 1075)
    save("frame-wide", dye(NAVY, frame, .21), seen, 2247, turn=90)


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    cover = scan("en/worldofsea00moqu_0001")
    stamp(cover)
    icon()
    cloth(cover)
    bookplate(scan("en/worldofsea00moqu_0002"))
    save("endpaper", dye(DEEP, relief(scan("en/worldofsea00moqu_0003"))[60:-60, 60:-20], .06), width=1400)
    save("marbled-paper", scan("fr-mbl/lemondedelamer00fr_0003")[60:2560, 470:1720], width=2500, turn=90)
