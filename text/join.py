"""Joins the checked pages of a chapter into one Markdown file.

uv run text/join.py work/en/text/pages work/scans/original/worldofsea00moqu_djvu.xml worldofsea00moqu_{0048..0073}

It prints the broken words that the rest of the book does not spell, because someone has to decide on their hyphen.
"""
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from compare import machine_words

LETTERS = r"[^\W\d_]+"
MARK = r"(?:<pb .*/>|!\[.*\]\(.*\))\n"


def lines_of(folder, pages, pictures, spelled):
    for page in filter(lambda page: (folder / f"{page}.txt").exists(), pages):
        here = {picture["id"]: " ".join(line["text"] for line in picture["caption"]) for picture in pictures if picture["id"].startswith(page + "-")}
        text = (folder / f"{page}.txt").read_text().strip()
        for block in re.findall(r"\[picture\](?:\n\[caption\] .*)*|.+|(?<=\n)(?=\n)", text):
            kind, _, rest = block.partition(" ")
            if block.startswith("[picture]"):
                caption = mend(block[10:].replace("[caption] ", ""), spelled).replace("\n", " ")
                picture = max(here, key=lambda name: SequenceMatcher(None, here[name], caption).ratio())
                del here[picture]
                yield f"![{caption}]({picture})"
            elif kind == "[head]":
                yield f'<pb n="{re.search(r"[0-9]+|\b[ivxl]+\b", rest)[0]}" facs="{page}"/>'
            elif kind == "[title]":
                yield from ("", f"{'#' if rest.startswith('CHAPTER') else '##'} {rest}", "")
            elif kind == "¶":
                yield from ("", rest)
            elif kind != "[foot]":
                yield from (block,) if block else ("", "---", "")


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


if __name__ == "__main__":
    folder, machine, pages = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    book = " ".join(word for words in machine_words(machine).values() for word, _ in words)
    spelled = Counter(re.findall(rf"{LETTERS}(?:-{LETTERS})*", book.lower()))
    text = "\n".join(lines_of(folder, pages, json.loads((folder.parent.parent / "pictures.json").read_text()), spelled))
    text = re.sub(rf"-\*\n((?:{MARK})*)\*", r"-\n\1", text)
    text = re.sub(r"\n(<pb .*/>)\n\n(#?)", lambda start: f"\n\n{start[1]}\n" + "\n#" * len(start[2]), text)
    text = mend(text.replace("*\n*", " "), spelled)
    text = re.sub(r"^(##.*\n\n)([A-Z])([A-Z]*)\b", lambda first: first[1] + first[2] + first[3].lower(), text, flags=re.M)
    print(re.sub(r"\n{3,}", "\n\n", re.sub(r"(?<!\n)\n(?!\n)", " ", text)).strip())
