"""Writes examples/showcase/: a made-up ~7 hour Claude Code session with subagents, for the README demo.

Nothing here comes from a real session. Layout matches Claude Code's: ``<id>.jsonl`` plus
``<id>/subagents/agent-<key>.jsonl`` and ``agent-<key>.meta.json``. Deterministic (fixed seed).
"""

import json
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

T0 = datetime(2026, 11, 10, 9, 0, 0, tzinfo=timezone.utc)
SESSION = "5a1c9e02"
MIN = 60.0
STRETCH = 2.0  # the story is a long day, not a short one
rng = random.Random(7)


def iso(sec: float) -> str:
    return (T0 + timedelta(seconds=sec)).isoformat().replace("+00:00", "Z")


class Log:
    def __init__(self, tag: str) -> None:
        self.tag, self.n, self.recs = tag, 0, []

    def human(self, sec: float, text: str) -> None:
        self.recs.append({"type": "user", "timestamp": iso(sec), "origin": {"kind": "human"},
                          "message": {"role": "user", "content": text}})

    def notify(self, sec: float, task: str, tool: str) -> None:
        self.recs.append({"type": "user", "timestamp": iso(sec), "origin": {"kind": "task-notification"},
                          "message": {"role": "user", "content": f"<task-id>{task}</task-id><tool-use-id>{tool}</tool-use-id> finished"}})

    def usage(self) -> dict:
        return {"input_tokens": rng.randint(900, 9000), "output_tokens": rng.randint(80, 1400),
                "cache_read_input_tokens": rng.randint(20000, 90000), "cache_creation_input_tokens": rng.randint(0, 4000)}

    def say(self, sec: float, text: str) -> None:
        self.n += 1
        self.recs.append({"type": "assistant", "timestamp": iso(sec), "uuid": f"{self.tag}u{self.n}",
                          "message": {"id": f"{self.tag}m{self.n}", "role": "assistant", "model": "model-large",
                                      "content": [{"type": "text", "text": text}], "usage": self.usage()}})

    def calls(self, sec: float, done: float, tools: list[tuple[str, dict]]) -> list[str]:
        """One assistant message carrying ``tools``, all answered at ``done``."""
        self.n += 1
        ids = [f"{self.tag}t{self.n}_{i}" for i in range(len(tools))]
        content = [{"type": "tool_use", "id": i, "name": n, "input": inp} for i, (n, inp) in zip(ids, tools)]
        self.recs.append({"type": "assistant", "timestamp": iso(sec), "uuid": f"{self.tag}u{self.n}",
                          "message": {"id": f"{self.tag}m{self.n}", "role": "assistant", "model": "model-large",
                                      "content": content, "usage": self.usage()}})
        for i in ids:
            self.recs.append({"type": "user", "timestamp": iso(done),
                              "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": "ok"}]}})
        return ids

    def compact(self, sec: float, dur_s: float) -> None:
        self.recs.append({"type": "system", "subtype": "compact_boundary", "timestamp": iso(sec),
                          "compactMetadata": {"trigger": "auto", "durationMs": int(dur_s * 1000), "preTokens": 168000, "postTokens": 21000}})

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in self.recs), encoding="utf-8")


FILES = ["billing/client.py", "billing/charge_v1.py", "billing/charge_v2.py", "billing/refunds.py", "billing/webhooks.py",
         "billing/invoices.py", "billing/errors.py", "tests/billing/test_charge.py", "tests/billing/test_webhooks.py",
         "docs/billing/migration.md", "api/openapi.yaml", "sdk/gen/config.yaml"]
GREPS = ["requests.post", "class .*Error", "legacy_charge", "def refund", "webhook_secret", "retry_after", "from billing import",
         "idempotency_key", "/v1/charge"]
TESTS = ["pytest -q tests/billing", "pytest -x tests/billing/test_webhooks.py", "pytest -q tests/billing/test_charge.py::test_retry"]


