# Tandon

Tandon is a plan for a digital edition of _The World of the Sea_ (London: Cassell, Petter and Galpin, 1869). The Rev. H. Martyn Hart translated and enlarged it from _Le monde de la mer_, a popular natural history of the ocean by the French naturalist Alfred Moquin-Tandon.

Nothing has been transcribed yet. [`NOTES.md`](NOTES.md) has the research so far: the editions, the scans, and who made the pictures. The scripts in [`pictures/`](pictures/README.md) cut all 277 pictures out of the page scans: 272 in black and 5 color plates. The French pages are usually sharper, so 234 of the black pictures come from a French scan and 38 from the English one. The color plates come from the English scan, because the two books print them in different colors. We have compared all of the pictures with their pages. Their positions, captions, descriptions, and corrections are in `work/en/`. The French book prints the names of artists and engravers in 216 of the black pictures, and the English book cut nearly all of those names away. We show the names, and each of those pictures also has a version without them. The pictures themselves are not in the repository, but the scripts can make them again.

## The book

Moquin-Tandon (1804–1863) died when the book was almost finished. The family published it in Paris in 1865 under the pen name Alfred Frédol, and a larger second edition followed in 1866. The English edition reprints pictures from the French ones, but it leaves out 18 of the 36 full-page plates and removes the artists' credits and many of their signatures.

## Aims

- Publish the full English text, checked against the printed page.
- Show every picture in its place, as close to the print as the scans allow.
- Credit the artists and engravers again, using the French edition.
- Add the plates that the English edition leaves out, marked as additions.
- Record the scan and page behind every passage and picture.

## Relation to Noah

[Noah](https://github.com/Aias/noah) is our digitization of Webster's 1913 dictionary, with about 3,600 of its engravings. This project grew out of the research into those pictures, and it can reuse much of the method.

**What we can reuse**

- **Reading the text.** Two models transcribe each page without seeing each other's work, a script compares them, and we settle each difference on the page.
- **Cutting out the woodcuts.** The scripts in [`pictures/`](pictures/README.md) find each picture on the page scans and cut it out. Every line in the result comes from the scan, and nothing is redrawn.
- **Telling dirt from ink.** A mark that appears in two printings belongs to the block, and a mark in only one of them is dirt. Here the English and French editions can check each other.
- **Records.** Noah lists the printing, page, and position of every picture in [`dictionary-pictures.jsonl`](https://github.com/Aias/noah/blob/main/reports/dictionary-pictures.jsonl).

**What is different here**

- The book is continuous prose in chapters, so it needs a reading layout instead of a lookup page.
- Noah started from text that volunteers had typed. We have not looked for a typed copy of this book, so we may have to start from the scans.
- Five of the pictures are color plates. The scripts take away the yellow of the paper and leave the colors of the inks.
- Most plates have a named artist and engraver, so credits can be part of the data from the start.

## Open questions

- Is it worth scanning a printed copy at 600 dots per inch or more? It could show finer lines than any scan online, above all in the French skies.
- Which woodcuts does the English edition leave out? We have compared the plates one by one, but not the woodcuts.
- Which license should we use? Noah puts its pictures under CC0 and its code under the GPL.
