"""Rebuilds the demo page, the stills, the animated demo and the social image from made-up sessions.

Needs Playwright with Chrome and Pillow (``pip install playwright pillow``), plus ffmpeg and gifski on PATH;
the tool itself needs none of them. README media stays light: stills are 880 px WebP, the poster is one static
frame, the GIF is under 600 KB. Reads only ``examples/``: nothing here touches a real session.
"""

import base64
import io
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from front_page import front_page
from PIL import Image
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "skills" / "diagnosis" / "diagnosis.py"
SHOWCASE = ROOT / "examples" / "showcase"
SESSION = SHOWCASE / "5a1c9e02.jsonl"
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
VIEW_W = 1100
FPS = 12
OUT_W = 880
GIF_FPS, GIF_W, GIF_QUALITY = 6, 640, 25  # gifski; GIF_FPS must divide FPS. Keeps the README animation under 600 KB
SPEED = 1.4  # the story is played 1.4x faster so the loop is short enough for that size
SHOT_W, WEBP_QUALITY = 880, 80  # README column width; shots are taken at 2x and downsized
CAPTION_CSS = """
#cap{position:fixed;left:24px;bottom:24px;z-index:50;background:#0c0d0f;color:#ecece8;border:1px solid #3a3d42;
 font:700 17px/1.3 "JBM",ui-monospace,monospace;padding:10px 16px;opacity:0;white-space:nowrap}
#cap b{color:#d4ff3a}
#hook,#cta{position:fixed;inset:0;z-index:40;background:#0c0d0f;color:#ecece8;display:flex;flex-direction:column;justify-content:center;
 padding:0 64px;font-family:"JBM",ui-monospace,monospace}
#hn{font:700 210px/1 "JBM",monospace;letter-spacing:-10px;color:#d4ff3a}
#ht{font:400 26px/1.4 "JBM",monospace;margin-top:18px;max-width:900px}
#hs{font:400 15px/1.4 "JBM",monospace;color:#8d9097;margin-top:26px}
#cta b{font:700 58px/1.1 "JBM",monospace;letter-spacing:-2px}#cta b i{font-style:normal;color:#d4ff3a}
#cta code{display:block;margin-top:34px;font:700 20px "JBM",monospace;border:1px solid #3a3d42;padding:14px 18px;width:max-content;color:#ecece8}
#cta span{font:400 15px "JBM",monospace;color:#8d9097;margin-top:18px}
#tick{position:fixed;right:24px;bottom:24px;z-index:45;background:#0c0d0f;border:1px solid #3a3d42;padding:10px 16px;font:400 14px "JBM",monospace;color:#8d9097;opacity:0;text-align:right}
#tick b{display:block;font:700 44px/1 "JBM",monospace;color:#d4ff3a;letter-spacing:-2px}
#sug li.hit{outline:1px solid #d4ff3a;outline-offset:6px}
"""


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def lerp(a: float, b: float, x: float) -> float:
    return a + (b - a) * x


def build_pages() -> Path:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_showcase.py"), str(SHOWCASE)], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(ROOT / "examples" / "sample-session.jsonl")], check=True)
    subprocess.run([sys.executable, str(TOOL), str(SESSION), "--out", str(DOCS / "demo.html")], check=True)
    (DOCS / "index.html").write_text(front_page((DOCS / "demo.html").read_text()), encoding="utf-8")
    return DOCS / "demo.html"


def save_webp(png: bytes, path: Path, width: int = SHOT_W) -> None:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    img.save(path, "WEBP", quality=WEBP_QUALITY, method=6)


def open_page(browser, url: str, scheme: str = "dark", height: int = 820, scale: float = 1):
    ctx = browser.new_context(viewport={"width": VIEW_W, "height": height}, timezone_id="America/New_York",
                              locale="en-US", color_scheme=scheme, device_scale_factor=scale)
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_selector("#main rect")
    page.add_style_tag(content=CAPTION_CSS)
    return ctx, page