def exploration(log: Log, start: float, end: float, n: int, edits: int = 0) -> None:
    """``n`` short tool calls spread over [start, end], then a closing message."""
    step = (end - start - 20) / max(n, 1)
    t = start
    for i in range(n):
        if i < edits:
            tool = ("Edit", {"file_path": rng.choice(FILES), "old_string": "a", "new_string": "b"})
        elif i % 3 == 1:
            tool = ("Grep", {"pattern": rng.choice(GREPS)})
        elif i % 7 == 5:
            tool = ("Bash", {"command": rng.choice(TESTS), "description": "Run " + rng.choice(["the billing tests", "the webhook tests"])})
        else:
            tool = ("Read", {"file_path": rng.choice(FILES)})
        dur = rng.uniform(1.0, 2.5) if tool[0] != "Bash" else step * 0.55
        log.calls(t, t + dur, [tool])
        t += step * rng.uniform(0.8, 1.2)
    log.say(min(t + 6, end - 2), "Done. Summary of changes is in the final message.")


def codegen_retries(log: Log, start: float, end: float) -> None:
    """The worst offender: the same codegen command, five times, each one timing out after ~11 minutes."""
    t = start + 4
    attempts = 5
    slot = (end - start - 30) / attempts
    for i in range(attempts):
        log.calls(t, t + 3, [("Read", {"file_path": "sdk/gen/config.yaml"})])
        log.calls(t + 8, t + 11, [("Edit", {"file_path": "sdk/gen/config.yaml", "old_string": "a", "new_string": "b"})])
        log.calls(t + 16, t + slot - 6, [("Bash", {"command": "make sdk-gen", "description": f"Regenerate the SDK clients (attempt {i + 1})"})])
        t += slot
    log.say(end - 6, "Generation finally passed on the fifth attempt after raising the timeout.")


def subagent(root: Path, key: str, kind: str, desc: str, start: float, end: float, n: int,
             edits: int = 0, parent: str = "", retries: bool = False) -> None:
    log = Log(key)
    log.human(start, desc)
    if retries:
        codegen_retries(log, start + 3, end)
    else:
        exploration(log, start + 3, end, n, edits)
    folder = root / SESSION / "subagents"
    log.write(folder / f"agent-{key}.jsonl")
    meta = {"agentType": kind, "description": desc}
    if parent:
        meta["parentAgentId"] = parent
    (folder / f"agent-{key}.meta.json").write_text(json.dumps(meta), encoding="utf-8")


