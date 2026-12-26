"""Builds one page to read from all of the chapters in book/.

python3 site/build.py out
"""
import html
import json
import re
import shutil
import sys
from bisect import bisect
from itertools import groupby
from pathlib import Path

SITE = Path(__file__).parent
BOOK = SITE.parent / "book"
ADDRESS = "https://tandon.barnsworthburning.net/"
COLUMN = 4.125  # inches
BAND = "b28127547_0129-0"
NEAR = 150  # words
WIDEST = 2.25
FIGURE = r"!\[(.*?)\]\((.*?)\)"
ROW = "\uE003"
SPREAD = "\uE004"
MARK = r"(\uE003.*?\uE003|<pb .*?/>)"
TITLE = r"((?:Plate )?(?:(?!A [A-Z]?[a-z])(?:\d\.(?= [A-Z]{2})|[^\sa-z*(\d]+(?:\d\.)?)(?:\s|$))*)(.*)"
QUOTATION = r"“[^”]*”(?:—\w+\.)?"
WRONG = "\uE000{}\uE001{}\uE002"
SKIPPED = r'<h\d.*?</h\d>|<figure.*?</figure>|<p class="note".*?</p>|<span class="wrong">.*?</small></span></span>|<[^>]*>'
SENTENCE_END = r"(?<!\b[A-Z])(?<!\bMr)(?<!\bMM)(?<!\bMessrs)(?<!\bDr)(?<!\bSt)(?<!\bfig)(?<!\bfigs)[.!?][”)]*(?:\[\^\d\])?\s+(?=[“A-Z*<\uE000])"


def archive(scan):
    book, leaf = re.match(r"(\w+?)(?:_orig)?_(\d+)", scan).groups()
    return f"https://archive.org/details/{book}/page/leaf{int(leaf)}"


def inline(text):
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(text, False))
    text = re.sub(r"\b(\d+)/(\d+)", r'<span class="numerator">\1</span>⁄<span class="denominator">\2</span>', text)
    text = re.sub(r"\[\^(\d)\]", lambda mark: f'<a class="mark" href="#note-{mark[1]}">{star(mark[1])}</a>', text).replace("\\\n", "<br>")
    return re.sub(f"([(“‘]*){WRONG.format(r'(\d+)', '(.+?)')}([.,;:!?’”)]*)", correction, text)


def star(number):
    """The mark that the print has for a footnote."""
    return "*†‡"[int(number) - 1]


def correction(wrong):
    """Marks the printed words and explains them in a pop-up. The punctuation around them can't move to another line.

    Reading apps leave out buttons and hidden text, so the words are outside the button, and the pop-up is hidden.
    """
    before, number, printed, after = wrong.groups()
    right = CORRECTIONS[int(number)]
    return (f'<span class="wrong">{before}<span>{printed}<button popovertarget="correction-{number}" aria-label="Correction"></button></span>{after}'
            f'<span popover hidden id="correction-{number}">{inline(right["correct"])}<small>{inline(right["why"])}</small></span></span>')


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
    return f'<span class="page" aria-hidden="true"><a href="{archive(scan)}" tabindex="-1" data-text="p. {number}"></a><span id="p{number}" data-text="{heading}"></span></span>'


def find(text):
    """Records the page where each subject first comes up in a chapter."""
    found, page = set(), 0
    for match in re.finditer(MENTION, text):
        if start := re.search(r'id="p(\d+)"', match[0]):
            page = int(start[1])
        if match.lastgroup and match.lastgroup not in found:
            found.add(match.lastgroup)
            FOUND.setdefault(list(SUBJECTS)[int(match.lastgroup[1:])], set()).add(page)


def credit(picture):
    known = [[role, name] for printed, role, name in CREDITS["signatures"] if any(re.search(printed, text, re.I) for text in picture["signatures"])]
    names = ", ".join(f"{role} by {name}" for role, name in CREDITS["plates"].get(picture["id"], known)).replace(", Engraved", ", engraved").replace(", Printed", ", printed")
    scan = picture["scan"]
    source = f'<a href="{archive(scan)}">{"English" if scan.startswith("worldofsea") else "French"} scan</a>'
    return f"{html.escape(names)}. {source}" if names else source


def share(name):
    """The printed width of a picture, as a share of the width of the text."""
    return PICTURES[name]["inches"] / COLUMN


