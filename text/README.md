# Copying the text

These scripts turn page scans into the chapters in [`book/`](../book/00-the-world-of-the-sea.md).

1. **`pieces.py` cuts each page in two** between printed lines, so that a model can read it at full size.
2. **Two models copy each page**, line by line, following [`READ.md`](READ.md). They come from different companies, so they are unlikely to make the same mistake, and neither one sees the other's copy. Claude Opus writes to `pages/`. `read.py` asks GPT Astra through Codex and writes to `second/`.
3. **`compare.py` shows every difference** between the two copies, and between the first copy and the Internet Archive's machine reading, next to the printed line. The machine reading often gets italics, accents, and fractions wrong, but it finds words that both models might have changed.
4. **A person or a model checks each difference** on the scan and corrects the page in `pages/`. Git tracks that folder, so every line, hyphen, and running head of the print is still there.
5. **`join.py` makes the chapters.** It joins the lines and the broken words, and puts each picture where the print has it. When a word is broken at the end of a line, the rest of the book usually shows whether it needs the hyphen. For words that appear nowhere else, such as "octo-spores", we decide and write the word in `hyphens.txt`. To correct a chapter, change the page and run `join.py` again.

```sh
uv run text/pieces.py work/scans/original/en/worldofsea00moqu_{0008..0500}.jp2 work/en/text/pieces
uv run text/read.py work/en/text/pieces work/en/text/second worldofsea00moqu_{0008..0500}
uv run text/compare.py work/en/text work/scans/original/en work/scans/original/worldofsea00moqu_djvu.xml
uv run text/join.py work/en/text book
python3 site/build.py out
```

## The chapters

A chapter is a Markdown file with the words as they are printed, including the printer's mistakes.

- `<pb n="30" facs="worldofsea00moqu_0050"/>` marks exactly where page 30 starts and which scan shows it. If the page starts inside a word, the mark is there too, with `break="no"`. The tag comes from [TEI](https://tei-c.org/release/doc/tei-p5-doc/en/html/ref-pb.html), the usual format for editions like this one.
- `![THE GULF WEED. (*Sargassum bacciferum*.)](worldofsea00moqu_0055-0)` is a picture with its caption and its id in `work/en/pictures.json`.
- `---` is a wider space between two paragraphs.
- The first word of a chapter is written like any other word. The print has it in small capitals, and `site/build.py` adds them.
- A line that ends in `\` breaks there in the print, as in a poem.
- `[^1]` is a footnote mark, and the note is at the end of the chapter. The print has it at the foot of the page, and marks it with \*, †, or ‡. `site/build.py` uses the same marks, and the note opens in the text when a reader clicks its mark.

The marks and pictures are where the print has them, even in the middle of a sentence. On the page that people read, `site/build.py` moves the start of a page to the nearest end of a sentence. It puts a picture above its paragraph, or beside it in a wide window, and pictures near each other share a row.

`book/corrections.json` lists mistakes in the printed text. Each one names a page and a word that appears once on it, and the chapter itself does not change. Its `kind` is `misprint` when the right word or number is spelled or printed wrong, and `mistranslation` when the translator chose a wrong one. Readers see both kinds the same way.

`book/additions.json` lists the pictures that only the French book has. Each one names a page and the words after which it appears, with a caption in English. [`NOTES.md`](../NOTES.md#where-the-french-pictures-go) says how we chose the places.

`book/pictures.json` lists every picture with its scan, its size, the widths of its smaller copies, its printed width in inches, a description, and the names signed in it. `site/pictures.py` writes this file.

`book/credits.json` says who made each picture: `signatures` matches the names inside the pictures, and `plates` lists the credits of the full-page plates, which only the French book prints.

`book/subjects.json` lists the animals, people, and topics that come up in more than one chapter, each with a pattern for the words that the book uses for it. The index gives the page where each of them first comes up in a chapter. The subjects and pages that the printed index leaves out are in gray.
