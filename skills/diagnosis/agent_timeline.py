"""Zoomable phase timeline of one agent session -> self-contained HTML.

Run: ``python agent_timeline.py [transcript] [--out FILE] [--open] [--no-detail] [--card FILE.svg] [--json] [--since 90m]``.
Supports Claude Code, Codex CLI and OpenCode. Phase accounting is ``phase_report.py`` (the page and
``analyze`` read the same intervals); this module adds subagent lanes and the HTML page, and
``subagents.py`` the critical path, concurrency and token totals.

Each block carries a label taken from the tool call (a command line, a file name, a search pattern).
Labels are redacted by pattern, which is BEST EFFORT: it misses secrets in unusual shapes. Assistant and
user message text is never stored. ``--no-detail`` drops every label, subagent type and subagent
description, and is the only guarantee that nothing sensitive reaches the page.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    sys.exit(f"diagnosis needs Python 3.11 or newer (this is {sys.version_info.major}.{sys.version_info.minor}). Try python3.12 or python3.13.")

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import astuple, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

import phase_report as pr
import adapters
import subagents as agents

IDLE_DISPLAY_S = 90.0  # long gaps are drawn this wide so they do not swallow the axis
ROUND_DIGITS = 3
OPENCODE_DB = Path.home() / ".local/share/opencode/opencode.db"
TEMPLATE = Path(__file__).with_name("template.html")
FONT_DIR = Path(__file__).with_name("fonts")
PLACEHOLDER = "__DATA__"
AGENTS = ("claude", "codex", "opencode")
SUBAGENT_TYPE_HIDDEN = "subagent"
AGENT_FILE_GLOB = "**/agent-*.jsonl"  # subagents, including the ones a workflow run launches
AGENT_FILE_PREFIX = "agent-"
PARENT_KEY = "parentAgentId"


@dataclass(frozen=True)
class Row:
    """One drawn block. Field order is the array order the page reads."""

    shown_start: float
    shown_dur: float
    real_dur: float
    phase: str
    model: int
    real_start: float
    label: str


@dataclass(frozen=True)
class SubRow:
    start: float
    dur: float
    phase: str
    model: int
    label: str


@dataclass(frozen=True)
class SubagentSpan:
    type: str
    desc: str
    start: float
    end: float
    by: dict[str, float]
    segs: tuple[SubRow, ...]
    key: str  # the agent id (its file name without ``agent-``)
    parent: str  # the id of the subagent that launched it, or "" for the main session
    use: agents.UsageTotals


@dataclass(frozen=True)
class Page:
    span: float
    real_span: float
    rows: tuple[Row, ...]
    session: str
    agent: str
    t0: float
    subs: tuple[SubagentSpan, ...]
    skipped_lines: int
    crit: agents.CriticalPath
    par: agents.Concurrency
    lead_use: agents.UsageTotals


def project_dir_name(cwd: str) -> str:
    """Claude Code's folder name for a working directory: every character that is not a letter or
    digit becomes ``-`` (``C:\\Users\\me\\app`` -> ``C--Users-me-app``, ``/home/me/my app`` -> ``-home-me-my-app``)."""
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def find_transcript(session: str | None, agent: str | None) -> tuple[str, Path]:
    """(agent, path) of the newest matching session.

    Without ``--session`` Claude sessions come from the current directory's project only; another
    project's session
    is never picked silently.
    """
    home = Path.home()
    encoded = project_dir_name(str(Path.cwd()))
    cands: list[tuple[str, Path]] = []
    if agent in (None, "claude"):
        claude = (home / ".claude/projects").glob("*/*.jsonl")
        cands += [("claude", p) for p in claude if session or p.parent.name == encoded]
    if agent in (None, "codex"):
        cands += [("codex", p) for p in (home / ".codex/sessions").glob("**/rollout-*.jsonl")]
    if agent in (None, "opencode") and OPENCODE_DB.is_file():
        cands.append(("opencode", OPENCODE_DB))
    if session:
        cands = [(a, p) for a, p in cands if a == "opencode" or session in p.stem]
    if not cands:
        raise SystemExit(
            f"no sessions found for {Path.cwd()}; pass --session <id> or a transcript path "
            "(.jsonl, or opencode.db) and --agent"
        )
    return max(cands, key=lambda c: c[1].stat().st_mtime)


def detect(path: Path) -> str:
    if path.suffix == ".db":
        return "opencode"
    with path.open(encoding="utf-8", errors="replace") as handle:
        head = handle.readline()
    return "codex" if '"payload"' in head else "claude"


def read(agent: str, path: Path, session: str | None) -> pr.Transcript:
    if agent == "opencode":
        return adapters.read_opencode(path, session)
    return adapters.read_codex(path) if agent == "codex" else pr.read_transcript(path)


def segments(tr: pr.Transcript) -> list[pr.Interval]:
    """Every interval ``analyze`` charges. Nothing is dropped: the page skips blips too narrow to
    see at draw time."""
    return pr.build_intervals(tr).intervals


SINCE_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def parse_since(text: str) -> float:
    """Seconds in ``90m`` / ``2h`` / ``1.5h`` / ``45s`` / ``1d``."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([smhd])", text)
    if not m or float(m[1]) <= 0:
        raise argparse.ArgumentTypeError(f"{text!r} is not a window like 90m, 2h or 45s")
    return float(m[1]) * SINCE_UNITS[m[2]]