def sources(path, smaller, width):
    """Lists the files of a picture by width, so that the browser can choose one."""
    return ", ".join([*(f"{path}-{size}.avif {size}w" for size in smaller), f"{path}.avif {width}w"])


def figure(name, caption=""):
    """Sets a picture, and links it to its largest file. The ornaments have no link."""
    picture = PICTURES[name]
    width, height, ornament = picture["width"], picture["height"], "pages" in picture
    path = f"images/{name}"
    alt = "" if ornament else html.escape(picture["alt"])
    image = f'<img src="{path}.avif" srcset="{sources(path, picture["smaller"], width)}" sizes="auto, 100vw" width="{width}" height="{height}" alt="{alt}" loading="lazy">'
    if not ornament:
        image = f'<a href="{path}.avif">{image}</a>'
    return f'<figure style="--width: {share(name):.3f}; --ratio: {width / height:.3f}">{image}{caption}</figure>'


def captioned(match):
    text, name = match.groups()
    title, rest = re.match(TITLE, text).groups()
    source = "<em>From the French edition</em> " if name.startswith("b") else ""
    return figure(name, f'<figcaption>{source}<b>{html.escape(title.strip())}</b> {re.sub(r"(\b\d+\.) ", r"\1&nbsp;", inline(rest))} <small>{credit(PICTURES[name])}</small></figcaption>')


def paragraph(block, kind, heading, notes):
    """Sets a paragraph below its pictures and above its footnotes, and moves its page starts to the nearest end of a sentence."""
    text, starts, rows = "", [], []
    for piece in re.split(MARK, block):
        if piece.startswith("<pb"):
            starts.append((len(text), page_start(piece, heading)))
        elif piece.startswith(ROW):
            rows.append(f'{SPREAD}<div class="row">{re.sub(FIGURE, captioned, piece.strip(ROW))}</div>')
        else:
            text += piece if text and not text.endswith(" ") else piece.lstrip()
    ends = [0, *(end.end() for end in re.finditer(SENTENCE_END, text) if text[:end.end()].count("*") % 2 == 0), len(text)]
    above, words, at = "", "", 0
    for place, start in starts:
        end = max(at, min(ends, key=lambda end: abs(end - place)))
        words, at = words + inline(text[at:end]), end
        if words:
            words += start
        else:
            above += start
    words += inline(text[at:])
    # A large first letter can't start higher than the pictures before it, so an opening has only its first row above it.
    split = 1 if "opening" in kind else len(rows)
    below = "".join(notes[number] for number in re.findall(r"\[\^(\d)\]", block))
    words = f"{SPREAD if below else ''}<p{kind}>{words.strip()}</p>{below}" if words else ""
    return "".join([above, *rows[:split], words, *rows[split:]])


def pair(text):
    """Puts pictures that are near each other in one row, at the place of the first. The large plates each have their own row."""
    start, *rest = re.split(f"(?={FIGURE.replace('(.*?)', '.*?')})", text)
    rows, width, words = [], 0, 0
    for piece in rest:
        picture = re.match(FIGURE, piece)
        after, wide = piece[picture.end():], share(picture[2])
        wide = WIDEST if wide > 1.1 else wide
        if not rows or words > NEAR or width + wide > WIDEST or "\n#" in rows[-1][1]:
            rows.append([ROW, ""])
            width = words = 0
        rows[-1][0] += picture[0]
        rows[-1][1] += after
        width, words = width + wide, words + len(after.split())
    return start + "".join(f"{pictures}{ROW}{after}" for pictures, after in rows)


def table(block):
    """Sets a table, and links the page numbers in its last column."""
    rows = [[inline(cell.strip()) for cell in row.strip("|").split("|")] for row in block.split("\n")]
    link = lambda number: f'<a href="#p{number}">{number}</a>' if number in PAGES else number
    return "<table>" + "".join(f"<tr>{''.join(f'<td>{cell}</td>' for cell in [*row[:-1], link(row[-1])])}</tr>" for row in rows if any(row) and row[0] != "---") + "</table>"