def facts(page: Page) -> dict:
    return page.evaluate("""() => {
      const sdk = SUBS.findIndex(s => /SDK/.test(s.desc));
      const attempt = SUBS[sdk].segs.findIndex(g => /attempt 3/.test(g[4] || ''));
      const items = [...document.querySelectorAll('#sug li')].map(li => {
        const m = /about ([\\d.]+) (min|h|s)/.exec(li.innerText.split('\\n')[0]);
        return m ? parseFloat(m[1]) * {h: 3600, min: 60, s: 1}[m[2]] : 0;
      });
      const total = document.getElementById('savebig').textContent;
      const tm = /([\\d.]+) (min|h|s)/.exec(total);
      const totalSec = parseFloat(tm[1]) * {h: 3600, min: 60, s: 1}[tm[2]];
      return {span: D.span, real: D.real_span, sdk, attempt, a: toDisp(SUBS[sdk].start), b: toDisp(SUBS[sdk].end), items,
              total, totalSec, top: M.getBoundingClientRect().top + scrollY,
              sug: document.getElementById('sug').getBoundingClientRect().top + scrollY};
    }""")


def set_view(page: Page, v0: float, v1: float) -> None:
    page.evaluate("([a, b]) => { v0 = a; v1 = b; clamp(); draw(); }", [v0, v1])


def zoom_window(f: dict) -> tuple[float, float]:
    width = (f["b"] - f["a"]) * 1.3
    centre = (f["a"] + f["b"]) / 2
    return centre - width / 2, centre + width / 2


def stills(browser, url: str) -> None:
    for scheme in ("light", "dark"):
        ctx, page = open_page(browser, url, scheme, height=1180, scale=2)
        f = facts(page)
        page.mouse.move(2, 2)
        save_webp(page.screenshot(clip={"x": 0, "y": 0, "width": VIEW_W, "height": 1150}), ASSETS / f"hero-{scheme}.webp")
        set_view(page, *zoom_window(f))
        page.evaluate("([i, k]) => { pinned = -1; showSub(i, k); }", [f["sdk"], f["attempt"]])
        save_webp(page.screenshot(clip={"x": 0, "y": f["top"] - 40, "width": VIEW_W, "height": 680}), ASSETS / f"zoom-{scheme}.webp")
        page.evaluate("() => { reset(); pinned = null; }")
        save_webp(page.locator("#critcard").screenshot(), ASSETS / f"critical-path-{scheme}.webp")
        ctx.close()


def social(browser, total: str, wall: str) -> None:
    ctx, page = open_page(browser, (DOCS / "demo.html").resolve().as_uri(), "dark", height=900, scale=1)
    chart = ASSETS / "_chart.png"
    page.locator("#main").screenshot(path=str(chart))
    ctx.close()
    ctx = browser.new_context(viewport={"width": 1280, "height": 640})
    page = ctx.new_page()
    page.set_content(f"""<style>*{{box-sizing:border-box;margin:0}}body{{width:1280px;height:640px;background:#0c0d0f;color:#ecece8;
      font-family:Menlo,"SF Mono",Consolas,monospace;position:relative;overflow:hidden}}
      .n{{position:absolute;left:44px;top:24px;font:700 100px/1 Menlo,monospace;letter-spacing:-6px;color:#d4ff3a}}
      p{{position:absolute;left:52px;top:150px;width:540px;font-size:23px;line-height:1.4}}
      small{{position:absolute;left:52px;top:250px;color:#8d9097;font-size:15px}}
      .c{{position:absolute;left:640px;top:40px;width:600px;height:560px;overflow:hidden;border:1px solid #3a3d42;background:#0c0d0f}}
      .c img{{height:560px;display:block}}
      h2{{position:absolute;left:52px;bottom:44px;font:700 30px/1.25 Menlo,monospace;letter-spacing:-1px;width:560px}}</style>
      <div class="n">{total}</div>
      <p>of a {wall} agent session could have been saved.</p><small>an estimate, read from the session's own log</small>
      <div class="c"><img src="data:image/png;base64,{base64.b64encode(chart.read_bytes()).decode()}"></div>
      <h2>micromanage-agents<br>Find the time your agent wasted.</h2>""")
    page.wait_for_load_state("load")
    page.screenshot(path=str(ASSETS / "social-preview.png"))
    ctx.close()
    chart.unlink()


