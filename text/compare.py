"""Shows every place where the readings of a page differ, above the printed line.

uv run text/compare.py work/en/text work/scans/original/en work/scans/original/worldofsea00moqu_djvu.xml

The first reader's text is black, the second reader's is blue, and the Internet Archive's machine reading is red.
"""
import re
import sys
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROW, WIDE, HIGH = 190, 1000, 10
FONT = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 26)
PLAIN = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "—": "--"})


def words_of(path):
    text = re.sub(r"^\[head\].*", lambda line: line[0].replace("*", ""), path.read_text())
    return re.sub(r"^\[picture\]$|^\[\w+\] |^¶ ", "", text, flags=re.M).split()


def machine_words(xml):
    """Returns the words of each page with their boxes, and joins loose punctuation to the word before it."""
    pages = {}
    for _, page in ET.iterparse(xml):
        if page.tag != "OBJECT":
            continue
        words = pages[page.find("PARAM[@name='PAGE']").get("value").removesuffix(".djvu")] = []
        for word in page.iter("WORD"):
            left, bottom, right, top = map(int, word.get("coords").split(",")[:4])
            if words and re.fullmatch(r"[;:!?,.\"']+", word.text) and left - words[-1][1][2] < 40:
                words[-1] = words[-1][0] + word.text, (*words[-1][1][:2], right, words[-1][1][3])
            else:
                words.append((word.text, (left, top, right, bottom)))
        page.clear()
    return pages


def changes(first, other):
    return [(a, b, c, d) for kind, a, b, c, d in SequenceMatcher(None, first, other, False).get_opcodes() if kind != "equal"]


def differences(first, second, machine):
    """Yields the words of each reading and the place on the scan, for each run of words that differ."""
    plain = [word.replace("*", "").translate(PLAIN) for word in first]
    scanned = changes(plain, [word.translate(PLAIN) for word, _ in machine])
    for a, b, c, d in changes(first, second):
        near = a + sum((v - u) - (y - x) for x, y, u, v in scanned if y <= a)
        yield first[a:b], second[c:d], None, [box for _, box in machine[max(0, near - 1):near + b - a + 1]]
    for a, b, c, d in scanned:
        yield first[a:b], None, [word for word, _ in machine[c:d]], [box for _, box in machine[c:d] or machine[max(0, c - 1):c + 1]]


def draw(scan, rows, words, boxes):
    x, y = (boxes[0][0] + boxes[0][2]) // 2, (boxes[0][1] + boxes[0][3]) // 2
    left = max(0, min(x - WIDE // 3, scan.width - WIDE))
    row = Image.new("RGB", (WIDE, ROW), "white")
    row.paste(scan.crop((left, y - 60, left + WIDE, y + 60)), (0, 0))
    pen = ImageDraw.Draw(row)
    pen.line((x - left - 20, 118, x - left + 20, 118), "red", 4)
    at = 6
    for color, reading in zip(("black", "blue", "red"), words):
        if reading is not None:
            text = " ".join(reading) or "∅"
            pen.text((at, 140), text, color, FONT)
            at += pen.textlength(text, FONT) + 40
    pen.text((WIDE - 60, 160), rows, "gray", FONT.font_variant(size=20))
    return row


if __name__ == "__main__":
    folder, scans, machine = Path(sys.argv[1]), Path(sys.argv[2]), machine_words(sys.argv[3])
    rows = []
    for path in sorted((folder / "first").glob("*.txt")):
        scan = Image.open(scans / f"{path.stem}.jp2").convert("RGB")
        for *words, boxes in differences(words_of(path), words_of(folder / "second" / path.name), machine[path.stem]):
            rows.append(draw(scan, path.stem[-4:], words, boxes))
    (folder / "check").mkdir(exist_ok=True)
    for old in (folder / "check").glob("*.png"):
        old.unlink()
    for number, start in enumerate(range(0, len(rows), 2 * HIGH), 1):
        sheet = Image.new("RGB", (2 * WIDE + 20, HIGH * ROW), "gray")
        for i, row in enumerate(rows[start:start + 2 * HIGH]):
            sheet.paste(row, (i // HIGH * (WIDE + 20), i % HIGH * ROW))
        sheet.save(folder / "check" / f"{number:02d}.png")
    print(len(rows), "differences")