def front(blocks):
    """Sets the cover, the bookplate inside it, the title page beside its plate, and the contents."""
    plate, _, _, lines, *contents = blocks
    lines = "".join(f"<p>{inline(line)}</p>" for line in lines.split("\\\n"))
    return f"""<header>
<section class="cover"><img src="cover/stamp.avif" srcset="{sources("cover/stamp", [600, 900], 1100)}" sizes="min(76vw, 50svh)" width="1100" height="1050" alt="Sea anemones and seaweed, stamped in gold"><p>The World of the Sea</p></section>
<section class="endpaper"><img src="cover/bookplate.avif" srcset="{sources("cover/bookplate", [600, 800], 1000)}" sizes="auto, 66vw" width="1000" height="1356" alt="The bookplate of William Healey Dall, 1902, with a scallop shell" loading="lazy"></section>
<section class="title">{re.sub(FIGURE, captioned, plate.strip(ROW))}<div><h1><small>The</small> World of the Sea</h1>{lines}</div></section>
<section class="contents"><h2>CONTENTS.</h2><ol>{LINKS}</ol></section>
</header>
"""


def read(number, blocks):
    """Sets a chapter. Its footnotes start again from 1, so their links include the number of the chapter."""
    body, kind, start = [], "", ""
    notes = {block[2]: f'<p class="note" id="note-{block[2]}">{star(block[2])} {inline(block[6:])}</p>' for block in blocks if block.startswith("[^")}
    label, title = (next((block[len(level):] for block in blocks if block.startswith(level)), "") for level in ("# ", "## "))
    for block in blocks:
        if block == "---":
            kind = ' class="gap"'
        elif re.fullmatch(MARK, block) and block.startswith("<pb"):
            start = page_start(block, label or title)
        elif block == f"## {title}":
            body.append(f"<h1>{start}{title}</h1>")
            start, kind = "", ' class="opening"' if label else ""
        elif not block.startswith(("# ", "[^")):
            body.append(start)
            start = ""
            if block.startswith("## "):
                body.append(f"<h2>{block[3:]}</h2>")
            elif block.startswith("|"):
                body.append(table(block))
            else:
                if re.fullmatch(QUOTATION, block):
                    kind = ' class="quotation"'
                elif "\\\n" in block or block == "THE END.":
                    kind = ' class="lines"'
                body.append(paragraph(block, kind, title, notes))
            kind = ""
    top, bottom = ORNAMENTS.get(number, ("", ""))
    text = re.sub(r'(?<=<p class="opening">)\w+', r"<span>\g<0></span>", "\n".join(body))
    if number:
        find(text)
    text, *spreads = re.sub('(?<=["#])note-', f"note-{number}-", text).split(SPREAD)
    spreads = "".join(f'<div class="spread">{spread}</div>' for spread in spreads)
    return f"<section>{top}{text}{spreads}{bottom}</section>"


def plain(text):
    """The printed words, without the marks around a mistake."""
    return re.sub(WRONG.format(r"\d+", "(.+?)"), r"\1", text)


def topic(name):
    """The start of an index entry, which it can share with the entries next to it."""
    return re.split(", | of ", name)[0]


def pages(subject, printed=None):
    """Links the pages of an index entry. The ones that the printed index leaves out are marked as added, and a wrong one links to the right page from its pop-up."""
    links = {page: f'<a class="added" href="#p{page}">{page}</a>' for page in FOUND.get(subject, [])}
    if printed:
        number = re.sub(WRONG.format(r"(\d+)", ".+?"), lambda wrong: CORRECTIONS[int(wrong[1])]["correct"], printed)
        link = f'<a href="#p{number}">{number}</a>'
        links[int(number)] = link if number == printed else inline(printed).replace(f">{number}<", f">{link}<")
    return ", ".join(links[page] for page in sorted(links))


def item(name, related):
    """Sets an index entry, or indents several entries below the words that they share."""
    line = lambda words, kind, numbers: f"<span{kind}>{inline(words)}</span>&ensp;{numbers}"
    title = line(*related.pop(0)) if related[0][0] == name or len(related) == 1 else f"<span>{name}</span>"
    below = "".join(f"<li>{line(words[len(name):].lstrip(', '), *rest)}</li>" for words, *rest in related)
    return f"<li>{title}{below and f'<ol>{below}</ol>'}</li>"


