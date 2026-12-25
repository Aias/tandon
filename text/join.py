"""Joins the checked pages into one Markdown file for each chapter.

uv run text/join.py work/en/text book

It prints the broken words that the rest of the book does not spell, because someone has to decide on their hyphen
and add them to hyphens.txt.
"""
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from itertools import count
from pathlib import Path

LETTERS = r"[^\W\d_]+"
MARK = r"(?:<pb .*/>|!\[.*\]\(.*\))\n"


def chapters_of(folder):
    """Yields the pages of each chapter. A plate that faces the first page of a chapter belongs to that chapter."""
    chapter, plates = [], []
    for page in sorted(folder.glob("*.txt")):
        text = page.read_text()
        if "[head]" not in text:
            plates.append(page)
            continue
        if re.search(r"^\[title\] (CHAPTER|INDEX)", text, re.M):
            yield chapter
            chapter = []
        chapter += [*plates, page]
        plates = []
    yield chapter


def lines_of(pages, pictures, spelled):
    notes = []
    for page in pages:
        here = {picture["id"]: " ".join(line["text"] for line in picture["caption"]) for picture in pictures if picture["id"].startswith(page.stem + "-")}
        text = re.sub(r"^(\[row\] .*?)(-?)\n(?=[^\[¶\n])", lambda row: row[1] + ("" if row[2] else " "), page.read_text().strip(), flags=re.M)
        text = re.sub(r"\[[*†‡]\]", lambda mark, number=count(len(notes) + 1): f"[^{next(number)}]", text)
        notes += re.split(r"\n[*†‡] ", "\n" + "\n".join(re.findall(r"^\[note\] (.*)", text, re.M)))[1:]
        for block in re.findall(r"\[picture\](?:\n\[caption\] .*)*|\[row\].*(?:\n\[row\].*)*|\[line\].*(?:\n\[line\].*)*|\[title\] THE\n.*|.+|(?<=\n)(?=\n)", text):
            kind, _, rest = block.partition(" ")
            if block.startswith("[picture]"):
                caption = mend(block[10:].replace("[caption] ", ""), spelled).replace("\n", " ")
                picture = max(here, key=lambda name: SequenceMatcher(None, here[name], caption).ratio())
                del here[picture]
                yield f"![{caption}]({picture})"
            elif kind == "[head]":
                yield f'<pb n="{re.search(r"[0-9]+|\b[ivxl]+\b", rest)[0]}" facs="{page.stem}"/>'
            elif kind == "[title]":
                yield from ("", f"{'#' if rest.startswith('CHAPTER') else '##'} {rest.replace('\n[title]', '')}", "")
            elif kind == "[line]":
                yield from ("", block.replace("[line] ", "").replace("\n", "\\\n"), "")
            elif kind == "[row]":
                yield from ("", *table(block), "")
            elif kind == "¶":
                yield from ("", rest)
            elif kind not in ("[foot]", "[note]"):
                yield from (block,) if block else ("", "---", "")
    for number, note in enumerate(notes, 1):
        yield from ("", f"[^{number}]: {note}")


def table(block):
    """Makes a Markdown table, without the word PAGE that the print has above each column of numbers."""
    rows = [row.removeprefix("[row]").strip().split("|") for row in block.split("\n") if row != "[row] | PAGE"]
    rows = [[cell.strip() for cell in row] for row in rows]
    width = max(map(len, rows))
    if rows[0][0] and len(rows[0]) > 1:
        rows.insert(0, [])
    rows.insert(1, ["---"] * width)
    return [f"| {' | '.join(row + [''] * (width - len(row)))} |" for row in rows]


def mend(text, spelled):
    """Joins the words that were broken at the end of a line, with a hyphen if the book usually prints one.

    If the page ends inside the word, its mark goes there, and pictures go after the word.
    """
    def join(match):
        start, marks, end, rest, space = match.groups()
        plain, hyphened = spelled[(start + end).lower()], spelled[f"{start}-{end}".lower()]
        if plain == hyphened:
            print(f"{start}-{end}", file=sys.stderr)
        breaks = "".join(re.findall(r"<pb .*/>", marks)).replace("/>", ' break="no"/>')
        pictures = "".join(f"\n{picture}\n" for picture in re.findall(r"!\[.*", marks))
        return start + ("-" if hyphened > plain or end[0].isupper() else "") + breaks + end + rest + (pictures or space)
    return re.sub(rf"({LETTERS})-\n((?:{MARK})*)({LETTERS})(\S*)( ?)", join, text)


def join(pages, pictures, spelled):
    text = "\n".join(lines_of(pages, pictures, spelled))
    text = re.sub(rf"-\*\n((?:{MARK})*)\*", r"-\n\1", text)
    text = re.sub(r"\n(<pb .*/>)\n\n([#|]?)", lambda start: f"\n\n{start[1]}\n" + (start[2] and "\n" + start[2]), text)
    text = mend(text.replace("*\n*", " "), spelled)
    text = re.sub(r"^(##.*\n\n)([A-Z])([A-Z]*)\b", lambda first: first[1] + first[2] + first[3].lower(), text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"(?<![\n\\|])\n(?!\n)", " ", text)).strip() + "\n"


if __name__ == "__main__":
    folder, book = Path(sys.argv[1]), Path(sys.argv[2])
    words = " ".join(page.read_text() for page in [folder / "hyphens.txt", *(folder / "pages").glob("*.txt")])
    spelled = Counter(re.findall(rf"{LETTERS}(?:-{LETTERS})*", words.lower()))
    pictures = json.loads((folder.parent / "pictures.json").read_text())
    for number, pages in zip(count(), chapters_of(folder / "pages")):
        text = join(pages, pictures, spelled)
        title = re.search(r"^## (.*)", text, re.M)[1].lower().replace("æ", "ae")
        (book / f"{number:02}-{re.sub(r'\W+', '-', title).strip('-')}.md").write_text(text)