class Story:
    """Frame-by-frame state of the animation; ``at(t)`` returns what to draw at second ``t``."""

    HOOK, TO_PAGE, REVEAL, LANES, ZOOM, WIDE, TICK, CTA, END = 0.0, 2.8, 4.0, 7.4, 10.6, 16.4, 18.6, 23.6, 26.4

    def __init__(self, f: dict) -> None:
        self.f = f
        self.zoom = zoom_window(f)
        self.chart = f["top"] - 40

    def caption(self, t: float) -> tuple[str, float]:
        beats = [(self.REVEAL + 0.4, self.LANES, "read from the log, nothing sent anywhere"),
                 (self.ZOOM + 1.2, self.WIDE - 0.4, "the worst offender: the same command, <b>five times</b>"),
                 (self.TICK + 0.2, self.CTA - 0.4, "minutes left, as each fix is applied <b>(estimates)</b>")]
        for a, b, text in beats:
            if a <= t < b:
                return text, min(1, (t - a) / 0.3, (b - t) / 0.3)
        return "", 0.0

    def at(self, t: float) -> dict:
        f = self.f
        v0, v1 = 0.0, f["span"]
        tip, hit = None, -1
        scroll = lerp(0, self.chart, ease((t - self.LANES) / 2.2)) if t < self.ZOOM else self.chart
        if self.ZOOM <= t < self.WIDE:
            k = ease((t - self.ZOOM) / 2.4)
            wa, wb = f["span"], self.zoom[1] - self.zoom[0]
            width = math.exp(lerp(math.log(wa), math.log(wb), k))
            centre = lerp(f["span"] / 2, sum(self.zoom) / 2, k)
            v0, v1 = centre - width / 2, centre + width / 2
            tip = ("sub", f["sdk"], -1) if t > self.ZOOM + 2.4 else None
            if t > self.ZOOM + 3.4:
                tip = ("sub", f["sdk"], f["attempt"])
            if t > self.WIDE - 1.0:
                k2 = ease((t - (self.WIDE - 1.0)) / 1.0)
                width = math.exp(lerp(math.log(wb), math.log(wa), k2))
                centre = lerp(sum(self.zoom) / 2, f["span"] / 2, k2)
                v0, v1 = centre - width / 2, centre + width / 2
        if t >= self.WIDE:
            scroll = lerp(self.chart, f["sug"] - 120, ease((t - self.WIDE) / 1.6))
        applied = 0.0
        if t >= self.TICK:
            for i in range(min(len(f["items"]), 5)):
                start = self.TICK + 0.4 + i * 0.9
                applied += f["items"][i] * ease((t - start) / 0.5)
                if t >= start:
                    hit = i
        left = f["totalSec"] - applied * f["totalSec"] / sum(f["items"])  # the findings overlap: scale them to the headline
        hook_a = 1.0 if t < self.TO_PAGE else 1 - ease((t - self.TO_PAGE) / 0.9)
        cta_a = ease((t - self.CTA) / 0.6) if t >= self.CTA else 0.0
        if t >= self.END - 0.5:
            cta_a, hook_a = 1 - ease((t - (self.END - 0.5)) / 0.5), ease((t - (self.END - 0.5)) / 0.5)
        cap, cap_a = self.caption(t)
        return dict(v0=v0, v1=v1, scroll=scroll, tip=tip, hit=hit, left=left, tick_a=1 if self.TICK <= t < self.CTA else 0,
                    hook_a=max(0.0, hook_a), cta_a=max(0.0, cta_a), cap=cap, cap_a=cap_a)