def index(blocks):
    """Sets the printed index, and adds the subjects and the pages that it leaves out."""
    entries, repeated, missing = [], "", dict(SUBJECTS)
    for name, page in re.findall(r"^\| (.+?) \| (\S*\d\S*) \|$", "\n".join(blocks), re.M):
        if name.startswith("„"):
            name = re.sub("^[„ ]+", repeated, name)
        else:
            repeated = re.match("(?:.* of )?", name)[0] or f"{name}, "
        subject = name.removesuffix(", The")
        missing.pop(subject, None)
        entries.append((name, "", pages(subject, page)))
    for subject in missing:
        place = next((place for place, (name, *_) in enumerate(entries) if topic(name) == subject), None)
        if place is None:
            place = bisect(entries, subject.lower(), key=lambda entry: plain(entry[0]).lower())
        entries.insert(place, (subject, ' class="added"', pages(subject)))
    letters = ""
    for letter, group in groupby(entries, key=lambda entry: plain(entry[0])[0]):
        items = "".join(item(name, list(related)) for name, related in groupby(group, key=lambda entry: topic(entry[0])))
        letters += f"<h2>{letter}.</h2><ol>{items}</ol>"
    return f'<section class="index"><h1>{page_start(blocks[0], "INDEX.")}INDEX.</h1><p class="lines"><i>Entries and page numbers in gray represent additions for this digital edition, and are not present in the original text.</i></p>{letters}<p class="lines">THE END.</p></section>'


def ornaments():
    """Finds the ornaments above and below each chapter of the French book. The first two bands are above its two prefaces."""
    bands, others = PICTURES[BAND]["pages"], {page: name for name, picture in PICTURES.items() if name != BAND for page in picture.get("pages", [])}
    for chapter, (start, end) in enumerate(zip(bands[2:52], bands[3:]), 1):
        yield chapter, [f'<div class="row ornament">{figure(name)}</div>' if name else "" for name in (BAND, next((others[page] for page in others if start < page < end), None))]


if __name__ == "__main__":
    out = Path(sys.argv[1])
    CREDITS = json.loads((BOOK / "credits.json").read_text())
    CORRECTIONS = json.loads((BOOK / "corrections.json").read_text())
    SUBJECTS = json.loads((BOOK / "subjects.json").read_text())
    MENTION = re.compile(rf"{SKIPPED}|\b(?:{'|'.join(f'(?P<s{number}>{words})' for number, words in enumerate(SUBJECTS.values()))})\b", re.I | re.S)
    FOUND = {}
    ADDITIONS = json.loads((BOOK / "additions.json").read_text())
    PICTURES = {picture["id"]: picture for picture in json.loads((BOOK / "pictures.json").read_text())}
    ORNAMENTS = dict(ornaments())
    shutil.copytree(BOOK / "pictures", out / "images", dirs_exist_ok=True)
    shutil.copytree(BOOK / "cover", out / "cover", dirs_exist_ok=True)
    shutil.copy(SITE / "style.css", out)
    shutil.copytree(SITE / "fonts", out / "fonts", dirs_exist_ok=True)
    text = [chapter.read_text() for chapter in sorted(BOOK.glob("*.md"))]
    PAGES = set(re.findall('<pb n="(.+?)"', "".join(text)))
    LINKS = "".join(f'<li><a href="#p{page}"><b>{number}</b> <span>{title}</span> <i>{page}</i></a></li>'
                    for number, title, page in re.findall(r"\| CHAPTER (\w+)\.—(.+?) \| (\d+) \|", text[0]))
    chapters = [pair(edit(chapter)).strip().split("\n\n") for chapter in text]
    preface = chapters[0].index("## PREFACE.") - 1
    opening, chapters[0] = chapters[0][:preface], chapters[0][preface:]
    (out / "index.html").write_text(f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>The World of the Sea, by Alfred Moquin-Tandon (1869)</title>
<link rel="canonical" href="{ADDRESS}">
<meta name="description" property="og:description" content="A natural history of the ocean by Alfred Moquin-Tandon, printed in London in 1869, with all of its engravings and color plates.">
<meta property="og:title" content="The World of the Sea">
<meta property="og:type" content="book">
<meta property="og:url" content="{ADDRESS}">
<meta property="og:image" content="{ADDRESS}cover/share-preview.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The cover of the book, with sea anemones and seaweed stamped in gold on blue cloth">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="cover/favicon.ico">
<link rel="stylesheet" href="style.css">
<nav popover id="chapters"><ol>{LINKS}</ol></nav>
<button popovertarget="chapters" hidden></button>
{front(opening)}<main>
{"\n".join(read(number, blocks) for number, blocks in enumerate(chapters[:-1]))}
{index(chapters[-1])}
</main>
{(SITE / "about.html").read_text()}<dialog></dialog>
<script>
{(SITE / "chapters.js").read_text()}{(SITE / "notes.js").read_text()}{(SITE / "lightbox.js").read_text()}</script>
</html>
""")
