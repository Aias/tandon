"""Builds one page to read from all of the chapters in book/.

uv run site/build.py out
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
BOOK, ENGLISH, FRENCH = (SITE.parent / folder for folder in ("book", "work/en", "work/fr"))
COLUMN = 4.125  # inches
BAND = "b28127547_0129-0"
SHARPEST = 1500
FIGURE = r"!\[(.*?)\]\((.*?)\)"
MARK = r"(!\[.*?\]\(.*?\)|<pb .*?/>)"
TITLE = r"((?:Plate )?(?:(?!A [A-Z]?[a-z])(?:\d\.(?= [A-Z]{2})|[^\sa-z*(\d]+(?:\d\.)?)(?:\s|$))*)(.*)"
WRONG = "\uE000{}\uE001{}\uE002"
SENTENCE_END = r"(?<!\b[A-Z])(?<!\bMr)(?<!\bMM)(?<!\bMessrs)(?<!\bDr)(?<!\bSt)(?<!\bfig)(?<!\bfigs)[.!?][”)]*(?:\[\^\d\])?\s+(?=[“A-Z*<\uE000])"


def archive(scan):
    book, leaf = re.match(r"(\w+?)(?:_orig)?_(\d+)", scan).groups()
    return f"https://archive.org/details/{book}/page/leaf{int(leaf)}"


def inline(text):
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(text, False))
    text = re.sub(r"\b(\d+)/(\d+)", r'<span class="numerator">\1</span>⁄<span class="denominator">\2</span>', text)
    text = re.sub(r"\[\^(\d)\]", r'<sup><a href="#note-\1" id="mark-\1">\1</a></sup>', text).replace("\\\n", "<br>")
    return re.sub(WRONG.format(r"(\d+)", "(.+?)"), correction, text)


def correction(wrong):
    number, printed = wrong.groups()
    right = CORRECTIONS[int(number)]
    return (f'<span class="wrong"><button popovertarget="correction-{number}">{printed}</button>'
            f'<span popover id="correction-{number}">{inline(right["correct"])}<small>{inline(right["why"])}</small></span></span>')


def edit(text):
    """Marks the words that have a correction, and adds the pictures that only the French book has."""
    pages = re.split(r'(?=<pb n=")', text)
    changes = [(wrong["page"], wrong["printed"], WRONG.format(number, wrong["printed"])) for number, wrong in enumerate(CORRECTIONS)]
    changes += [(new["page"], new["after"], f'{new["after"]} ![{new["caption"]}]({new["id"]})') for new in ADDITIONS]
    for number, old, new in changes:
        for i, page in enumerate(pages):
            if page.startswith(f'<pb n="{number}"'):
                assert page.count(old) == 1, (number, old)
                pages[i] = page.replace(old, new)
    return "".join(pages)


def page_start(mark, heading):
    number, scan = re.match(r'<pb n="(\w+)" facs="(\w+)"', mark).groups()
    return f'<span class="page" id="p{number}"><a href="{archive(scan)}">p. {number}</a> <span>{heading}</span></span>'


def credit(picture):
    signed = [piece["text"] for piece in picture["lettering"] if piece["kind"] == "signature"]
    known = [[role, name] for printed, role, name in CREDITS["signatures"] if any(re.search(printed, text, re.I) for text in signed)]
    names = ", ".join(f"{role} by {name}" for role, name in CREDITS["plates"].get(picture["id"], known)).replace(", Engraved", ", engraved").replace(", Printed", ", printed")
    scan = Path(picture["source"]["scan"]).stem
    source = f'<a href="{archive(scan)}">{"English" if scan.startswith("worldofsea") else "French"} scan</a>'
    return f"{html.escape(names)}. {source}" if names else source


def figure(name, caption=""):
    """Sets a picture at its printed size, as a share of the width of the text."""
    picture = PICTURES[name]
    left, _, right, _ = picture["rect"]
    width, height = Image.open(picture["file"]).size
    inches = width / picture["source"]["ppi"] if name.startswith("b") else (right - left) / picture["ppi"]
    alt = "" if "pages" in picture else html.escape(ALT[name])
    return f'<figure style="--width: {inches / COLUMN:.3f}"><img src="images/{name}.webp" width="{width}" height="{height}" alt="{alt}" loading="lazy">{caption}</figure>'


def captioned(match):
    text, name = match.groups()
    title, rest = re.match(TITLE, text).groups()
    source = "<em>From the French edition</em>" if name.startswith("b") else ""
    return figure(name, f'<figcaption>{source}<b>{html.escape(title.strip())}</b> {re.sub(r"(\b\d+\.) ", r"\1&nbsp;", inline(rest))}<small>{credit(PICTURES[name])}</small></figcaption>')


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
            row += re.sub(FIGURE, captioned, mark)
        elif mark:
            if row or not words:
                close()
                out.append(page_start(mark, heading))
            else:
                words += page_start(mark, heading)
    close()
    return "\n".join(out)


def table(block):
    """Sets a table, and links the page numbers in its last column."""
    rows = [[inline(cell.strip()) for cell in row.strip("|").split("|")] for row in block.split("\n")]
    link = lambda number: f'<a href="#p{number}">{number}</a>' if number in PAGES else number
    return "<table>" + "".join(f"<tr>{''.join(f'<td>{cell}</td>' for cell in [*row[:-1], link(row[-1])])}</tr>" for row in rows if any(row) and row[0] != "---") + "</table>"


def read(chapter):
    """Sets a chapter. Its footnotes start again from 1, so their links include the number of the chapter."""
    body, kind, start = [], "", ""
    blocks = edit(chapter.read_text()).strip().split("\n\n")
    number, title = (next((block[len(level):] for block in blocks if block.startswith(level)), "") for level in ("# ", "## "))
    for block in blocks:
        if block == "---":
            kind = ' class="gap"'
        elif re.fullmatch(MARK, block) and block.startswith("<pb"):
            start = page_start(block, number or title)
        elif block == f"## {title}":
            body.append(f"<h1>{start}<small>{number}</small> {title}</h1>")
            start = ""
        elif not block.startswith("# "):
            body.append(start)
            start = ""
            if block.startswith("## "):
                body.append(f"<h2>{block[3:]}</h2>")
            elif block.startswith("|"):
                body.append(table(block))
            elif block.startswith("[^"):
                body.append(f'<p class="note" id="note-{block[2]}"><a href="#mark-{block[2]}">{block[2]}</a> {inline(block[6:])}</p>')
            else:
                body.append(paragraph(block, ' class="lines"' if "\\\n" in block else kind, title))
            kind = ""
    top, bottom = ORNAMENTS.get(int(chapter.stem[:2]), ("", ""))
    return top + re.sub('(?<=["#])(note|mark)-', rf"\1-{chapter.stem[:2]}-", "\n".join(body)) + bottom


def ornaments():
    """Finds the ornaments above and below each chapter of the French book. The first two bands are above its two prefaces."""
    bands, others = PICTURES[BAND]["pages"], {page: name for name, picture in PICTURES.items() if name != BAND for page in picture.get("pages", [])}
    for chapter, (start, end) in enumerate(zip(bands[2:52], bands[3:]), 1):
        yield chapter, [f'<div class="row ornament">{figure(name)}</div>' if name else "" for name in (BAND, next((others[page] for page in others if start < page < end), None))]


def shrink(name, folder):
    picture = Image.open(PICTURES[name]["file"])
    picture.thumbnail((SHARPEST, SHARPEST * 2))
    picture.save(folder / f"{name}.webp", quality=85)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    CREDITS = json.loads((BOOK / "credits.json").read_text())
    CORRECTIONS = json.loads((BOOK / "corrections.json").read_text())
    ADDITIONS = json.loads((BOOK / "additions.json").read_text())
    PICTURES = {picture["id"]: picture | {"file": edition / f'straight/{picture["id"]}.png'} for edition in (ENGLISH, FRENCH) for picture in json.loads((edition / "straight/pictures.json").read_text())}
    ALT = {answer["id"]: answer["alt"] for edition in (ENGLISH, FRENCH) for path in edition.glob("answers-*.jsonl") for answer in map(json.loads, path.read_text().splitlines()) if "alt" in answer}
    ORNAMENTS = dict(ornaments())
    (out / "images").mkdir(parents=True, exist_ok=True)
    shutil.copy(SITE / "style.css", out)
    shutil.copytree(SITE / "fonts", out / "fonts", dirs_exist_ok=True)
    chapters = sorted(BOOK.glob("*.md"))
    text = "".join(chapter.read_text() for chapter in chapters)
    PAGES = set(re.findall('<pb n="(.+?)"', text))
    page = f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>The World of the Sea</title>
<meta name="description" content="A natural history of the ocean by Alfred Moquin-Tandon, printed in London in 1869, with all of its engravings and color plates.">
<link rel="stylesheet" href="style.css">
<main>
{"\n".join(map(read, chapters))}
</main>
{(SITE / "about.html").read_text()}</html>
"""
    (out / "index.html").write_text(page)
    names = set(re.findall(r'src="images/(.+?)\.webp"', page))
    with ThreadPoolExecutor() as pool:
        list(pool.map(shrink, names, [out / "images"] * len(names)))
