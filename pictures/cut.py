"""Cuts the pictures out of their scans: cut.py <folder> [--ask]

With --ask, an image model marks which parts of the page belong to each drawing. Without it, a picture that the model
has not seen is cut as a box, minus the words of the page. Either way, all of the finished ink comes from the scan.
The printed caption becomes a picture of its own.
Color plates are left out, because this makes black ink on a transparent background.
Repairs from the checker are read from answers*.jsonl in the folder.
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

import model
from align import align, darkness, warp
from ink import draw, save
from page import INK, SQUARE, box_of, find_rules, flatten, grow, label_sums, load, overlap, paint, scale, union

MARGIN, WIDER = 60, 120


def through(matrix, box):
    (a, b, c), (d, e, f) = matrix
    corners = [(a * x + b * y + c, d * x + e * y + f) for x in box[::2] for y in box[1::2]]
    xs, ys = zip(*corners)
    return [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))]


def swap(picture):
    """Takes the picture from the other printing, and keeps the first scan for comparison."""
    other = picture["other"]
    a, b = np.array(other["matrix"])[:, :2], np.array(other["matrix"])[:, 2:]
    back = np.hstack([np.linalg.inv(a), -np.linalg.inv(a) @ b]).tolist()
    return dict(picture, scan=other["scan"], ppi=other["ppi"], rect=through(other["matrix"], picture["rect"]),
                text=[through(other["matrix"], t) for t in picture["text"]], other={"scan": picture["scan"], "ppi": picture["ppi"], "matrix": back})


def drawn_by_model(answer, folder, ink, crop, rect, text):
    """Returns how well the model's drawing fits the scan, and its darkness at every point of the crop."""
    image = np.asarray(Image.open(folder / answer["answer"]).convert("RGBA"), float)
    image = (255 - image[..., :3].mean(-1)) * image[..., 3] / 255
    known = np.zeros_like(ink)
    paint(known, [rect], 1, crop[:2], by=4)
    paint(known, text, 0, crop[:2], by=4)
    zoom = answer["at"][2] / (crop[2] - crop[0])
    place = align(ink * known, image, zoom)
    if place[0] < 0:
        return 0, np.zeros_like(ink)
    drawn = warp(image, place, ink.shape[::-1])
    near, count = nd.label(nd.binary_dilation(drawn > 65, np.ones((19, 19))), SQUARE)
    theirs, ours = nd.gaussian_filter(drawn, 1.5), nd.gaussian_filter(ink, 1.5)
    for i, s in enumerate(nd.find_objects(near), 1):
        part = near[s] == i
        a, b = theirs[s][part], ours[s][part]
        if a.std() < 1 or b.std() < 1 or np.corrcoef(a, b)[0, 1] < .45:
            drawn[s][part] = 0
    return place[0], drawn


def cut(folder, scan, pictures, everything, asked):
    """Cuts the pictures of one page, and returns them with the place of the finished picture on the scan."""
    gray, k = load(scan), scale(pictures[0]["ppi"])
    flat = flatten(gray)
    rules = find_rules(flat < INK, k)
    lines, _ = nd.label(rules, SQUARE)
    out = []
    for picture in pictures:
        fix, rect = picture["fix"], picture["fix"].get("rect", picture["rect"])
        margin = MARGIN * k
        fits = [a for a in asked if a["scan"] == scan and overlap(grow(rect, margin / 3, gray.size), a["crop"]) == 1]
        best = (0, None)
        for answer in fits if "rect" not in fix else ():
            left, top, right, bottom = answer["crop"]
            ink = darkness(np.asarray(gray, float)[top:bottom, left:right])
            fit, drawn = drawn_by_model(answer, folder / "model", ink, answer["crop"], rect, picture["text"])
            best = max(best, (fit, (answer["crop"], drawn)), key=lambda b: b[0])
        fit, warnings, boxed = best[0], [], best[0] < .45
        if boxed:
            crop = grow(rect, 8 * k, gray.size)
            left, top, right, bottom = crop
            drawn = darkness(np.asarray(gray, float)[top:bottom, left:right])
            if fits and "rect" not in fix:
                warnings.append("the model's drawing does not fit")
        else:
            crop, drawn = best[1]
            left, top, right, bottom = crop
        seen = nd.binary_dilation(drawn > 65, SQUARE, iterations=2)
        mask = nd.binary_fill_holes(seen)
        if boxed:
            mask[:] = True
            paint(mask, picture["text"], False, crop[:2], by=round(4 * k))
        paint(mask, [p["rect"] for p in everything if p["id"] != picture["id"] and overlap(p["rect"], rect) < .5], False, crop[:2], by=8)
        beyond = [i for i, s in enumerate(nd.find_objects(lines), 1)
                  if s[0].start < rect[1] - 40 * k or s[0].stop > rect[3] + 40 * k or s[1].start < rect[0] - 40 * k or s[1].stop > rect[2] + 40 * k]
        mask &= ~np.isin(lines[top:bottom, left:right], beyond)
        dark = flat[top:bottom, left:right] < 150
        words = np.zeros_like(mask)
        paint(words, picture["text"], True, crop[:2], by=2)
        labels, count = nd.label(dark & mask, SQUARE)
        sizes = label_sums(dark & mask, labels, count)
        wordy = (label_sums(words & dark & mask, labels, count) > .6 * np.maximum(sizes, 1))[labels]
        mask &= ~nd.binary_dilation(wordy, SQUARE, iterations=round(3 * k))
        paint(mask, fix.get("restore", ()), True, crop[:2], by=1)
        paint(mask, fix.get("erase", ()), False, crop[:2])
        ink = draw(gray, flat, rules, crop, mask, seen, picture, fix, k)
        if not (ink > .1).any():
            out.append(dict(picture, warnings=["empty"], touches=""))
            continue
        bounds = box_of(nd.find_objects((ink > .1).astype(int))[0])
        sides = zip("ltrb", (bounds[0], bounds[1], right - left - bounds[2], bottom - top - bounds[3]), (left, top, gray.width - right, gray.height - bottom))
        touches = "" if boxed else "".join(side for side, gap, beyond_crop in sides if gap < 3 and beyond_crop)
        x0, y0, x1, y1 = grow(bounds, 6, ink.shape[::-1])
        ink, place = ink[y0:y1, x0:x1], [x0 + left, y0 + top, x1 + left, y1 + top]
        save(ink, folder / "cut" / f"{picture['id']}.png")
        invented = ((drawn > 120) & (flat[top:bottom, left:right] > 195) & ~nd.binary_dilation(dark, SQUARE, iterations=2) & mask).sum()
        if not boxed and (fit < .8 or invented > .02 * (mask & (drawn > 120)).sum()):
            warnings.append("the model's drawing fits poorly")
        if touches:
            warnings.append("touches the edge of the crop")
        if not picture["caption"]:
            warnings.append("no caption")
        source = {key: picture[key] for key in ("scan", "turned", "ppi", "text", "other") if key in picture}
        out.append(dict(picture, warnings=warnings, touches=touches, crop=crop, source=dict(source, rect=place), fit=round(fit, 3)))
    return out


