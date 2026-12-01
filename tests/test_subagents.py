"""Critical path, parallelism, usage and redaction, on hand-built numbers and a small made-up session."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "diagnosis"
sys.path.insert(0, str(SKILL))

import phase_report as pr  # noqa: E402
import subagents as sa  # noqa: E402

T0 = 1_800_000_000.0


class CriticalPath(unittest.TestCase):
    def test_blocker_is_the_last_to_stop_and_the_rest_has_none(self):
        runners = [
            sa.Runner("short", "Explore", 0, ((0.0, 50.0),)),
            sa.Runner("long", "general-purpose", 1, ((0.0, 80.0),)),
        ]
        cp = sa.critical_path([(0.0, 100.0)], runners)
        self.assertEqual([b.label for b in cp.blockers], ["long"])
        self.assertAlmostEqual(cp.blockers[0].secs, 80.0)
        self.assertAlmostEqual(cp.all_done_s, 20.0)
        self.assertAlmostEqual(cp.total_s, 100.0)

    def test_a_runner_still_running_when_the_lead_resumed_never_blocks(self):
        runners = [sa.Runner("still going", "Explore", 0, ((0.0, 500.0),))]
        cp = sa.critical_path([(0.0, 100.0)], runners)
        self.assertEqual(cp.blockers, ())
        self.assertAlmostEqual(cp.woken_early_s, 100.0)


class Parallelism(unittest.TestCase):
    def test_peak_average_and_dead_time(self):
        c = sa.concurrency([(0.0, 10.0), (5.0, 15.0)], [(0.0, 15.0)], [])
        self.assertEqual(c.peak, 2)
        self.assertAlmostEqual(c.average, 20.0 / 15.0)
        self.assertEqual(c.dead, ())
        gap = sa.concurrency([(0.0, 5.0), (10.0, 15.0)], [(0.0, 15.0)], [])
        self.assertAlmostEqual(gap.dead_s, 5.0)

    def test_merge_spans_joins_touching_and_drops_empty(self):
        self.assertEqual(sa.merge_spans([(5, 9), (0, 5), (20, 20), (7, 12)]), ((0, 12),))


class Redaction(unittest.TestCase):
    def test_secret_shapes_are_replaced(self):
        for secret in ("alice:hunter2@db.example.com", "ghp_" + "a1" * 12, "Bearer abc.def-123", "--password=hunter2"):
            self.assertNotIn(secret.split(":")[-1].split("=")[-1].split("@")[0], pr.redact(f"run {secret} now"))


def _line(ts: float, **rec) -> str:
    iso = __import__("datetime").datetime.fromtimestamp(T0 + ts, __import__("datetime").timezone.utc).isoformat()
    return json.dumps({"timestamp": iso.replace("+00:00", "Z"), **rec})


def _assistant(ts, mid, content, usage=None):
    message = {"id": mid, "role": "assistant", "model": "model-x", "content": content}
    if usage:
        message["usage"] = usage
    return _line(ts, type="assistant", uuid=mid, message=message)


def _result(ts, tool_id):
    return _line(ts, type="user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_id, "content": "ok"}]})


def make_session(root: Path) -> Path:
    """A lead that starts one subagent and waits ~100 s for it; the subagent makes one metered request."""
    session = root / "sess1.jsonl"
    session.write_text("\n".join([
        _line(0, type="user", origin={"kind": "human"}, message={"role": "user", "content": "go"}),
        _assistant(5, "m1", [{"type": "tool_use", "id": "t1", "name": "Task", "input": {"description": "scan the code", "subagent_type": "Explore", "run_in_background": True}}]),
        _result(7, "t1"),
        _assistant(8, "m2", [{"type": "text", "text": "waiting"}]),
        _line(112, type="user", origin={"kind": "task-notification"}, message={"role": "user", "content": "<task-id>a1</task-id><tool-use-id>t1</tool-use-id> done"}),
        _assistant(115, "m3", [{"type": "text", "text": "done"}]),
    ]) + "\n")
    sub = root / "sess1" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-a1.jsonl").write_text("\n".join([
        _line(6, type="user", origin={"kind": "human"}, message={"role": "user", "content": "scan"}),
        _assistant(10, "s1", [{"type": "tool_use", "id": "u1", "name": "Bash", "input": {"command": "ls", "description": "List files"}}],
                   {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 5, "cache_creation_input_tokens": 7}),
        _result(110, "u1"),
    ]) + "\n")
    (sub / "agent-a1.meta.json").write_text(json.dumps({"agentType": "Explore", "description": "scan the code"}))
    return session


def render(session: Path, *extra: str) -> dict:
    out = Path(tempfile.mkdtemp()) / "t.html"
    subprocess.run([sys.executable, str(SKILL / "agent_timeline.py"), str(session), "--out", str(out), *extra], check=True, capture_output=True)
    return json.loads(re.search(r"const D\s*=\s*(\{.*?\});\s*\n", out.read_text(), re.S).group(1))


class Session(unittest.TestCase):
    def test_subagent_blocks_the_lead_and_its_tokens_are_counted(self):
        with tempfile.TemporaryDirectory() as d:
            data = render(make_session(Path(d)))
        self.assertEqual(len(data["subs"]), 1)
        sub = data["subs"][0]
        self.assertEqual((sub["type"], sub["desc"]), ("Explore", "scan the code"))
        self.assertEqual((sub["use"]["input"], sub["use"]["output"], sub["use"]["cache_read"], sub["use"]["cache_create"]), (100, 20, 5, 7))
        self.assertEqual(data["crit"]["blockers"][0]["type"], "Explore")
        self.assertGreater(data["crit"]["blockers"][0]["secs"], 90)

    def test_no_detail_hides_the_subagent_description(self):
        with tempfile.TemporaryDirectory() as d:
            data = render(make_session(Path(d)), "--no-detail")
        self.assertNotIn("scan the code", json.dumps(data))


class Json(unittest.TestCase):
    def test_json_summary_feeds_the_micromanage_skill(self):
        out = subprocess.run([sys.executable, str(SKILL / "agent_timeline.py"), str(ROOT / "examples" / "showcase" / "5a1c9e02.jsonl"),
                              "--out", str(Path(tempfile.mkdtemp()) / "t.html"), "--json", "--no-detail"],
                             check=True, capture_output=True, text=True).stdout
        data = json.loads(out)
        self.assertEqual(data["subagents"], 9)
        self.assertAlmostEqual(data["human_waits"]["longest_s"], 20.3 * 60, delta=2)
        top = data["human_waits"]["top"]
        self.assertAlmostEqual(top[0]["secs"], data["human_waits"]["longest_s"], delta=0.01)
        self.assertRegex(top[0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        self.assertNotIn("label", top[0])
        self.assertEqual(data["critical_path"]["blockers"][0]["label"], "blocker #1")
        self.assertNotIn("changelog", out)
        skill = (ROOT / "skills" / "micromanage" / "SKILL.md").read_text()
        for key in ("phase_s", "human_waits", "critical_path", "parallelism", "async_wait_s", "dead_s"):
            self.assertIn(key, skill)


class Showcase(unittest.TestCase):
    def test_showcase_session_tells_the_demo_story(self):
        data = render(ROOT / "examples" / "showcase" / "5a1c9e02.jsonl")
        self.assertEqual(len(data["subs"]), 9)
        self.assertGreaterEqual(data["par"]["peak"], 5)
        self.assertIn("general-purpose", {b["type"] for b in data["crit"]["blockers"]})
        human = [r for r in data["rows"] if r[3] == "human wait"]
        self.assertAlmostEqual(sum(r[2] for r in human), 20.3 * 60, delta=2)

    def test_blocker_keys_are_wired_and_the_page_stays_offline(self):
        template = (SKILL / "template.html").read_text()
        self.assertIn("jumpBlocker(e.key==='n'?1:-1)", template)
        self.assertEqual(re.findall(r"fetch\(|XMLHttpRequest|WebSocket|<link [^>]*href=[\"']?https?:|<script [^>]*src=", template), [])

    def test_every_showcase_subagent_has_a_model_for_its_tooltip(self):
        for detail in ((), ("--no-detail",)):
            data = render(ROOT / "examples" / "showcase" / "5a1c9e02.jsonl", *detail)
            self.assertTrue(all(s["use"]["models"] for s in data["subs"]))
        template = (SKILL / "template.html").read_text()
        self.assertIn("${modelOf(s.use)}`;", template[template.index("function showSub"):template.index("function realAt")])


if __name__ == "__main__":
    unittest.main()