def clip(segs: list[pr.Interval], cutoff: float | None) -> list[pr.Interval]:
    """``segs`` limited to the time at or after ``cutoff`` (epoch seconds); a block that straddles it
    keeps only the part inside."""
    if cutoff is None:
        return segs
    return [replace(s, ts=max(s.ts, cutoff), dur=s.ts + s.dur - max(s.ts, cutoff)) for s in segs if s.ts + s.dur > cutoff]


def _since_usage(tr: pr.Transcript, cutoff: float | None) -> pr.Transcript:
    if cutoff is None:
        return tr
    return replace(tr, messages={k: m for k, m in tr.messages.items() if m.last_ts >= cutoff})


def _meta_text(meta: dict[str, object], key: str, source: Path) -> str:
    """The string at ``key``; a missing key is empty (noted), a value that is not a string fails."""
    if key not in meta:
        _note(f"{source} has no {key!r}; it is left empty")
        return ""
    value = meta[key]
    if not isinstance(value, str):
        raise TypeError(f"{source}: expected a string {key!r}")
    return value


def _note(text: str) -> None:
    sys.stderr.write(f"diagnosis: {text}\n")


def _read_meta(meta_file: Path) -> tuple[str, str, str]:
    """(agentType, description, launching agent id or "") of a subagent from its ``.meta.json``
    sidecar. Only a subagent launched by another subagent carries ``parentAgentId``. A sidecar
    that is missing or unreadable leaves all three empty (and is noted)."""
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        _note(f"no usable metadata at {meta_file} ({err}); its type and description are empty")
        return "", "", ""
    if not isinstance(meta, dict):
        raise TypeError(f"{meta_file}: expected a JSON object")
    parent = _meta_text(meta, PARENT_KEY, meta_file) if PARENT_KEY in meta else ""
    return (
        _meta_text(meta, "agentType", meta_file),
        _meta_text(meta, "description", meta_file),
        parent,
    )


def _subagent_span(f: Path, t0: float, detail: bool, cutoff: float | None) -> tuple[SubagentSpan, int] | None:
    tr = pr.read_transcript(f)
    segs = clip(segments(tr), cutoff)
    stamps = [m.first_ts for m in tr.messages.values()] + [m.last_ts for m in tr.messages.values()]
    stamps += [e.ts for e in tr.user_events]
    if cutoff is not None:
        stamps = [max(t, cutoff) for t in stamps if t >= cutoff] + [s.ts for s in segs]
    if not stamps:
        return None
    agent_type, desc, parent = _read_meta(f.with_suffix(".meta.json"))
    by: dict[str, float] = {}
    for s in segs:
        by[s.phase.value] = by.get(s.phase.value, 0.0) + round(s.dur, ROUND_DIGITS)
    end_stamps = [
        *stamps,
        *(s.ts + s.dur for s in segs),
    ]  # whole file span, even with no timed work
    span = SubagentSpan(
        type=pr.redact(agent_type) if detail else SUBAGENT_TYPE_HIDDEN,
        desc=pr.redact(desc) if detail else "",
        start=round(min(stamps) - t0, ROUND_DIGITS),
        end=round(max(end_stamps) - t0, ROUND_DIGITS),
        by={k: round(v, ROUND_DIGITS) for k, v in by.items()},
        segs=tuple(
            SubRow(
                round(s.ts - t0, ROUND_DIGITS),
                round(s.dur, ROUND_DIGITS),
                s.phase.value,
                int(s.model),
                s.label if detail else "",
            )
            for s in segs
        ),
        key=f.stem.removeprefix(AGENT_FILE_PREFIX),
        parent=parent,
        use=agents.usage_totals(_since_usage(tr, cutoff)),
    )
    return span, tr.skipped_lines


