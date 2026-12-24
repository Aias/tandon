"""Cuts the pictures out of their scans: cut.py <folder> [--ask]

With --ask, an image model marks which parts of the page belong to each drawing. Without it, a picture that the model
has not seen is cut as a box, minus the words of the page. Either way, all of the finished ink comes from the scan.
The printed caption becomes a picture of its own, and a picture with signatures or labels is also saved without them.
Color pictures come out in the colors of their inks, without the tint of the paper.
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
from ink import area_of, bare, draw, even, fill, heal, in_color, lay_over, patch, save, steady
from page import INK, SQUARE, box_around, extent, find_rules, flatten, grow, has_corners, label_sums, load, overlap, paint, save_list, scale, union

MARGIN, WIDER = 60, 120
DIRT = "erase", "specks", "borrow", "fill"


def swap(picture):
    """Takes the picture from the other printing, and keeps the first scan for comparison."""
    other, fix = picture["other"], {key: value for key, value in picture["fix"].items() if key not in DIRT} | picture["fix"]["other"]
    a, b = np.array(other["matrix"])[:, :2], np.array(other["matrix"])[:, 2:]
    back = np.hstack([np.linalg.inv(a), -np.linalg.inv(a) @ b]).tolist()

    def points(corners):
        return (np.array(corners) @ a.T + b.T).round(1).tolist()

    def boxes(places):
        return [points(place) if has_corners(place) else box_around(points([(x, y) for x in place[::2] for y in place[1::2]])) for place in places]

    fix |= {key: boxes(fix[key]) for key in ("restore", "tint", *DIRT) if key in fix}
    if "rect" in fix:
        fix["rect"] = boxes([fix["rect"]])[0]
    return dict(picture, scan=other["scan"], ppi=other["ppi"], rect=boxes([picture["rect"]])[0], text=[], fix=fix,
                lettering=[dict(piece, corners=points(piece["corners"])) for piece in picture["lettering"]],
                other={"scan": picture["scan"], "ppi": picture["ppi"], "matrix": back})


def with_and_without(ink, picture, crop, k):
    """Repairs the picture, and returns it with its signatures and labels and without them.

    The lines behind the lettering come from the other printing, or from beside the lettering if that one has it too.
    """
    def inside(corners):
        return (np.array(corners) - crop[:2]).tolist()

    pieces = [(inside(piece["corners"]), piece.get("fill")) for piece in picture["lettering"]]
    from_other, from_beside = ([inside([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) for x0, y0, x1, y1 in picture["fix"].get(key, ())] for key in ("borrow", "fill"))
    theirs = lay_over(picture["other"], crop) if from_other or not all(copied for _, copied in pieces) else None
    for corners in from_other:
        patch(ink, theirs, corners, k)
    dirty = np.any([area_of(corners, ink.shape[1::-1], max(ink.shape))[1] for corners in [*from_other, *from_beside, *(corners for corners, _ in pieces)]], 0)
    for corners in from_beside:
        fill(ink, corners, dirty, k)
    lettered, plain = ink.copy(), ink.copy()
    for corners, copied in pieces:
        if picture["color"]:
            heal(plain, area_of(corners, ink.shape[1::-1], max(ink.shape))[1], k)
        elif copied or "other" in picture["fix"] and bare(plain, area_of(corners, ink.shape[1::-1], max(ink.shape))[1], k):
            fill(plain, corners, dirty, k)
        else:
            patch(plain if "other" in picture["fix"] else lettered, theirs, corners, k)
    return lettered, plain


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
        fix, signed = picture["fix"], [box_around(piece["corners"]) for piece in picture["lettering"]]
        area = fix.get("rect", picture["rect"])
        rect = union([box_around(area) if has_corners(area) else area, *signed])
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
            mask[:] = not has_corners(area)
            paint(mask, [area], True, crop[:2])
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
        ink = draw(gray, flat, rules, crop, mask, seen, picture, dict(fix, restore=fix.get("restore", []) + signed), k)
        if not (ink > .1).any():
            out.append(dict(picture, warnings=["empty"], touches=""))
            continue
        if picture["color"]:
            whole, tinted = np.zeros((2, *mask.shape), bool)
            paint(whole, fix.get("restore", ()), True, crop[:2])
            paint(tinted, fix.get("tint", ()), True, crop[:2])
            ink = in_color(scan, crop, ink, whole & mask, tinted & mask, k)
        else:
            ink = steady(ink, even(gray, crop), k)
        ink, plain = with_and_without(ink, picture, crop, k)
        bounds = extent(np.maximum(ink, plain) > .1)
        sides = zip("ltrb", (bounds[0], bounds[1], right - left - bounds[2], bottom - top - bounds[3]), (left, top, gray.width - right, gray.height - bottom))
        touches = "" if boxed else "".join(side for side, gap, beyond_crop in sides if gap < 3 and beyond_crop)
        x0, y0, x1, y1 = grow(bounds, 6, ink.shape[1::-1])
        place = [x0 + left, y0 + top, x1 + left, y1 + top]
        save(ink[y0:y1, x0:x1], folder / "cut" / f"{picture['id']}.png")
        if signed:
            save(plain[y0:y1, x0:x1], folder / "cut" / f"{picture['id']}-plain.png")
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
    checked = {a["id"]: a for f in sorted(folder.glob("answers*.jsonl")) for a in map(json.loads, f.read_text().splitlines())}
    verdicts = {i: a["verdict"] for i, a in checked.items()}
    originals = [p for p in json.loads((folder / "pictures.json").read_text()) if verdicts.get(p["id"]) != "drop"]
    fixes = {i: a.get("fix", {}) for i, a in checked.items()}
    for p in originals:
        p |= {key: checked[p["id"]][key] for key in ("caption", "match") if key in checked.get(p["id"], {})}
        p["text"] += [line["box"] for line in p["caption"] if line["box"] not in p["text"]]
        if "turned" in p and not Path(p["scan"]).exists():
            Path(p["scan"]).parent.mkdir(exist_ok=True)
            Image.open(p["turned"]["scan"]).rotate(p["turned"]["degrees"], expand=True).save(p["scan"])
    pictures = [dict(p, fix=fixes.get(p["id"], {}), lettering=checked.get(p["id"], {}).get("lettering", [])) for p in originals if verdicts.get(p["id"]) != "same"]
    pictures = [swap(p) if "other" in p["fix"] else p for p in pictures]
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
        p["captionRect"] = places.get(p["id"])
        if p["id"] in done:
            p.update({key: done[p["id"]][key] for key in ("source", "lettering", "fit", "warnings", "fix") if key in done[p["id"]]})
            print(p["id"], p.get("fit"), ", ".join(p["warnings"]))
    save_list(originals, folder / "cut" / "pictures.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ask", action="store_true", help="send new pictures to the image model, which costs money")
    args = parser.parse_args()
    run(args.folder, args.ask)
