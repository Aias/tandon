"""Asks TypeSafe's Jev model how many pictures a page has, and where the first one is."""
import base64
import io
import json
import os
import time
import urllib.error
import urllib.request

from PIL import Image

MODEL = "jev-1.16.0"
LONGEST_SIDE = 1568
QUESTIONS = {
    "count": {
        "type": "choice",
        "instructions": "How many separate engraved illustrations are printed on `page`? Several drawings above one shared caption count as one illustration.",
        "criteria": {"none": "The page has only text, or is blank", "one": "One illustration", "several": "Two or more illustrations, each with its own caption"},
    },
    "color": {"type": "noul", "instructions": "The illustration on `page` is printed in inks of several colors. Black ink on yellowed paper is one color."},
    "upright": {"type": "noul", "instructions": "The words and the picture on `page` stand upright, so nobody has to turn the page to read it."},
    "picture": {"type": "box", "instructions": "the whole engraved illustration in `page`, with all of its parts, without its caption and the running text"},
}


def look(scan):
    """Returns "none", "one", or "several", whether the page is in color and upright, and a box accurate to about a hundredth of the page."""
    page, data = Image.open(scan).convert("RGB"), io.BytesIO()
    small = page.copy()
    small.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    small.save(data, "JPEG", quality=90)
    body = {
        "model": MODEL, "state": {"page": "scan"}, "questions": QUESTIONS,
        "assets": {"scan": {"type": "image", "format": "jpeg", "data_base64": base64.b64encode(data.getvalue()).decode()}},
    }
    headers = {"Authorization": f"Bearer {os.environ['TYPESAFE_API_KEY']}", "Content-Type": "application/json", "TypeSafe-Danger-Zone-Images": "true", "User-Agent": "python"}
    request = urllib.request.Request("https://api.typesafe.ai/v1/systemone", json.dumps(body).encode(), headers)
    for wait in (2, 8, 30, None):
        try:
            answers = json.load(urllib.request.urlopen(request, timeout=60))["answers"]
            break
        except urllib.error.HTTPError as error:
            if error.code not in (429, 529) or wait is None:
                raise
            time.sleep(wait)
    box = answers["picture"]["box"]
    return answers["count"]["choice"], answers["color"]["noul"] > .5, answers["upright"]["noul"] > .5, [round(box[side] * size) for side, size in zip(("left", "top", "right", "bottom"), page.size * 2)]
