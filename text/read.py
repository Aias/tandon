"""Has a model from OpenAI copy each page with Codex, as the second reader.

uv run text/read.py work/en/text/pieces work/en/text/second worldofsea00moqu_{0049..0068}
"""
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RULES = Path(__file__).with_name("READ.md").read_text()
CODEX = "codex exec --ignore-user-config --ephemeral --skip-git-repo-check --sandbox read-only --web-search disabled --model gpt-6.3-astra --effort low".split()


def read(page, pieces, out):
    images = [str((pieces / f"{page}-{number}.png").resolve()) for number in (1, 2)]
    with tempfile.TemporaryDirectory() as empty:
        answer = Path(empty) / "answer.txt"
        prompt = f"{RULES}\nThe two images are the top and the bottom of one page. Reply with the text of the page and nothing else."
        subprocess.run([*CODEX, "--cd", empty, "--output-last-message", answer, "--image", *images, "--", prompt], check=True, capture_output=True, stdin=subprocess.DEVNULL)
        (out / f"{page}.txt").write_text(answer.read_text().strip() + "\n")
    print(page, flush=True)


if __name__ == "__main__":
    pieces, out, *pages = sys.argv[1:]
    Path(out).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda page: read(page, Path(pieces), Path(out)), pages))
