"""The page's "could be saved" headline, computed by running the page script in node (skipped without node)."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "agent-timeline" / "agent_timeline.py"
RUNNER = ROOT / "tests" / "support" / "run_page.js"
SHOWCASE = ROOT / "examples" / "showcase" / "5a1c9e02.jsonl"


def headline(html_path: Path) -> float:
    """The headline in minutes."""
    out = subprocess.run(["node", str(RUNNER), str(html_path)], check=True, capture_output=True, text=True).stdout
    big = json.loads(out.strip().splitlines()[-1])["big"]
    value, unit = big.split()
    return float(value) * (60 if unit == "h" else 1)


@unittest.skipUnless(shutil.which("node"), "needs node")
class Headline(unittest.TestCase):
    def test_showcase_headline_is_the_documented_number(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d, "t.html")
            subprocess.run([sys.executable, str(SCRIPT), str(SHOWCASE), "--out", str(page)], check=True, capture_output=True)
            self.assertEqual(headline(page), 49.2)

    def test_a_long_wait_on_the_human_cannot_outgrow_the_agents_own_time(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d, "t.html")
            subprocess.run([sys.executable, str(SCRIPT), str(SHOWCASE), "--out", str(page)], check=True, capture_output=True)
            html = page.read_text()
            data = json.loads(re.search(r"const D\s*=\s*(\{.*?\});\s*\n", html, re.S).group(1))
            for row in data["rows"]:
                if row[3] == "human wait":
                    row[2] *= 50  # the person walked away for 17 hours
            stretched = Path(d, "s.html")
            stretched.write_text(html.replace(re.search(r"const D\s*=\s*(\{.*?\});\s*\n", html, re.S).group(1), json.dumps(data)))
            self.assertLess(headline(stretched), 150)  # uncapped, 30% of 17 h would be over 5 h


if __name__ == "__main__":
    unittest.main()
