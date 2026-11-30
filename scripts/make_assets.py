"""Rebuilds the demo page, the stills, the animated demo and the social image from made-up sessions.

Needs Playwright with Chrome, plus gifski and ffmpeg on PATH (``pip install playwright``); the tool itself
needs none of them. Reads only ``examples/``: nothing here touches a real session.
"""

import base64
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "skills" / "agent-timeline" / "agent_timeline.py"
SHOWCASE = ROOT / "examples" / "showcase"
SESSION = SHOWCASE / "5a1c9e02.jsonl"
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
VIEW_W = 1100
FPS = 12
OUT_W = 880
CAPTION_CSS = """
#cap{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:50;background:rgba(14,17,22,.9);color:#fff;
 font:600 24px/1.25 "Helvetica Neue",Helvetica,Arial,sans-serif;padding:12px 22px;border-radius:12px;opacity:0;white-space:nowrap;
 box-shadow:0 6px 24px rgba(0,0,0,.25)}
#cap small{display:inline-block;background:#e0c46a;color:#14181f;border-radius:6px;padding:1px 8px;margin-right:12px;font-size:17px}
#hook,#cta{position:fixed;inset:0;z-index:40;background:#0b0f14;overflow:hidden;transform-origin:center}
#lines{position:absolute;left:18px;top:0;font:12px/15px ui-monospace,Menlo,monospace;color:#6c7f96;white-space:pre;opacity:.5}
#hookt{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;text-align:center;
 background:radial-gradient(ellipse at center,rgba(11,15,20,.92) 30%,rgba(11,15,20,.2) 80%);color:#fff;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
#hookt b{font:700 76px/1.05 Georgia,serif;letter-spacing:-2px}#hookt i{font:italic 400 54px/1.1 Georgia,serif;color:#e0c46a}
#cta{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:22px;color:#fff;text-align:center;font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
#cta b{font:700 64px/1.05 Georgia,serif;letter-spacing:-1.5px}
#cta code{font:600 22px ui-monospace,Menlo,monospace;background:#1b222c;border:1px solid #2f3a49;border-radius:10px;padding:14px 22px;color:#e8edf3}
#cta span{font-size:21px;color:#9fb0c4}
.kpis{grid-template-columns:repeat(7,1fr)!important}.kpi b{font-size:19px!important}.kpi small{font-size:11px}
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
    shutil.copy(DOCS / "demo.html", DOCS / "index.html")
    return DOCS / "demo.html"


def transcript_lines() -> str:
    """Compact, truncated JSON lines of the made-up session: the messy log the hook scrolls through."""
    lines = []
    for f in [SESSION, *sorted((SHOWCASE / SESSION.stem / "subagents").glob("agent-*.jsonl"))]:
        lines += [ln.strip()[:150] for ln in f.read_text(encoding="utf-8").splitlines()]
    return "\n".join(lines[:260])


def open_page(browser, url: str, scheme: str = "light", height: int = 760, scale: float = 1):
    ctx = browser.new_context(viewport={"width": VIEW_W, "height": height}, timezone_id="America/New_York",
                              locale="en-US", color_scheme=scheme, device_scale_factor=scale)
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_selector("#main rect")
    page.add_style_tag(content=CAPTION_CSS)
    return ctx, page


def facts(page: Page) -> dict:
    return page.evaluate("""() => {
      const hw = D.rows.map((r, i) => [r, i]).filter(([r]) => r[3] === 'human wait').sort((a, b) => b[0][2] - a[0][2])[0];
      const asy = D.rows.map((r, i) => [r, i]).filter(([r]) => r[3] === 'async wait' && blockOf(r[5], r[2]).some(b => b[0] >= 0))
        .sort((a, b) => b[0][2] - a[0][2])[0];
      return {span: D.span, human: {i: hw[1], s: hw[0][0], w: hw[0][1]}, async: {i: asy[1], s: asy[0][0], w: asy[0][1]},
              top: M.getBoundingClientRect().top + scrollY, save: document.getElementById('savebig').textContent};
    }""")


def set_view(page: Page, v0: float, v1: float) -> None:
    page.evaluate("([a, b]) => { v0 = a; v1 = b; clamp(); draw(); }", [v0, v1])


def stills(browser, url: str) -> None:
    for scheme in ("light", "dark"):
        ctx, page = open_page(browser, url, scheme, height=1180, scale=2)
        f = facts(page)
        page.evaluate("([i]) => { pinned = i; show(i); }", [f["human"]["i"]])
        page.mouse.move(2, 2)
        page.screenshot(path=str(ASSETS / f"hero-{scheme}.png"), clip={"x": 0, "y": 0, "width": VIEW_W, "height": 1150})
        w = f["human"]["w"] / 0.62
        set_view(page, f["human"]["s"] - 0.19 * w, f["human"]["s"] + 0.81 * w)
        page.screenshot(path=str(ASSETS / f"zoom-{scheme}.png"), clip={"x": 0, "y": f["top"] - 40, "width": VIEW_W, "height": 640})
        page.evaluate("() => { reset(); pinned = null; }")
        page.locator("#critcard").screenshot(path=str(ASSETS / f"critical-path-{scheme}.png"))
        ctx.close()


def social(browser) -> None:
    ctx, page = open_page(browser, (DOCS / "demo.html").resolve().as_uri(), "light", height=900, scale=1)
    chart = ASSETS / "_chart.png"
    page.locator("#main").screenshot(path=str(chart))
    ctx.close()
    ctx = browser.new_context(viewport={"width": 1280, "height": 640})
    page = ctx.new_page()
    page.set_content(f"""<style>*{{box-sizing:border-box;margin:0}}body{{width:1280px;height:640px;background:#f4f1ea;color:#16140f;
      font-family:"Helvetica Neue",Helvetica,Arial,sans-serif;position:relative;overflow:hidden}}
      h1{{position:absolute;left:48px;top:40px;font:400 66px/1.04 Georgia,serif;letter-spacing:-1.6px}}h1 em{{color:#a8421f}}
      p{{position:absolute;right:48px;top:52px;width:330px;font-size:19px;line-height:1.4;color:#5b574c}}
      .c{{position:absolute;left:48px;top:236px;width:1184px;height:430px;border:1px solid #cfc9bb;border-radius:8px 8px 0 0;overflow:hidden;background:#fff;
      box-shadow:0 12px 40px rgba(0,0,0,.12)}}.c img{{width:1184px;display:block}}</style>
      <h1>Speed up your agents<br><em>10x through micromanaging.</em></h1>
      <p>agent-timeline shows where a Claude Code, Codex or OpenCode session's time went, then the micromanage skill turns it into rules.</p>
      <div class="c"><img src="data:image/png;base64,{base64.b64encode(chart.read_bytes()).decode()}"></div>""")
    page.wait_for_load_state("load")
    page.screenshot(path=str(ASSETS / "social-preview.png"))
    ctx.close()
    chart.unlink()


class Story:
    """Frame-by-frame state of the animation; ``at(t)`` returns what to draw at second ``t``."""

    HOOK, REVEAL, LANES, ZOOM, CRIT, SAVE, CTA, END = 0.0, 3.4, 6.2, 10.0, 14.6, 18.6, 23.0, 26.0

    def __init__(self, f: dict, tall: int) -> None:
        self.f, self.tall = f, tall
        w = f["human"]["w"] / 0.62
        self.zoom = (f["human"]["s"] - 0.19 * w, f["human"]["s"] + 0.81 * w)
        self.top = f["top"]
        self.table = tall

    def caption(self, t: float) -> tuple[str, float]:
        beats = [(self.REVEAL, self.LANES, "1", "agent-timeline reads the session log and draws it"),
                 (self.LANES, self.ZOOM, "2", "A lane per phase. Subagents, parallelism, the critical path in red"),
                 (self.ZOOM, self.CRIT, "3", "Zoom in: it sat 20 minutes waiting on you"),
                 (self.CRIT, self.SAVE, "4", "Waiting on a subagent? It names which one"),
                 (self.SAVE, self.CTA, "5", "What to change, biggest saving first")]
        for a, b, n, text in beats:
            if a <= t < b:
                alpha = min(1, (t - a) / 0.35, (b - t) / 0.35)
                return f"<small>{n}</small>{text}", max(0.0, alpha)
        return "", 0.0

    def at(self, t: float) -> dict:
        f = self.f
        v0, v1 = 0.0, f["span"]
        scroll = 0.0
        tip = None
        # beat 2: scroll down to the parallelism strip and the subagent rows
        scroll = lerp(0, self.top - 40, ease((t - self.LANES) / 2.4)) if t < self.ZOOM else 0.0
        if t >= self.ZOOM:
            scroll = self.top - 40
        if self.ZOOM <= t < self.CRIT:
            k = ease((t - self.ZOOM - 0.6) / 2.2)
            wa, wb = f["span"], self.zoom[1] - self.zoom[0]
            width = math.exp(lerp(math.log(wa), math.log(wb), k))
            centre = lerp(f["span"] / 2, sum(self.zoom) / 2, k)
            v0, v1 = centre - width / 2, centre + width / 2
            tip = ("pin", f["human"]["i"]) if t > self.ZOOM + 2.9 else None
            if t > self.CRIT - 1.0:
                k2 = ease((t - (self.CRIT - 1.0)) / 1.0)
                width = math.exp(lerp(math.log(wb), math.log(wa), k2))
                centre = lerp(sum(self.zoom) / 2, f["span"] / 2, k2)
                v0, v1 = centre - width / 2, centre + width / 2
        if self.CRIT <= t < self.SAVE:
            tip = ("hover", f["async"]["i"]) if t > self.CRIT + 1.0 else None
            scroll = self.top - 40
        if t >= self.SAVE:
            scroll = lerp(self.top - 40, 0, ease((t - self.SAVE) / 1.0))
            if t >= self.SAVE + 2.2:
                scroll = lerp(0, self.table, ease((t - self.SAVE - 2.2) / 1.6))
        count = ease((t - self.SAVE - 0.9) / 1.4) if t >= self.SAVE else 0.0
        hook_a, hook_sy = 1.0, 1.0
        line_off = -t * 380 if t < self.REVEAL else -self.REVEAL * 380 - (t - self.REVEAL) * 200
        if t >= self.REVEAL:
            hook_sy = max(0.015, 1 - ease((t - self.REVEAL) / 1.1))
            hook_a = 1 - ease((t - self.REVEAL - 0.5) / 0.9)
        if t >= self.END - 0.7:  # fade the hook back in: the loop closes on its first frame
            hook_a, hook_sy = ease((t - (self.END - 0.7)) / 0.7), 1.0
            line_off = 0
        cta_a = ease((t - self.CTA) / 0.6) * (1 - ease((t - (self.END - 0.7)) / 0.7)) if t >= self.CTA else 0.0
        cap, cap_a = self.caption(t)
        return dict(v0=v0, v1=v1, scroll=scroll, tip=tip, count=count, hook_a=hook_a, hook_sy=hook_sy, line_off=line_off,
                    hook_t=1 if t < self.REVEAL - 0.2 or t >= self.END - 0.7 else max(0, 1 - (t - (self.REVEAL - 0.2)) / 0.3),
                    cta_a=cta_a, cap=cap, cap_a=cap_a)


APPLY = """(s) => {
  v0 = s.v0; v1 = s.v1; clamp(); draw();
  if (s.tip && s.tip[0] === 'pin') { pinned = s.tip[1]; show(s.tip[1]); }
  else if (s.tip) { pinned = null; show(s.tip[1]); }
  else { pinned = null; document.getElementById('tip').textContent = 'Hover a block to see what was happening. Click to pin it; click empty space to unpin.'; }
  window.scrollTo(0, s.scroll);
  const h = document.getElementById('hook'), c = document.getElementById('cta'), k = document.getElementById('cap');
  h.style.opacity = s.hook_a; h.style.transform = `scaleY(${s.hook_sy})`; h.style.display = s.hook_a <= 0.001 ? 'none' : 'block';
  document.getElementById('lines').style.transform = `translateY(${s.line_off}px)`;
  document.getElementById('hookt').style.opacity = s.hook_t;
  c.style.opacity = s.cta_a; c.style.display = s.cta_a <= 0.001 ? 'none' : 'flex';
  k.innerHTML = s.cap; k.style.opacity = s.cap_a;
  const el = document.getElementById('savebig');
  if (window.__final === undefined) window.__final = el.textContent;
  if (s.count > 0 && s.count < 1) {
    const m = /~([\\d.]+) (h|min|s)/.exec(window.__final), total = parseFloat(m[1]) * {h: 3600, min: 60, s: 1}[m[2]];
    el.textContent = `~${fmt(total * s.count)} could be saved`;
  } else if (s.count === 0 && s.count_phase !== 'done') { el.textContent = window.__final; }
  const sv = document.getElementById('save'); sv.style.transformOrigin = 'left center'; sv.style.transform = (s.count > 0 && s.count < 1) ? 'scale(1.12)' : 'none';
}"""


def story(browser, url: str, workdir: Path) -> Path:
    ctx, page = open_page(browser, url, "light", height=820, scale=1)
    f = facts(page)
    tall = page.evaluate("document.getElementById('sug').getBoundingClientRect().top + scrollY - 120")
    lines = transcript_lines()
    page.evaluate(
        """([lines, total]) => {
          const h = document.createElement('div'); h.id = 'hook';
          h.innerHTML = '<div id="lines"></div><div id="hookt"><b>' + total + ' of agent time.</b><i>Where did it go?</i></div>';
          h.querySelector('#lines').textContent = lines; document.body.appendChild(h);
          const c = document.createElement('div'); c.id = 'cta'; c.style.display = 'none';
          c.innerHTML = '<b>agent-timeline</b><span style="font:italic 400 34px Georgia,serif;color:#e0c46a">Speed up your agents 10x through micromanaging.</span><code>/plugin marketplace add rivusglobal/agent-timeline</code><span>One command. One HTML file. Nothing leaves your machine.</span>';
          document.body.appendChild(c);
          const k = document.createElement('div'); k.id = 'cap'; document.body.appendChild(k);
        }""",
        [lines, page.evaluate("document.querySelector('.kpi b').textContent").replace(" h", " hours")],
    )
    st = Story(f, int(tall))
    frames = workdir / "frames"
    frames.mkdir()
    n = int(st.END * FPS)
    for i in range(n):
        t = i / FPS
        s = st.at(t)
        s["count_op"] = 1
        s["count_phase"] = "pre" if t < st.SAVE else "done"
        page.evaluate(APPLY, s)
        page.screenshot(path=str(frames / f"f{i:04d}.png"))
    ctx.close()
    return frames


def encode(frames: Path) -> None:
    gif = ASSETS / "demo.gif"
    subprocess.run(["gifski", "--fps", str(FPS), "--width", str(OUT_W), "--quality", "60", "-o", str(gif), *sorted(map(str, frames.glob("f*.png")))], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "f%04d.png"), "-vf", f"scale={OUT_W * 2 // 2}:-2",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ASSETS / "demo.mp4")], check=True)
    poster = sorted(frames.glob("f*.png"))[int(Story.SAVE * FPS + 2.2 * FPS)]
    shutil.copy(poster, ASSETS / "poster.png")
    print(f"gif {gif.stat().st_size / 1e6:.1f} MB, mp4 {(ASSETS / 'demo.mp4').stat().st_size / 1e6:.1f} MB")


def main() -> None:
    page_path = build_pages()
    ASSETS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        url = page_path.resolve().as_uri()
        stills(browser, url)
        social(browser)
        with tempfile.TemporaryDirectory() as d:
            work = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(d)  # keep the frames to inspect them
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            frames = story(browser, url, work)
            encode(frames)
        browser.close()


if __name__ == "__main__":
    main()
