"""Builds the timeline from the synthetic sample session and checks the numbers it implies."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "agent-timeline" / "agent_timeline.py"


def build(*extra: str) -> tuple[dict, str]:
    with tempfile.TemporaryDirectory() as d:
        sample, out = Path(d, "s.jsonl"), Path(d, "t.html")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(sample)], check=True, capture_output=True)
        subprocess.run([sys.executable, str(SCRIPT), str(sample), "--out", str(out), *extra], check=True, capture_output=True)
        html = out.read_text()
    return json.loads(re.search(r"const D\s*=\s*(\{.*?\});\s*\n", html, re.S).group(1)), html


class Timeline(unittest.TestCase):
    def test_phase_seconds(self):
        data, _ = build()
        total: dict[str, float] = {}
        for row in data["rows"]:
            total[row[3]] = total.get(row[3], 0) + row[2]
        self.assertAlmostEqual(total["human wait"], 20 * 60 + 20, delta=1)  # the human read the PR for 20m20s
        self.assertAlmostEqual(total["async wait"], 14 * 60, delta=1)  # the background suite ran 14m

    def test_terminal_headline_and_stdout_contract(self):
        with tempfile.TemporaryDirectory() as d:
            sample, out = Path(d, "s.jsonl"), Path(d, "t.html")
            subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(sample)], check=True, capture_output=True)
            run = subprocess.run([sys.executable, str(SCRIPT), str(sample), "--out", str(out)], check=True, capture_output=True, text=True)
        self.assertEqual(run.stdout.strip(), str(out))  # stdout is still only the page path
        self.assertIn("agent-timeline: 41 min tracked: 20 min waiting on you, 14 min idle on background work, ", run.stderr)

    def test_claude_project_folder_names_for_every_platform(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from agent_timeline import project_dir_name
        self.assertEqual(project_dir_name("C:\\Users\\me\\my app"), "C--Users-me-my-app")
        self.assertEqual(project_dir_name("/home/me/.config/my_app"), "-home-me--config-my-app")

    def test_short_durations_are_not_rounded_to_zero_minutes(self):
        sys.path.insert(0, str(SCRIPT.parent))
        from agent_timeline import _hours
        self.assertEqual([_hours(5), _hours(59.4), _hours(90), _hours(7200)], ["5 s", "59 s", "2 min", "2.0 h"])

    def test_since_counts_only_the_tail(self):
        full, _ = build()
        tail, _ = build("--since", "10m")
        self.assertAlmostEqual(tail["real_span"], 600, delta=1)
        self.assertAlmostEqual(sum(r[2] for r in tail["rows"]), 600, delta=1)
        self.assertNotIn("human wait", {r[3] for r in tail["rows"]})  # the early phases are gone
        self.assertEqual(build("--since", "2h")[0]["rows"], full["rows"])  # a window longer than the session changes nothing

    def test_since_rejects_a_bad_window(self):
        with tempfile.TemporaryDirectory() as d:
            sample = Path(d, "s.jsonl")
            subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(sample)], check=True, capture_output=True)
            run = subprocess.run([sys.executable, str(SCRIPT), str(sample), "--since", "soon"], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("90m", run.stderr)

    def test_message_text_never_reaches_the_page(self):
        data, html = build()
        label = next(r[6] for r in data["rows"] if r[3] == "human wait")
        self.assertEqual(label, "Waiting for your next prompt")
        for text in ("The client now retries 5xx", "Yes, same for the refunds client", "Agent said"):
            self.assertNotIn(text, html)

    def test_no_detail_drops_every_label(self):
        data, html = build("--no-detail")
        self.assertTrue(all(r[6] == "" for r in data["rows"]))
        self.assertNotIn("payments", html)

    def test_thin_blocks_are_hoverable(self):
        _, html = build()
        self.assertIn("function pick(e)", html)  # lane + time hit test, not exact-rect hit test


class Readme(unittest.TestCase):
    def test_local_images_exist(self):
        text = (ROOT / "README.md").read_text()
        paths = re.findall(r'(?:src|srcset)="(docs/assets/[^"]+)"|\]\((docs/assets/[^)]+)\)', text)
        paths = [a or b for a, b in paths]
        self.assertGreaterEqual(len(paths), 8)
        for path in paths:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_demo_gif_stays_small(self):
        self.assertLess((ROOT / "docs" / "assets" / "demo.gif").stat().st_size, 8_000_000)

    def test_pages_site_is_the_demo(self):
        self.assertEqual((ROOT / "docs" / "index.html").read_bytes(), (ROOT / "docs" / "demo.html").read_bytes())


class Page(unittest.TestCase):
    def test_page_bundles_its_font_and_has_no_network(self):
        _, html = build()
        self.assertIn("font/woff2;base64,", html)
        self.assertNotIn("__FONT_", html)
        self.assertNotRegex(html, r"(?:src|href)=[\"']https?://|fetch\(|XMLHttpRequest")


class Card(unittest.TestCase):
    def test_card_numbers_and_no_labels(self):
        with tempfile.TemporaryDirectory() as d:
            sample, card = Path(d, "s.jsonl"), Path(d, "c.svg")
            subprocess.run([sys.executable, str(ROOT / "scripts" / "make_sample.py"), str(sample)], check=True, capture_output=True)
            subprocess.run([sys.executable, str(SCRIPT), str(sample), "--out", str(Path(d, "t.html")), "--card", str(card)], check=True, capture_output=True)
            svg = card.read_text()
        self.assertIn("41 min of wall clock.", svg)
        self.assertIn("20 min waiting on me.", svg)
        self.assertNotIn("Agent said", svg)
        self.assertNotIn("payments", svg)


class Headline(unittest.TestCase):
    def test_savings_headline_sits_above_the_timeline(self):
        page = (ROOT / "docs" / "demo.html").read_text()
        self.assertIn("could be saved", page)
        self.assertLess(page.index('id="save"'), page.index('id="main"'))


class Cursor(unittest.TestCase):
    def test_cursor_files_point_at_the_script(self):
        for rel in (".cursor/commands/agent-timeline.md", ".cursor/rules/agent-timeline.mdc"):
            self.assertIn("agent_timeline.py", (ROOT / rel).read_text(), rel)
        self.assertTrue((SCRIPT).is_file())


if __name__ == "__main__":
    unittest.main()
