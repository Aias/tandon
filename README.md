# Tandon

Tandon is a digital edition of _The World of the Sea_ (London: Cassell, Petter and Galpin, 1869), which you can read at [tandon.barnsworthburning.net](https://tandon.barnsworthburning.net). The Rev. H. Martyn Hart translated and enlarged it from _Le monde de la mer_, a popular natural history of the ocean by the French naturalist Alfred Moquin-Tandon.

The whole English book is transcribed, in [`book/`](book/00-the-world-of-the-sea.md): the title page, the contents, the preface, all 50 chapters, and the index. We left out only the publisher's catalogue at the end. The scripts in [`text/`](text/README.md) help to copy the pages and compare the copies, and `site/` turns the chapters into one long page to read. [`NOTES.md`](NOTES.md) has the research: the editions, the scans, and who made the pictures.

The scripts in [`pictures/`](pictures/README.md) cut all 277 pictures of the English book out of the page scans: 272 in black and 5 color plates. The French pages are usually sharper, so 234 of the black pictures come from a French scan and 38 from the English one. The color plates come from the English scan, because the two books print them in different colors. We have compared all of the pictures with their pages. Their positions, captions, descriptions, and corrections are in `work/en/`.

We did the same with the French edition of 1866, in `work/fr/`. It has 24 pictures that the English book leaves out: 18 color plates, 2 woodcuts, and 4 chapter ornaments. For four others, the English book has a different engraving of the same subject, so we cut out both. The page shows the plates, woodcuts, and engravings in the English text, marked "From the French edition", and the ornaments above and below each chapter. The rest are the pictures of the English book. We recorded their French captions too, but the page shows only the English ones.

The French book prints the names of artists and engravers in 216 of the black pictures, and the English book cut nearly all of those names away. We show the names, and each of those pictures also has a version without them. The finished pictures are in [`book/pictures/`](book/pictures), in up to three sizes so that each screen downloads only what it needs, and the scripts can make larger ones from the scans.

## The book

Moquin-Tandon (1804–1863) died when the book was almost finished. The family published it in Paris in 1865 under the pen name Alfred Frédol, and a larger second edition followed in 1866. The English edition reprints pictures from the French ones, but it leaves out 18 of the 36 full-page plates and removes the artists' credits and many of their signatures.

## What the edition includes

- The full English text, checked against the printed page.
- Every picture in its place, as close to the print as the scans allow.
- The names of the artists and engravers, most of which we took from the French edition.
- The plates, woodcuts, and ornaments that the English edition leaves out.
- A link to the scan from every page and picture, apart from the chapter ornaments.

## Relation to Noah

[Noah](https://github.com/Aias/noah) is our digitization of Webster's 1913 dictionary, with about 3,600 of its engravings. This project grew out of the research into those pictures, and it uses much of the same method.

**What is the same**

- **Reading the text.** Two models transcribe each page without seeing each other's work, a script compares them, and we settle each difference on the page.
- **Cutting out the woodcuts.** The scripts in [`pictures/`](pictures/README.md) find each picture on the page scans and cut it out. Every line in the result comes from the scan, and nothing is redrawn.
- **Telling dirt from ink.** A mark that appears in two printings belongs to the block, and a mark in only one of them is dirt. Here we check the English and French editions against each other.
- **Records.** Noah lists the printing, page, and position of every picture in [`dictionary-pictures.jsonl`](https://github.com/Aias/noah/blob/main/reports/dictionary-pictures.jsonl).

**What is different here**

- The book is continuous prose in chapters, so the website is one long page to read instead of a page for looking up words.
- Noah started from text that volunteers had typed. Project Gutenberg has a [typed copy of the French book](https://www.gutenberg.org/ebooks/69872). We have not found one of the English book, so we copied it from the scans.
- Some of the pictures are color plates, 5 from the English book and 18 more from the French one. The scripts take away the yellow of the paper and leave the colors of the inks.
- Most plates have a named artist and engraver, so we show their names under the pictures. They are listed in [`book/credits.json`](book/credits.json).

## The website

The website is [tandon.barnsworthburning.net](https://tandon.barnsworthburning.net). It's a folder of files, so it doesn't need a server of its own. Everything it needs is in `book/` and `site/`, and Cloudflare builds and publishes it when we merge a change. These commands do the same by hand:

```sh
python3 site/build.py out
bunx wrangler deploy
```

[`book/subjects.json`](book/subjects.json) lists the animals, people, and topics that come up in more than one chapter, each with a pattern for the words that the book uses for it. The index gives the page where each of them first comes up in a chapter. The subjects and pages that the printed index leaves out are in gray.

After you change a picture with the scripts in [`pictures/`](pictures/README.md), run `uv run site/pictures.py` to save the copies for the page. `uv run site/cover.py` makes the cover, the browser icon, and the bookplate again from the scans of the [bindings](NOTES.md#the-bindings).

A link to the website shows a picture of the cover, with a larger stamp and title so that they are clear at a small size. After you change the cover, build the page and then make that picture again:

```sh
bunx playwright screenshot --channel chrome --viewport-size 1200,630 "file://$PWD/site/share-preview.html" book/cover/share-preview.jpg
```

## License

Anyone may use, change, and share this work, for any purpose.

- **The book:** the text and the pictures were printed in the 1860s and are in the public domain.
- **What we made from it:** [CC0](book/LICENSE), with no conditions. That includes the transcription, the corrections, the translated captions, the finished pictures and their descriptions, everything in `book/` and `work/`, and our notes. You don't have to ask us or credit us.
- **Code:** the [GNU General Public License](LICENSE), version 3 or later, for the scripts in `pictures/`, `text/`, and `site/`. If you share a changed version, you share its code under this license too.
- **Fonts:** Sorts Mill Goudy is under the [SIL Open Font License](site/fonts/SortsMillGoudy-OFL.txt). Goudy Initialen, for the first letter of a chapter, is under the [LaTeX Project Public License](https://www.latex-project.org/lppl/). Our file is a web version of Dieter Steffmann's [original](https://ctan.org/pkg/initials), with only the 13 letters that start a chapter.
