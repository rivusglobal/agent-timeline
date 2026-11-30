"""GitHub only counts an issue template when it has name/about front matter."""

import re
import unittest
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / ".github" / "ISSUE_TEMPLATE"


class IssueTemplates(unittest.TestCase):
    def test_every_markdown_template_has_name_and_about(self):
        files = sorted(TEMPLATES.glob("*.md"))
        self.assertTrue(files)
        for f in files:
            front = re.match(r"---\n(.*?)\n---\n", f.read_text(), re.S)
            self.assertIsNotNone(front, f.name)
            keys = {line.split(":")[0] for line in front.group(1).splitlines() if ":" in line}
            self.assertLessEqual({"name", "about"}, keys, f.name)


if __name__ == "__main__":
    unittest.main()