def build(root: Path) -> None:
    lead = Log("L")

    def m(x: float) -> float:
        """Story minutes to seconds; the human's first wait stays 20 minutes however long the rest runs."""
        if x <= 28:
            return x * MIN * STRETCH
        return 28 * MIN * STRETCH + 20.3 * MIN + (x - 48.6) * MIN * STRETCH

    lead.human(0, "Move billing to payments v2. Keep /v1/charge alive for the mobile app until March.")
    t = 6.0
    for i in range(16):  # a burst of reads and greps: the hairline blocks
        tool = [("Read", {"file_path": FILES[i % 8]}), ("Grep", {"pattern": GREPS[i % 9]}), ("Glob", {"pattern": "billing/**/*.py"})][i % 3]
        lead.calls(t, t + rng.uniform(1, 2.5), [tool])
        t += rng.uniform(16, 24)
    t = m(6)
    for i in range(6):
        lead.calls(t, t + 2, [("Edit", {"file_path": FILES[i], "old_string": "a", "new_string": "b"})])
        t += rng.uniform(70, 95)
    lead.calls(m(14.5), m(15.4), [("Bash", {"command": "pytest -x tests/billing", "description": "Run the billing tests"})])  # fails fast
    lead.calls(m(15.8), m(15.9), [("Edit", {"file_path": "billing/errors.py", "old_string": "a", "new_string": "b"})])
    lead.calls(m(16.3), m(19.2), [("Bash", {"command": "pytest -x tests/billing", "description": "Run the billing tests"})])
    lead.calls(m(19.6), m(20.7), [("Bash", {"command": "make lint", "description": "Lint the package"})])
    lead.calls(m(21), m(21.4), [("Bash", {"command": "git commit -am 'billing: payments v2 client behind a flag'", "description": "Commit the migration"})])
    lead.calls(m(21.8), m(22.3), [("Bash", {"command": "git push -u origin billing-v2", "description": "Push the branch"})])
    lead.calls(m(22.6), m(23.2), [("Bash", {"command": "gh pr create --fill", "description": "Open the pull request"})])
    t = m(23.6)
    for _ in range(4):
        lead.calls(t, t + 58, [("Bash", {"command": "sleep 55; gh pr checks", "description": "Wait for CI checks"})])
        t += 64
    lead.say(m(28), "The v2 client is behind BILLING_V2 and /v1/charge still answers. Migrate refunds and invoices next?")
    lead.human(m(48.6), "Yes, both. Don't touch migrations/. Use subagents, I'm in meetings until 3.")  # 20 min human wait

    # three subagents one after another (delegation)
    seq = [("a1", "Explore", "map every refunds call site", 49.5, 57.0, 9, 0),
           ("a2", "general-purpose", "port refunds to payments v2", 57.6, 66.0, 11, 4),
           ("a3", "general-purpose", "port invoices to payments v2", 66.6, 75.0, 11, 4)]
    for key, kind, desc, s, e, n, ed in seq:
        lead.calls(m(s) - 6, m(e), [("Task", {"description": desc, "subagent_type": kind})])
        subagent(root, key, kind, desc, m(s), m(e) - 3, n, ed)
    # five background subagents at once, plus a background test run
    par = [("b1", "code-reviewer", "review the refunds and invoices diff", 77.2, 89.0, 8, 0, "", False),
           ("b2", "test-writer", "add tests for the v1 fallback path", 77.2, 96.0, 14, 5, "", False),
           ("b3", "general-purpose", "move the webhook handlers to v2 signatures", 77.2, 104.0, 16, 6, "", False),
           ("b4", "general-purpose", "update docs/billing/migration.md", 77.2, 82.0, 7, 3, "", False),
           ("b5", "general-purpose", "regenerate the SDK clients for v2", 77.2, 118.0, 0, 0, "", True)]
    launch = lead.calls(m(76), m(76.1), [("Task", {"description": d, "subagent_type": k, "run_in_background": True}) for _, k, d, *_ in par])
    for (key, kind, desc, s, e, n, ed, parent, retries), _ in zip(par, launch):
        subagent(root, key, kind, desc, m(s), m(e) - 3, n, ed, parent, retries)
    subagent(root, "b6", "Explore", "find which openapi fields v2 removed", m(80), m(93), 9, 0, parent="b5")
    job = lead.calls(m(77.0), m(77.1), [("Bash", {"command": "make test-all", "description": "Run the slow integration suite", "run_in_background": True})])
    lead.say(m(77.5), "Five subagents and the integration suite are running; I will pick up each result as it lands.")
    notices = [(82.5, "b4", launch[3]), (89.5, "b1", launch[0]), (96.4, "b2", launch[1]), (99.4, "job", job[0]),
               (104.4, "b3", launch[2]), (118.6, "b5", launch[4])]
    for at, who, tool in notices:
        lead.notify(m(at), who, tool)
        lead.say(m(at) + rng.uniform(6, 11), f"{who} finished; waiting for the rest." if who != "b5" else "SDK generation is done, all five are back.")
    lead.compact(m(110), 95)
    lead.say(m(120), "Everything is migrated and green. Open the PR against main?")
    lead.human(m(176), "Yes, rebase on main first and ship it")  # long gap: the human left for lunch
    lead.calls(m(176.4), m(177.2), [("Bash", {"command": "git fetch origin && git rebase origin/main", "description": "Rebase on main"})])
    lead.calls(m(177.8), m(178.3), [("Bash", {"command": "git push --force-with-lease", "description": "Push the rebased branch"})])
    lead.calls(m(178.8), m(179.9), [("Bash", {"command": "gh pr ready", "description": "Mark the pull request ready"})])
    t = m(180.3)
    for _ in range(3):
        lead.calls(t, t + 58, [("Bash", {"command": "sleep 55; gh pr checks", "description": "Wait for CI checks"})])
        t += 64
    lead.say(t + 8, "Checks are green and the pull request is ready for review.")
    lead.write(root / f"{SESSION}.jsonl")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "examples/showcase")
    shutil.rmtree(out, ignore_errors=True)
    build(out)
    print(f"wrote {out}")
