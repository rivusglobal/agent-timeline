"""Rebuilds docs/demo.html and the screenshots and GIF from the made-up sample session.

Needs Playwright with Chrome and Pillow (``pip install playwright pillow``); the tool itself needs neither.
Nothing here reads a real session.
"""

import io
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "sample-session.jsonl"
DEMO = ROOT / "docs" / "demo.html"
OUT = (ROOT / "assets", ROOT / "docs" / "assets")
LANE_H, LANE_TOP = 22, 6
GIF_SIZE = (1100, 830)
CAPTION_H = 30


def build_page() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(SAMPLE)], check=True)
    subprocess.run(
        [sys.executable, str(ROOT / "skills" / "agent-timeline" / "agent_timeline.py"), str(SAMPLE), "--out", str(DEMO)],
        check=True,
    )


def block(page: Page, phase: str, nth: int = 0) -> tuple[float, float]:
    """Centre of the nth drawn block in a phase lane."""
    box = page.evaluate(
        """([phase, nth]) => {
          const y = LANE_TOP_ + laneOf[phase] * LH;
          const rects = [...document.querySelectorAll('#main rect')].filter(r => +r.getAttribute('y') === y);
          const b = rects[nth].getBoundingClientRect();
          return [b.x + b.width / 2, b.y + b.height / 2];
        }""".replace("LANE_TOP_", str(LANE_TOP)),
        [phase, nth],
    )
    return box[0], box[1]


def frame(page: Page, caption: str) -> Image.Image:
    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    draw = ImageDraw.Draw(shot)
    draw.rectangle([0, GIF_SIZE[1] - CAPTION_H, GIF_SIZE[0], GIF_SIZE[1]], fill=(17, 17, 17))
    draw.text((12, GIF_SIZE[1] - CAPTION_H + 7), caption, fill=(255, 255, 255), font=ImageFont.load_default(size=15))
    return shot


def main() -> None:
    build_page()
    url = DEMO.resolve().as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        ctx = browser.new_context(viewport={"width": 1200, "height": 900}, timezone_id="America/New_York", locale="en-US")
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector("#main rect")
        page.mouse.move(5, 5)
        page.screenshot(path=str(ROOT / "assets" / "hero.png"), full_page=True)
        x, y = block(page, "human wait")
        page.mouse.click(x, y)
        page.screenshot(path=str(ROOT / "assets" / "hover.png"), full_page=True)
        ctx.close()

        ctx = browser.new_context(viewport={"width": GIF_SIZE[0], "height": GIF_SIZE[1]}, timezone_id="America/New_York", locale="en-US")
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector("#main rect")
        frames = [frame(page, "A session, one page: a lane per phase")]
        for caption, phase, nth in [
            ("Hover any block, even a 1px one", "reading", 0),
            ("Tests, polling, git: see what each cost", "local commands", 0),
            ("Human wait: the 20 minutes the agent sat waiting on you", "human wait", 0),
            ("Async wait: what the agent was waiting on", "async wait", 0),
        ]:
            page.mouse.move(*block(page, phase, nth))
            frames.append(frame(page, caption))
        page.mouse.move(222, 380)
        for _ in range(6):
            page.mouse.wheel(0, -600)
        page.mouse.move(228, 453)
        frames.append(frame(page, "Scroll to zoom into the first minutes"))
        page.mouse.move(290, 365)
        frames.append(frame(page, "Hover the hairlines: every tool call answers"))
        page.mouse.dblclick(600, 380)
        page.mouse.move(5, 5)
        frames.append(frame(page, "Double-click to reset"))
        browser.close()
    frames[0].save(ROOT / "assets" / "demo.gif", save_all=True, append_images=frames[1:], duration=1800, loop=0, optimize=True)
    for d in OUT[1:]:
        for name in ("hero.png", "hover.png", "demo.gif"):
            shutil.copy(OUT[0] / name, d / name)


if __name__ == "__main__":
    main()
