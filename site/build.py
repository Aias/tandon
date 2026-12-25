"""Builds the reading pages from the chapters in book/.

uv run site/build.py .context/site
"""
import html
import json
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

SITE = Path(__file__).parent
BOOK, WORK = SITE.parent / "book", SITE.parent / "work/en"
TEXT_WIDTH = 1650
SHARPEST = 1500
FIGURE = r"!\[(.*?)\]\((.*?)\)"
MARK = r"(!\[.*?\]\(.*?\)|<pb .*?/>)"
WRONG = "\uE000{}\uE001{}\uE002"
SENTENCE_END = r"(?<!\b[A-Z])(?<!\bMr)(?<!\bDr)(?<!\bSt)(?<!\bfig)(?<!\bfigs)[.!?][”)]*\s+(?=[“A-Z*<\uE000])"


def archive(scan):
    book, leaf = scan.rsplit("_", 1)
    return f"https://archive.org/details/{book}/page/leaf{int(leaf)}"


def inline(text):
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(text, False))
    text = re.sub(r"\b(\d+)/(\d+)", r'<span class="numerator">\1</span>⁄<span class="denominator">\2</span>', text)
    return re.sub(WRONG.format(r"(\d+)", "(.+?)"), correction, text)


def correction(wrong):
    number, printed = wrong.groups()
    right = CORRECTIONS[int(number)]
    return (f'<span class="wrong"><button popovertarget="correction-{number}">{printed}</button>'
            f'<span popover id="correction-{number}">{inline(right["correct"])}<small>{inline(right["why"])}</small></span></span>')


def mark_mistakes(text):
    """Marks each word that has a correction, on the page that the correction names."""
    pages = re.split(r'(?=<pb n=")', text)
    for number, wrong in enumerate(CORRECTIONS):
        for i, page in enumerate(pages):
            if page.startswith(f'<pb n="{wrong["page"]}"'):
                assert page.count(wrong["printed"]) == 1, wrong
                pages[i] = page.replace(wrong["printed"], WRONG.format(number, wrong["printed"]))
    return "".join(pages)


def page_start(mark, heading):
    number, scan = re.match(r'<pb n="(\w+)" facs="(\w+)"', mark).groups()
    return f'<span class="page" id="p{number}"><a href="{archive(scan)}">p. {number}</a> <span>{heading}</span></span>'


def credit(picture):
    signed = [piece["text"] for piece in picture["lettering"] if piece["kind"] == "signature"]
    known = [[role, name] for printed, role, name in CREDITS["signatures"] if any(re.search(printed, text, re.I) for text in signed)]
    names = ", ".join(f"{role} by {name}" for role, name in CREDITS["plates"].get(picture["id"], known)).replace(", Engraved", ", engraved")
    scan = Path(picture["source"]["scan"]).stem
    source = f'<a href="{archive(scan)}">{"English" if scan.startswith("worldofsea") else "French"} scan</a>'
    return f"{html.escape(names)}. {source}" if names else source


def figure(match):
    text, name = match.groups()
    picture = PICTURES[name]
    title, rest = re.match(r"((?:(?:\d\. )?[^\Wa-z\d][^a-z*(\d]*\.[—\s]*)*)(.*)", text).groups()
    left, _, right, _ = picture["rect"]
    width, height = Image.open(WORK / f"straight/{name}.png").size
    return (f'<figure style="--width: {(right - left) / TEXT_WIDTH:.1%}"><img src="images/{name}.webp" width="{width}" height="{height}" alt="{html.escape(ALT[name])}" loading="lazy">'
            f'<figcaption><b>{html.escape(title.strip())}</b> {re.sub(r"(\b\d+\.) ", r"\1&nbsp;", inline(rest))}<small>{credit(picture)}</small></figcaption></figure>')


def paragraph(block, kind, heading):
    """Sets a paragraph, and moves its pictures and page starts to the nearest end of a sentence, in the same order."""
    text, marks = "", []
    for piece in re.split(MARK, block):
        if re.fullmatch(MARK, piece):
            marks.append((len(text), piece))
        else:
            text += piece if text and not text.endswith(" ") else piece.lstrip()
    ends = [0, *(end.end() for end in re.finditer(SENTENCE_END, text) if text[:end.end()].count("*") % 2 == 0), len(text)]
    out, words, row, at = [], "", "", 0

    def close():
        nonlocal words, row, kind
        if words:
            out.append(f"<p{kind}>{words.strip()}</p>")
            kind = ' class="rest"'
        if row:
            out.append(f'<div class="row">{row}</div>')
        words = row = ""

    for place, mark in [*marks, (len(text), "")]:
        end = max(at, min(ends, key=lambda end: abs(end - place))) if mark else place
        if row and text[at:end]:
            close()
        words, at = words + inline(text[at:end]), end
        if mark.startswith("!"):
            row += re.sub(FIGURE, figure, mark)
        elif mark:
            if row or not words:
                close()
                out.append(page_start(mark, heading))
            else:
                words += page_start(mark, heading)
    close()
    return "\n".join(out)


def page(chapter):
    body, kind, start = [], "", ""
    blocks = mark_mistakes(chapter.read_text()).strip().split("\n\n")
    number, title = (next(block[len(level):] for block in blocks if block.startswith(level)) for level in ("# ", "## "))
    for block in blocks:
        if block.startswith("## "):
            body.append(f"<h1>{start}<small>{number}</small> {title}</h1>")
        elif block == "---":
            kind = ' class="gap"'
        elif block.startswith("<pb") and block.endswith("/>"):
            start = page_start(block, number)
        elif not block.startswith("# "):
            body.append(paragraph(block, kind, title))
            kind = ""
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{html.escape(title.rstrip(".").title())} – The World of the Sea</title>
<link rel="stylesheet" href="style.css">
<header>The World of the Sea</header>
<main>
{chr(10).join(body)}
</main>
</html>
"""


def shrink(name, folder):
    picture = Image.open(WORK / f"straight/{name}.png")
    picture.thumbnail((SHARPEST, SHARPEST * 2))
    picture.save(folder / f"{name}.webp", quality=85)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    CREDITS = json.loads((BOOK / "credits.json").read_text())
    CORRECTIONS = json.loads((BOOK / "corrections.json").read_text())
    PICTURES = {picture["id"]: picture for picture in json.loads((WORK / "straight/pictures.json").read_text())}
    ALT = {answer["id"]: answer["alt"] for path in WORK.glob("answers-*.jsonl") for answer in map(json.loads, path.read_text().splitlines()) if "alt" in answer}
    (out / "images").mkdir(parents=True, exist_ok=True)
    shutil.copy(SITE / "style.css", out)
    shutil.copytree(SITE / "fonts", out / "fonts", dirs_exist_ok=True)
    chapters = sorted(BOOK.glob("*.md"))
    for chapter in chapters:
        (out / f"{chapter.stem}.html").write_text(page(chapter))
    names = {name for chapter in chapters for _, name in re.findall(FIGURE, chapter.read_text())}
    with ThreadPoolExecutor() as pool:
        list(pool.map(shrink, names, [out / "images"] * len(names)))