def _line_count(f: Path) -> int:
    with f.open("rb") as handle:
        return sum(1 for _ in handle)


def _one_file_per_agent(files: list[Path]) -> list[Path]:
    """``files`` with each agent id once: the copy with the most lines, the first path on a tie."""
    by_key: dict[str, list[Path]] = {}
    for f in files:
        by_key.setdefault(f.stem.removeprefix(AGENT_FILE_PREFIX), []).append(f)
    chosen: list[Path] = []
    for key, copies in by_key.items():
        best = max(copies, key=_line_count)  # max keeps the first of equals; copies are sorted
        if len(copies) > 1:
            _note(f"agent {key} has {len(copies)} transcripts; counted once from {best}")
        chosen.append(best)
    return chosen


def _top_level_where_parent_is_unusable(
    spans: list[SubagentSpan],
) -> tuple[SubagentSpan, ...]:
    """``spans`` with a launcher that has no transcript, or that closes a launcher cycle (an agent
    that launches itself included), made top-level (noted)."""
    parents = {s.key: s.parent for s in spans}
    for s in spans:
        seen = {s.key}
        cur = s.key
        while parents[cur]:
            parent = parents[cur]
            if parent not in parents:
                _note(f"agent {cur} was launched by {parent}, which has no transcript; top-level")
                parents[cur] = ""
            elif parent in seen:
                _note(f"agent {cur} closes a launcher cycle through {parent}; made top-level")
                parents[cur] = ""
            else:
                seen.add(parent)
                cur = parent
    return tuple(replace(s, parent=parents[s.key]) for s in spans)


def subagents(path: Path, t0: float, detail: bool, cutoff: float | None = None) -> tuple[tuple[SubagentSpan, ...], int]:
    """One span per Claude Code subagent of this session, and the lines skipped reading them.
    Spans are ordered by start, then agent id."""
    folder = path.parent / path.stem / pr.SUBAGENT_DIR
    files = sorted(folder.glob(AGENT_FILE_GLOB)) if folder.is_dir() else []
    found = [r for r in (_subagent_span(f, t0, detail, cutoff) for f in _one_file_per_agent(files)) if r]
    ordered = sorted((s for s, _ in found), key=lambda s: (s.start, s.key))
    return _top_level_where_parent_is_unusable(ordered), sum(skipped for _, skipped in found)


def _runners(
    tr: pr.Transcript, subs: tuple[SubagentSpan, ...], t0: float, detail: bool, cutoff: float | None = None
) -> list[agents.Runner]:
    """Every subagent, then every background job, as something that can be running."""
    idle = {p.value for p in pr.WAIT_PHASES}
    runners = [
        agents.Runner(
            (
                ((f"{s.type}: {s.desc}" if s.desc else s.type) or "subagent (no metadata)")
                if detail
                else f"subagent #{i + 1}"
            ),
            s.type,
            i,
            agents.merge_spans((g.start, g.start + g.dur) for g in s.segs if g.phase not in idle),
        )
        for i, s in enumerate(subs)
    ]
    floor = 0.0 if cutoff is None else cutoff - t0
    jobs = [(label, (max(a, floor), b)) for label, (a, b) in agents.background_jobs(tr, {s.key for s in subs}, t0) if b > floor]
    return runners + [
        agents.Runner(
            label if detail else f"background job #{k + 1}",
            agents.JOB_TYPE,
            -1,
            agents.merge_spans([span]),
        )
        for k, (label, span) in enumerate(jobs)
    ]


def _lead_spans(
    segs: list[pr.Interval], t0: float, phases: Iterable[pr.Phase]
) -> list[agents.Span]:
    wanted = set(phases)
    return [(s.ts - t0, s.ts - t0 + s.dur) for s in segs if s.phase in wanted]


