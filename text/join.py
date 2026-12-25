"""Joins the checked pages of a chapter into one Markdown file.

uv run text/join.py work/en/text/opus work/scans/original/worldofsea00moqu_djvu.xml worldofsea00moqu_{0048..0073}

It prints the broken words that the rest of the book does not spell, because someone has to decide on their hyphen.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from compare import machine_words

LETTERS = r"[^\W\d_]+"
MARK = r"(?:<pb .*/>|!\[\]\(.*\))\n"


def lines_of(folder, pages, pictures):
    for page in pages:
        here = iter([f"![]({picture['id']})" for picture in pictures if picture["id"].startswith(page + "-")])
        path = folder / f"{page}.txt"
        for line in path.read_text().strip().splitlines() if path.exists() else ():
            kind, _, rest = line.partition(" ")
            if kind == "[head]":
                yield f'<pb n="{re.search(r"[0-9]+|\b[ivxl]+\b", rest)[0]}" facs="{page}"/>'
            elif kind == "[title]":
                yield from ("", f"{'#' if rest.startswith('CHAPTER') else '##'} {rest}", "")
            elif kind == "[picture]":
                yield next(here)
            elif kind == "¶":
                yield from ("", rest)
            elif not line:
                yield from ("", "---", "")
            elif kind not in ("[caption]", "[foot]"):
                yield line
        yield from here


def mend(text, spelled):
    """Joins the words that were broken at the end of a line, with a hyphen if the book usually prints one."""
    def join(match):
        start, end = match.groups()
        plain, hyphened = spelled[(start + end).lower()], spelled[f"{start}-{end}".lower()]
        if plain == hyphened:
            print(f"{start}-{end}", file=sys.stderr)
        return start + ("-" if hyphened > plain or end[0].isupper() else "") + end
    return re.sub(rf"({LETTERS})-\n({LETTERS})", join, text)


if __name__ == "__main__":
    folder, machine, pages = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    book = " ".join(word for words in machine_words(machine).values() for word, _ in words)
    text = "\n".join(lines_of(folder, pages, json.loads((folder.parent.parent / "pictures.json").read_text())))
    text = re.sub(rf"-\*\n((?:{MARK})*)\*", r"-\n\1", text)
    text = re.sub(rf"-\n((?:{MARK})+)(\S+)\s", r"-\n\2\n\1", text)
    text = re.sub(r"\n(<pb .*/>)\n\n(?!#)", r"\n\n\1\n", text)
    text = mend(text.replace("*\n*", " "), Counter(re.findall(rf"{LETTERS}(?:-{LETTERS})*", book.lower())))
    text = re.sub(r"^(##.*\n\n)([A-Z])([A-Z]*)\b", lambda first: first[1] + first[2] + first[3].lower(), text, flags=re.M)
    print(re.sub(r"\n{3,}", "\n\n", re.sub(r"(?<!\n)\n(?!\n)", " ", text)).strip())
