# Copying a page

Two readers copy every page of the book without seeing each other's text, so that the places where they differ show where one of them misread. Copy what is printed, even where it looks like a mistake. Do not look at any other text of the book.

Each page scan is cut in two pieces, `<page>-1.png` for the top and `<page>-2.png` for the bottom. They make one text, `<page>.txt`. Write one line for each printed line, in the order of the page:

- Leave a hyphen at the end of a line where it is printed, and do not join the word.
- Start the first line of an indented paragraph with `¶ `.
- Leave an empty line where the page has more space than usual between two paragraphs. Do not leave one around pictures, captions, and headings.
- Put `*asterisks*` around italics. If a comma or period after an italic word could be either, leave it outside. If italics run over two lines, close them at the end of the first line and open them again on the next.
- Copy accents, `æ`, `œ`, and `—` as they are printed, and use curly quotation marks. Write no space before `;`, `:`, `!`, or `?`, even though the book prints a thin one.
- Write a fraction such as one half as `1/2`, and letters that follow it directly after it: `1/250th`.
- Write `[?]` directly after a word that you cannot read with certainty.

Mark everything that is not running text:

- `[head] ` starts the line at the top of the page, with the page number where it is printed: `[head] 42 THE WORLD OF THE SEA.` If the first pages of the book have no number, write the one that they should have in brackets: `[head] [v]`.
- `[title] ` starts a chapter number or a heading.
- `[picture]` stands for a picture. Write it once for each picture, directly before its caption, and leave out numbers and letters inside the drawing. If two pictures are side by side, write the left one and its caption first.
- `[caption] ` starts each line of a caption.
- `[foot] ` starts a printer's mark at the bottom of the page, such as `[foot] E 2`.
- `[note] ` starts each line of a footnote. Put the mark that leads to it in brackets, as in `livid.[*]`, so that nobody takes the star for italics.
- `[line] ` starts each line that stands on its own, such as a line of a poem, a signature, or a line of the title page.
- `[row] ` starts each row of a table, the contents, or the index. Put ` | ` between the columns instead of dots or spaces. If an entry runs over two lines, leave `[row]` out of the second. If a page has two columns of entries, write the left one first.

Leave out library stamps and handwriting.