def build(agent: str, path: Path, session: str | None, detail: bool = True, since: float | None = None) -> Page:
    """The page's data: idle gaps drawn ``IDLE_DISPLAY_S`` wide at most, real times kept per row.
    With ``since`` only the last ``since`` seconds of the session are drawn and counted."""
    tr = read(agent, path, session)
    segs = sorted(segments(tr), key=lambda s: s.ts)
    if not segs:
        raise SystemExit("no timed activity in this transcript")
    cutoff = max(s.ts + s.dur for s in segs) - since if since else None
    segs = clip(segs, cutoff)
    tr = _since_usage(tr, cutoff)
    t0 = segs[0].ts
    rows: list[Row] = []
    shift = 0.0  # real seconds removed by compressing idle gaps
    for s in segs:
        start = s.ts - t0
        shown = IDLE_DISPLAY_S if s.phase is pr.Phase.IDLE and s.dur > IDLE_DISPLAY_S else s.dur
        label = s.label if detail else ""
        rows.append(
            Row(
                round(start - shift, ROUND_DIGITS),
                round(shown, ROUND_DIGITS),
                round(s.dur, ROUND_DIGITS),
                s.phase.value,
                int(s.model),
                round(start, ROUND_DIGITS),
                label,
            )
        )
        shift += s.dur - shown
    subs, sub_skipped = subagents(path, t0, detail, cutoff) if agent == "claude" else ((), 0)
    runners = _runners(tr, subs, t0, detail, cutoff)
    waits = _lead_spans(segs, t0, [pr.Phase.ASYNC_WAIT])
    working = _lead_spans(segs, t0, set(pr.Phase) - set(pr.WAIT_PHASES))
    return Page(
        span=max(r.shown_start + r.shown_dur for r in rows),
        real_span=max(r.real_start + r.real_dur for r in rows),
        rows=tuple(rows),
        session=path.stem[:8],
        agent=agent,
        t0=t0,
        subs=subs,
        skipped_lines=tr.skipped_lines + sub_skipped,
        crit=agents.critical_path(waits, runners),
        par=agents.concurrency(
            [*agents.merge_spans(working), *(sp for r in runners if r.sub >= 0 for sp in r.spans)],
            waits,
            _lead_spans(segs, t0, [pr.Phase.IDLE]),
        ),
        lead_use=agents.usage_totals(tr),
    )


def _usage_json(u: agents.UsageTotals) -> dict[str, object]:
    return {
        "requests": u.requests,
        "with_usage": u.with_usage,
        "input": u.input,
        "output": u.output,
        "cache_read": u.cache_read,
        "cache_create": u.cache_create,
        "models": [list(m) for m in u.models],
    }


def _rounded(values: Iterable[float]) -> list[float]:
    return [round(v, ROUND_DIGITS) for v in values]


def page_json(page: Page) -> dict[str, object]:
    """The page as the JSON object the template reads (rows are arrays; the field order is the
    contract)."""
    index = {s.key: i for i, s in enumerate(page.subs)}
    return {
        "span": page.span,
        "real_span": page.real_span,
        "rows": [list(astuple(r)) for r in page.rows],
        "session": page.session,
        "agent": page.agent,
        "t0": page.t0,
        "not_active": [p.value for p in pr.NOT_ACTIVE],
        "subs": [
            {
                "type": s.type,
                "desc": s.desc,
                "start": s.start,
                "end": s.end,
                "by": s.by,
                "segs": [list(astuple(g)) for g in s.segs],
                "parent": index.get(s.parent, -1),
                "use": _usage_json(s.use),
            }
            for s in page.subs
        ],
        "lead_use": _usage_json(page.lead_use),
        "crit": {
            "total": round(page.crit.total_s, ROUND_DIGITS),
            "all_done": round(page.crit.all_done_s, ROUND_DIGITS),
            "woken_early": round(page.crit.woken_early_s, ROUND_DIGITS),
            "blockers": [
                {
                    "label": b.label,
                    "type": b.kind,
                    "sub": b.sub,
                    "secs": round(b.secs, ROUND_DIGITS),
                }
                for b in page.crit.blockers
            ],
            "segs": [[*_rounded([g.start, g.dur]), g.blocker] for g in page.crit.segs],
        },
        "par": {
            "peak": page.par.peak,
            "average": round(page.par.average, ROUND_DIGITS),
            "dead_s": round(page.par.dead_s, ROUND_DIGITS),
            "dead": [_rounded(d) for d in page.par.dead],
            "rows": [[*_rounded([s, d]), c] for s, d, c in page.par.rows],
        },
    }


