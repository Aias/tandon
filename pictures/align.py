"""Lines up the image model's answer with the scan it was made from."""
import numpy as np
from PIL import Image, ImageFilter
from scipy import fft
from scipy import ndimage as nd

from page import box_of


def darkness(gray):
    return 255 - np.clip(gray * 255 / np.percentile(gray, 85), 0, 255)


def shrink(array, by, sx=1., sy=1.):
    image = Image.fromarray(np.clip(array, 0, 255).astype("uint8"))
    if by > 1:
        image = image.filter(ImageFilter.GaussianBlur(by * .5))
    width, height = max(6, round(image.width * sx / by)), max(6, round(image.height * sy / by))
    return np.asarray(image.resize((width, height), Image.BICUBIC), float)


def correlate(part, whole):
    """Slides the part over the whole and returns the best agreement with its row and column."""
    part = part - part.mean()
    h, w = part.shape
    full = [fft.next_fast_len(side, real=True) for side in whole.shape]
    product = fft.irfft2(fft.rfft2(whole, full) * np.conj(fft.rfft2(part, full)), full)[:whole.shape[0] - h + 1, :whole.shape[1] - w + 1]
    sums, squares = (np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1) for a in (whole, whole * whole))
    window = lambda a: a[h:, w:] - a[:-h, w:] - a[h:, :-w] + a[:-h, :-w]
    spread = window(squares) - window(sums) ** 2 / (h * w)
    score = product / np.sqrt(np.maximum(spread, 1e-6) * (part * part).sum())
    row, column = np.unravel_index(score.argmax(), score.shape)
    return float(score[row, column]), row, column


def search(part, whole, by, x, y, reach, scales):
    """Tries the part at each scale near one place. Returns agreement, scales, and the new place."""
    best = (-1.,)
    if reach is None:
        x = y = 0
        window = whole
    else:
        x, y = int(max(0, x - reach)), int(max(0, y - reach))
        height, width = (int(part.shape[i] * scales[0][1 - i] * 1.06) + 2 * reach for i in (0, 1))
        window = whole[y:y + height, x:x + width]
    small = shrink(window, by)
    for sx, sy in scales:
        tried = shrink(part, by, sx, sy)
        if tried.shape[0] <= small.shape[0] and tried.shape[1] <= small.shape[1]:
            score, row, column = correlate(tried, small)
            best = max(best, (score, sx, sy, x + column * by, y + row * by))
    return best


def align(ink, answer, zoom):
    """Returns the agreement and the scale and shift that take a point of the scan to the answer."""
    left, top, right, bottom = box_of(nd.find_objects((ink > 0).astype(int))[0])
    part = ink[top:bottom, left:right]
    best = search(part, answer, 8, 0, 0, None, [(s, s) for s in zoom * np.arange(.7, 1.8, .02)])
    for by, step, count, reach in ((3, .006, 8, 30), (2, .002, 5, 10), (1, .0008, 4, 6)):
        for axis in (0, 1, 0, 1):
            if best[0] < 0:
                return best
            _, sx, sy, x, y = best
            steps = step * np.arange(-count, count + 1)
            best = search(part, answer, by, x, y, reach, [(sx + d, sy) if axis == 0 else (sx, sy + d) for d in steps])
    score, sx, sy, x, y = best
    return score, sx, sy, x - left * sx, y - top * sy


def warp(answer, place, size):
    _, sx, sy, x, y = place
    image = Image.fromarray(answer.astype("float32"))
    return np.array(image.transform(size, Image.AFFINE, (sx, 0, x + (sx - 1) / 2, 0, sy, y + (sy - 1) / 2), Image.BICUBIC, fillcolor=0.))