def cut_captions(folder, scan, pictures):
    """Cuts the printed captions of one page, and returns their places on the scan."""
    gray, k = load(scan), scale(pictures[0]["ppi"])
    flat = flatten(gray)
    places = {}
    for picture in pictures:
        lines = [grow(line["box"], 6 * k, gray.size) for line in picture["caption"]]
        x0, y0, x1, y1 = places[picture["id"]] = union(lines)
        mask = np.zeros((y1 - y0, x1 - x0), bool)
        paint(mask, lines, True, (x0, y0))
        paint(mask, picture["fix"].get("erase", ()), False, (x0, y0))
        ink = draw(gray, flat, np.zeros(flat.shape, bool), (x0, y0, x1, y1), mask, mask, {}, {"restore": lines}, k)
        save(ink, folder / "cut" / f"{picture['id']}-caption.png")
    return places


def by_scan(pictures):
    pages = {}
    for picture in pictures:
        pages.setdefault(picture["scan"], []).append(picture)
    return pages


def run(folder, asking):
    record = folder / "pictures.json"
    originals = json.loads(record.read_text())
    checked = {a["id"]: a for f in sorted(folder.glob("answers*.jsonl")) for a in map(json.loads, f.read_text().splitlines())}
    fixes = {i: a.get("fix", {}) for i, a in checked.items()}
    for p in originals:
        p["caption"] = checked.get(p["id"], {}).get("caption", p["caption"])
        p["text"] += [line["box"] for line in p["caption"] if line["box"] not in p["text"]]
        if "turned" in p and not Path(p["scan"]).exists():
            Path(p["scan"]).parent.mkdir(exist_ok=True)
            Image.open(p["turned"]["scan"]).rotate(p["turned"]["degrees"], expand=True).save(p["scan"])
    pictures = [dict(p, fix=fixes.get(p["id"], {})) for p in originals if not p["color"] and checked.get(p["id"], {}).get("verdict") != "drop"]
    pictures = [swap(p) if p["fix"].get("other") else p for p in pictures]
    (folder / "cut").mkdir(exist_ok=True)
    todo, done = pictures, {}
    for attempt in range(3):
        if asking:
            asked = model.answers(folder / "model")
            crops = []
            for p in todo:
                size = load(p["scan"]).size
                margin = MARGIN * scale(p["ppi"])
                crop = p.get("wider") or grow(p["rect"], margin, size)
                if "rect" not in p["fix"] and not any(a["scan"] == p["scan"] and overlap(crop, a["crop"]) == 1 for a in asked):
                    crops.append((p["scan"], crop))
            if crops:
                model.ask_about(crops, folder / "model")
        asked = model.answers(folder / "model")
        everything = by_scan(pictures)
        with ProcessPoolExecutor(10) as pool:
            jobs = [pool.submit(cut, folder, scan, page, everything[scan], asked) for scan, page in by_scan(todo).items()]
            results = [p for job in jobs for p in job.result()]
        done |= {p["id"]: p for p in results}
        todo = []
        for p in results if asking else ():
            if p["touches"]:
                l, t, r, b = p["crop"]
                by, size = WIDER * scale(p["ppi"]), load(p["scan"]).size
                wider = [l - by * ("l" in p["touches"]), t - by * ("t" in p["touches"]), r + by * ("r" in p["touches"]), b + by * ("b" in p["touches"])]
                todo.append(dict(p, wider=grow(wider, 0, size)))
        if not todo:
            break
    with ProcessPoolExecutor(10) as pool:
        jobs = [pool.submit(cut_captions, folder, scan, page) for scan, page in by_scan([dict(p, fix=fixes.get(p["id"], {})) for p in originals if p["caption"]]).items()]
        places = {i: place for job in jobs for i, place in job.result().items()}
    for p in originals:
        p.pop("source", None)
        p["captionRect"] = places.get(p["id"])
        if p["id"] in done:
            p.update({key: done[p["id"]][key] for key in ("source", "fit", "warnings") if key in done[p["id"]]})
            print(p["id"], p.get("fit"), ", ".join(p["warnings"]))
    record.write_text(json.dumps(originals, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ask", action="store_true", help="send new pictures to the image model, which costs money")
    args = parser.parse_args()
    run(args.folder, args.ask)
