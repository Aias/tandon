"""Makes the pictures for the page from the finished cutouts, and lists them in book/pictures.json.

uv run site/pictures.py
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).parent.parent
FOLDER = ROOT / "book/pictures"
SHARPEST = 1500
SMALLER = [600, 1100]


def save(image, name):
    """More than one thread would split the picture into tiles, which makes the file larger."""
    image.save(FOLDER / f"{name}.avif", quality=80, max_threads=1)


def make(edition, picture, alt):
    """Saves a picture at the widths that the page offers. A French one can be turned or straightened, so its printed width comes from the cutout."""
    name, source = picture["id"], picture["source"]
    image = Image.open(edition / f"straight/{name}.png").convert("RGBA")
    left, _, right, _ = picture["rect"]
    inches = image.width / source["ppi"] if name.startswith("b") else (right - left) / picture["ppi"]
    image.thumbnail((SHARPEST, SHARPEST * 2))
    smaller = [width for width in SMALLER if width < image.width * 0.9]
    for width in smaller:
        save(image.resize((width, round(image.height * width / image.width)), Image.LANCZOS), f"{name}-{width}")
    save(image, name)
    listed = {"id": name, "scan": Path(source["scan"]).stem, "width": image.width, "height": image.height, "smaller": smaller, "inches": round(inches, 5), "alt": alt,
              "signatures": [piece["text"] for piece in picture["lettering"] if piece["kind"] == "signature"]}
    return listed | ({"pages": picture["pages"]} if "pages" in picture else {})


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    jobs = []
    with ThreadPoolExecutor() as pool:
        for edition in (ROOT / "work/en", ROOT / "work/fr"):
            alt = {answer["id"]: answer["alt"] for path in edition.glob("answers-*.jsonl") for answer in map(json.loads, path.read_text().splitlines()) if "alt" in answer}
            pictures = json.loads((edition / "straight/pictures.json").read_text())
            jobs += [pool.submit(make, edition, picture, alt.get(picture["id"], "")) for picture in pictures if "source" in picture]
    lines = ",\n".join("  " + json.dumps(job.result(), ensure_ascii=False) for job in jobs)
    (ROOT / "book/pictures.json").write_text(f"[\n{lines}\n]\n")
