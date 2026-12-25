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
PLACE = "\uE000"
FIGURE = r"!\[(.*?)\]\((.*?)\)"
SENTENCE_END = r"(?<!\b[A-Z])(?<!\bMr)(?<!\bDr)(?<!\bSt)[.!?][”)]*\s+(?=[“A-Z*<])"


def archive(scan):
    book, leaf = scan.rsplit("_", 1)
    return f"https://archive.org/details/{book}/page/leaf{int(leaf)}"


def inline(text):
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(text, False))
    text = re.sub(r"\b(\d+)/(\d+)", r'<span class="numerator">\1</span>⁄<span class="denominator">\2</span>', text)
    return re.sub(r'&lt;pb n="(\w+)" facs="(\w+)"/&gt;', lambda page: f'<a class="page" id="p{page[1]}" href="{archive(page[2])}">{page[1]}</a>', text)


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


def paragraph(block, kind):
    """Sets a paragraph, and moves each picture in it to the end of the sentence that it interrupts."""
    out, figures = [], [figure(found) for found in re.finditer(FIGURE, block)]
    text = re.sub(rf"{FIGURE}\s*", PLACE, block)
    while text.strip():
        before, found, after = text.partition(PLACE)
        cut = 0
        if found and before.strip() and not re.search(r"[.!?][”)]*\s*$", before):
            end = re.search(SENTENCE_END, after)
            cut = end.end() if end else len(after)
        words, text = before + after[:cut], after[cut:]
        here = len(found) + words.count(PLACE) + len(text) - len(text.lstrip(PLACE))
        text = text.lstrip(PLACE)
        if words.strip():
            out.append(f"<p{kind}>{inline(words.replace(PLACE, '').strip())}</p>")
            kind = ' class="rest"'
        if here:
            out.append(f'<div class="row">{"".join(figures[:here])}</div>')
            figures = figures[here:]
    return "\n".join(out)


def page(chapter):
    body, kind, number = [], "", ""
    for block in chapter.read_text().split("\n\n"):
        if block.startswith("# "):
            number = block[2:].strip()
        elif block.startswith("## "):
            title = block[3:].strip()
            body.append(f"<h1><small>{number}</small> {title}</h1>")
        elif block == "---":
            kind = ' class="gap"'
        else:
            body.append(paragraph(block, kind))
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