_SCRIPT_ESCAPES = (
    ("<", "\\u003c"),
    (">", "\\u003e"),
    ("&", "\\u0026"),
    (" ", "\\u2028"),
    (" ", "\\u2029"),
)


def embed_json(page: Page) -> str:
    """JSON safe inside a <script> element: log text cannot close it or open a comment (valid JSON
    escapes only)."""
    text = json.dumps(page_json(page))
    for char, escape in _SCRIPT_ESCAPES:
        text = text.replace(char, escape)
    return text


def _font(name: str) -> str:
    return base64.b64encode((FONT_DIR / name).read_bytes()).decode("ascii")


def render_html(page: Page) -> str:
    """The page with the data and the bundled monospace font (JetBrains Mono, OFL) inlined."""
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("__FONT_REGULAR__", _font("JetBrainsMono-Regular.subset.woff2"))
    html = html.replace("__FONT_BOLD__", _font("JetBrainsMono-Bold.subset.woff2"))
    return html.replace(PLACEHOLDER, embed_json(page))


def _write_page(html: str, out: Path | None) -> Path:
    """Write to ``out``, or to a fresh private temp file (0600, never an existing or symlinked
    path)."""
    if out is not None:
        out.write_text(html, encoding="utf-8")
        return out
    fd, name = tempfile.mkstemp(prefix="diagnosis-", suffix=".html")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(html)
    return Path(name)


CARD_PHASES = ("human wait", "async wait", "waiting/polling", "local commands")


def _hours(sec: float) -> str:
    if sec < 60:
        return f"{sec:.0f} s"
    return f"{sec / 3600:.1f} h" if sec >= 3600 else f"{sec / 60:.0f} min"


def render_card(page: Page) -> str:
    """A 1200x630 SVG share card: wall clock plus where the biggest waits went. Numbers only, no labels."""
    tot: dict[str, float] = {}
    for r in page.rows:
        tot[r.phase] = tot.get(r.phase, 0.0) + r.real_dur
    wait = tot.get("human wait", 0.0)
    lines = [(p, tot[p]) for p in CARD_PHASES if tot.get(p, 0.0) > 0][:4]
    bars = "".join(
        f'<text x="80" y="{360 + i * 62}" font-size="30" fill="#5b574c">{p}</text>'
        f'<rect x="360" y="{338 + i * 62}" width="{max(6, 700 * v / page.real_span):.0f}" height="30" fill="#16140f"/>'
        f'<text x="{360 + max(6, 700 * v / page.real_span) + 14:.0f}" y="{362 + i * 62}" font-size="30" fill="#16140f">{_hours(v)}</text>'
        for i, (p, v) in enumerate(lines)
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" '
        'font-family="Georgia, serif">'
        '<rect width="1200" height="630" fill="#f4f1ea"/>'
        f'<text x="80" y="150" font-size="76" fill="#16140f">{_hours(page.real_span)} of wall clock.</text>'
        f'<text x="80" y="238" font-size="76" font-style="italic" fill="#16140f">{_hours(wait)} waiting on me.</text>'
        f'<g font-family="Helvetica, Arial, sans-serif">{bars}</g>'
        '</svg>'
    )


HEADLINE_PARTS = (("human wait", "waiting on you"), ("async wait", "idle on background work"), ("waiting/polling", "polling and sleeping"))


def headline(page: Page) -> str:
    """One line for the terminal: tracked time (idle gaps excluded) and its three biggest sinks."""
    tot: dict[str, float] = {}
    for r in page.rows:
        tot[r.phase] = tot.get(r.phase, 0.0) + r.real_dur
    tracked = sum(v for p, v in tot.items() if p != pr.Phase.IDLE.value)
    parts = [f"{_hours(tot[p])} {text}" for p, text in HEADLINE_PARTS if tot.get(p, 0.0) >= 60]
    return f"{_hours(tracked)} tracked" + (": " + ", ".join(parts) if parts else "") + ". Open the page for what to change."


