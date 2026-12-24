"""Asks the image model which parts of the page belong to each drawing."""
import base64
import io
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from page import load

SIDE, EACH = 2048, 12
MODEL = "gemini-nano-banana-3"
DOLLARS = {"input": 1.5e-6, "thought": 7.5e-6, "image": 30e-6}
PROMPT = (
    "Segment and extract only the engraved drawings, each with all of its drawn ground, shading, distant birds, small size fraction and key letters, "
    "onto a transparent background. Leave out all printed page text, captions, column rules and paper. "
    "Keep every drawing at its original canvas position, scale and edge detail, with every engraved line exactly as it is."
)


def shelve(crops, zoom):
    """Places the crops on as few sheets as it can, tallest first. Returns rows of crop number, x, y, width, and height."""
    sheets = []
    for n in sorted(range(len(crops)), key=lambda n: crops[n][1][1] - crops[n][1][3]):
        x0, y0, x1, y1 = crops[n][1]
        z = min(zoom, (SIDE - 44) / (x1 - x0), (SIDE - 44) / (y1 - y0))
        width, height = int((x1 - x0) * z), int((y1 - y0) * z)
        shelves = [(s["height"] - height, i, j) for i, sheet in enumerate(sheets) if len(sheet["crops"]) < EACH
                   for j, s in enumerate(sheet["shelves"]) if s["height"] >= height and s["x"] + width + 20 <= SIDE]
        if shelves:
            _, i, j = min(shelves)
            sheet, shelf = sheets[i], sheets[i]["shelves"][j]
        else:
            sheet = next((s for s in sheets if len(s["crops"]) < EACH and s["y"] + height + 4 <= SIDE), None)
            if not sheet:
                sheet = {"crops": [], "shelves": [], "y": 20}
                sheets.append(sheet)
            shelf = {"y": sheet["y"], "height": height, "x": 20}
            sheet["shelves"].append(shelf)
            sheet["y"] += height + 24
        sheet["crops"].append((n, shelf["x"], shelf["y"], width, height))
        shelf["x"] += width + 24
    return [s["crops"] for s in sheets]


def ask(path):
    body = {
        "model": MODEL,
        "input": [{"type": "image", "mime_type": "image/png", "data": base64.b64encode(path.read_bytes()).decode()}, {"type": "text", "text": PROMPT}],
        "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": "1:1", "image_size": "2K", "background": "transparent"},
    }
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json", "Api-Revision": "2026-05-20"}
    request = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", json.dumps(body).encode(), headers)
    for wait in (8, 20, 40, 0):
        try:
            reply = json.load(urllib.request.urlopen(request, timeout=320))
        except urllib.error.HTTPError as error:
            print(path.name, error.code, error.read().decode()[:300])
            time.sleep(wait)
            continue
        except (urllib.error.URLError, TimeoutError) as error:
            print(path.name, error)
            time.sleep(wait)
            continue
        images = [c for step in reply.get("steps", []) for c in step.get("content", []) if c.get("type") == "image"]
        if images:
            Image.open(io.BytesIO(base64.b64decode(images[0]["data"]))).save(path.with_name(path.stem + "-answer.png"))
            usage = reply["usage"]
            drawn = sum(m["tokens"] for m in usage["output_tokens_by_modality"] if m["modality"] == "image")
            return usage["total_input_tokens"] * DOLLARS["input"] + usage["total_thought_tokens"] * DOLLARS["thought"] + drawn * DOLLARS["image"]
    raise SystemExit(f"{path.name}: no picture came back")


def ask_about(crops, folder):
    """Sends the crops, given as scan and box, and records where each one stands on its sheet."""
    folder.mkdir(exist_ok=True)
    asked = answers(folder)
    fewest = len(shelve(crops, 1))
    sheets = next(s for s in (shelve(crops, z) for z in (2, 1.75, 1.5, 1.35, 1.2, 1.1, 1)) if len(s) == fewest)
    first = len(list(folder.glob("*-answer.png")))
    paths = []
    for number, sheet in enumerate(sheets, first):
        image = Image.new("L", (SIDE, SIDE), 255)
        for n, x, y, width, height in sheet:
            scan, box = crops[n]
            image.paste(load(scan).crop(box).resize((width, height), Image.LANCZOS), (x, y))
            asked.append({"answer": f"{number:03d}-answer.png", "scan": scan, "crop": box, "at": [x, y, width, height]})
        paths.append(folder / f"{number:03d}.png")
        image.save(paths[-1])
    with ThreadPoolExecutor(6) as pool:
        print(f"asked about {len(crops)} pictures on {len(sheets)} sheets for ${sum(pool.map(ask, paths)):.2f}")
    (folder / "asked.json").write_text(json.dumps(asked, indent=1))


def answers(folder):
    record = folder / "asked.json"
    return json.loads(record.read_text()) if record.exists() else []
