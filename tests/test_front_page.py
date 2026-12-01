"""The Pages front page carries the tagline and the demo animation; the tool's own output does not."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from front_page import front_page


class FrontPage(unittest.TestCase):
    def test_index_is_the_demo_under_the_tagline_and_animation(self):
        demo = (ROOT / "docs" / "demo.html").read_text()
        index = (ROOT / "docs" / "index.html").read_text()
        self.assertEqual(index, front_page(demo))
        self.assertIn("Find the time your agent wasted.", index)
        self.assertIn("<h1>micromanage-agents</h1>", index)
        self.assertNotIn("10x", index)
        self.assertIn("<b>micromanage</b>", index)
        self.assertTrue((ROOT / "docs" / "assets" / "demo.gif").is_file())
        self.assertIn('src="assets/demo.gif"', index)
        self.assertNotIn("demo.gif", demo)


if __name__ == "__main__":
    unittest.main()