def top_blocks(page: Page, phase: str, detail: bool) -> list[dict[str, object]]:
    """The five longest blocks of one phase with their UTC start, so the micromanage skill can open
    the transcript at that moment and say why the session stopped there. Labels only with ``detail``."""
    longest = sorted((r for r in page.rows if r.phase == phase), key=lambda r: -r.real_dur)[:5]
    return [
        {"at": datetime.fromtimestamp(page.t0 + r.real_start, timezone.utc).isoformat(timespec="seconds"),
         "secs": round(r.real_dur, ROUND_DIGITS), **({"label": r.label} if detail else {})}
        for r in longest
    ]


def summary(page: Page, detail: bool) -> dict[str, object]:
    """Numbers the micromanage skill turns into rules: seconds per phase, the longest human wait,
    who the lead waited on, and how parallel the run was. Labels only with ``detail``."""
    phases: dict[str, float] = {}
    for r in page.rows:
        phases[r.phase] = phases.get(r.phase, 0.0) + r.real_dur
    human = [r.real_dur for r in page.rows if r.phase == "human wait"]
    return {
        "wall_s": round(page.real_span, ROUND_DIGITS),
        "phase_s": {k: round(v, ROUND_DIGITS) for k, v in sorted(phases.items(), key=lambda kv: -kv[1])},
        "human_waits": {"count": len(human), "longest_s": round(max(human, default=0.0), ROUND_DIGITS), "top": top_blocks(page, "human wait", detail)},
        "polling_top": top_blocks(page, "waiting/polling", detail),
        "subagents": len(page.subs),
        "critical_path": {
            "async_wait_s": round(page.crit.total_s, ROUND_DIGITS),
            "all_done_s": round(page.crit.all_done_s, ROUND_DIGITS),
            "woken_early_s": round(page.crit.woken_early_s, ROUND_DIGITS),
            "blockers": [
                {"label": b.label if detail else f"blocker #{i + 1}", "type": b.kind if detail else "", "secs": round(b.secs, ROUND_DIGITS)}
                for i, b in enumerate(page.crit.blockers[:5])
            ],
        },
        "parallelism": {"peak": page.par.peak, "average": round(page.par.average, ROUND_DIGITS), "dead_s": round(page.par.dead_s, ROUND_DIGITS)},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("transcript", nargs="?", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument(
        "--session", help="session id (prefix) to pick; for opencode the full session id"
    )
    ap.add_argument("--agent", choices=AGENTS, help="default: detect")
    ap.add_argument(
        "--no-detail",
        action="store_true",
        help=(
            "drop labels, subagent types and descriptions "
            "(the only way to guarantee nothing sensitive is shown)"
        ),
    )
    ap.add_argument("--since", type=parse_since, metavar="WINDOW", help="only draw and count the last WINDOW of the session, e.g. 90m, 2h, 45s")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--json", action="store_true", help="print the numbers (phases, waits, critical path, parallelism) as JSON instead of the page path")
    ap.add_argument("--card", type=Path, metavar="FILE.svg", help="also write a 1200x630 share card (numbers only, no labels)")
    a = ap.parse_args(argv)
    if a.transcript:
        agent, path = a.agent or detect(a.transcript), a.transcript
    else:
        agent, path = find_transcript(a.session, a.agent)
    sys.stderr.write(f"diagnosis: reading {agent} session {path}\n")
    page = build(agent, path, a.session if agent == "opencode" else None, detail=not a.no_detail, since=a.since)
    if page.skipped_lines:
        sys.stderr.write(f"diagnosis: skipped {page.skipped_lines} unparseable line(s)\n")
    out = _write_page(render_html(page), a.out)
    sys.stderr.write(f"diagnosis: {headline(page)}\n")
    if a.card:
        a.card.write_text(render_card(page), encoding="utf-8")
        sys.stdout.write(f"{a.card}\n")
    sys.stdout.write(json.dumps(summary(page, not a.no_detail), indent=2) + "\n" if a.json else f"{out}\n")
    if a.open:
        if sys.platform == "win32":
            os.startfile(out.resolve())
        else:
            subprocess.run(["open" if sys.platform == "darwin" else "xdg-open", str(out.resolve())], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