APPLY = """(s) => {
  v0 = s.v0; v1 = s.v1; clamp(); draw();
  if (s.tip) { pinned = -1; showSub(s.tip[1], s.tip[2] >= 0 ? s.tip[2] : undefined); }
  else { pinned = null; document.getElementById('tip').textContent = 'Hover a block to see what was happening. Click to pin it; click empty space to unpin.'; }
  window.scrollTo(0, s.scroll);
  const set = (id, a, disp) => { const e = document.getElementById(id); e.style.opacity = a; e.style.display = a <= 0.001 ? 'none' : disp; };
  set('hook', s.hook_a, 'flex'); set('cta', s.cta_a, 'flex');
  const k = document.getElementById('cap'); k.innerHTML = s.cap; k.style.opacity = s.cap_a;
  const tk = document.getElementById('tick'); tk.style.opacity = s.tick_a;
  tk.innerHTML = '<b>' + fmt(Math.max(0, s.left)) + '</b>left to fix';
  document.querySelectorAll('#sug li').forEach((li, i) => li.classList.toggle('hit', i === s.hit));
}"""


def story(browser, url: str, workdir: Path) -> Path:
    ctx, page = open_page(browser, url, "dark", height=820, scale=1)
    f = facts(page)
    wall = page.evaluate("fmt(D.real_span)")
    page.evaluate(
        """([total, wall]) => {
          const h = document.createElement('div'); h.id = 'hook';
          h.innerHTML = '<div id="hn"></div><div id="ht"></div><div id="hs">an estimate, read from the session log</div>';
          h.querySelector('#hn').textContent = total;
          h.querySelector('#ht').textContent = 'of a ' + wall + ' agent session could have been saved.';
          document.body.appendChild(h);
          const c = document.createElement('div'); c.id = 'cta'; c.style.display = 'none';
          c.innerHTML = '<b>micromanage-agents</b><b><i>Find the time your agent wasted.</i></b><code>/plugin marketplace add rivusglobal/micromanage-agents</code><span>It reads the session log on your machine and sends nothing anywhere.</span>';
          document.body.appendChild(c);
          const k = document.createElement('div'); k.id = 'cap'; document.body.appendChild(k);
          const t = document.createElement('div'); t.id = 'tick'; document.body.appendChild(t);
        }""",
        [f["total"], wall],
    )
    st = Story(f)
    frames = workdir / "frames"
    frames.mkdir()
    for i in range(int(st.END / SPEED * FPS)):
        page.evaluate(APPLY, st.at(i * SPEED / FPS))
        page.screenshot(path=str(frames / f"f{i:04d}.png"))
    ctx.close()
    return frames


def page_numbers(browser, url: str) -> tuple[str, str]:
    ctx, page = open_page(browser, url, "dark")
    out = (facts(page)["total"], page.evaluate("fmt(D.real_span)"))
    ctx.close()
    return out


def encode(frames: Path) -> None:
    gif = ASSETS / "demo.gif"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "f%04d.png"), "-vf", f"scale={OUT_W * 2 // 2}:-2",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ASSETS / "demo.mp4")], check=True)
    sampled = frames.parent / "gif_frames"
    sampled.mkdir()
    for n, src in enumerate(sorted(frames.glob("f*.png"))[:: FPS // GIF_FPS]):
        shutil.copy(src, sampled / f"g{n:04d}.png")
    subprocess.run(["gifski", "--quiet", "--fps", str(GIF_FPS), "--width", str(GIF_W), "--quality", str(GIF_QUALITY), "-o", str(gif),
                    *map(str, sorted(sampled.glob("g*.png")))], check=True)
    poster = sorted(frames.glob("f*.png"))[int((Story.ZOOM + 4.4) / SPEED * FPS)]
    save_webp(poster.read_bytes(), ASSETS / "poster.webp")
    print(f"gif {gif.stat().st_size / 1e3:.0f} KB, mp4 {(ASSETS / 'demo.mp4').stat().st_size / 1e6:.1f} MB")


def main() -> None:
    page_path = build_pages()
    ASSETS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        url = page_path.resolve().as_uri()
        stills(browser, url)
        social(browser, *page_numbers(browser, url))
        with tempfile.TemporaryDirectory() as d:
            work = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(d)  # keep the frames to inspect them
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            frames = story(browser, url, work)
            encode(frames)
        browser.close()


if __name__ == "__main__":
    main()
