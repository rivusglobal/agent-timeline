"""Subagent analytics for the session timeline: who the lead waited on, how many agents ran at once,
and what each agent cost in tokens.

Every time is seconds on one clock (the page uses offsets from the session start). An agent is
*running* in its active phases only: waiting for a human, waiting on background work and idle gaps
are not running. Dollar cost is not computed: the logs carry token counts, not prices.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import IntEnum

import phase_report as pr

NOTIFY_GRACE_S = 10.0  # a finisher's completion notice reaches the lead this soon after it stops
JOB_TYPE = "background job"

Span = tuple[float, float]


class NoBlocker(IntEnum):
    """Why a stretch of async wait has no agent or job to blame."""

    ALL_DONE = -1  # nothing was running: the lead sat on a hook, a message or an idle host
    WOKEN_EARLY = -2  # agents were still running when the lead resumed, so none of them blocked it


@dataclass(frozen=True)
class Runner:
    """One agent or background job: ``sub`` is its subagent lane (-1 for a job), ``spans`` the
    sorted, non-overlapping stretches it was running."""

    label: str
    kind: str
    sub: int
    spans: tuple[Span, ...]


@dataclass(frozen=True)
class Blocker:
    label: str
    kind: str
    sub: int
    secs: float


@dataclass(frozen=True)
class BlockedSpan:
    start: float
    dur: float
    blocker: int  # index into ``CriticalPath.blockers``, or a ``NoBlocker`` value


@dataclass(frozen=True)
class CriticalPath:
    total_s: float
    blockers: tuple[Blocker, ...]  # most blocking first
    all_done_s: float
    woken_early_s: float
    segs: tuple[BlockedSpan, ...]


@dataclass(frozen=True)
class Concurrency:
    rows: tuple[tuple[float, float, int], ...]  # (start, dur, agents running), only count > 0
    peak: int
    average: float
    dead: tuple[Span, ...]  # the lead waited on async work while no agent was running
    dead_s: float


@dataclass(frozen=True)
class UsageTotals:
    requests: int
    with_usage: int
    input: int
    output: int
    cache_read: int
    cache_create: int
    models: tuple[tuple[str, int], ...]  # (model, requests), most used first


def merge_spans(spans: Iterable[Span]) -> tuple[Span, ...]:
    """Sorted spans with overlapping or touching ones joined; empty ones dropped."""
    merged: list[Span] = []
    for start, end in sorted(spans):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return tuple(merged)


def _blame(
    runners: Sequence[Runner], starts: list[list[float]], a: float, b: float
) -> tuple[int | None, float, bool]:
    """(blocker, when it finished, whether anyone was still running at ``b``) for the wait [a, b].

    The blocker is the runner that stopped last before the lead resumed. A runner still running at
    ``b`` did not end this wait, so it cannot be its blocker.
    """
    blocker: int | None = None
    finish = a
    working = False
    for i, runner in enumerate(runners):
        j = bisect_left(starts[i], b) - 1  # the last span that began before the wait ended
        if j >= 0 and runner.spans[j][0] > b - NOTIFY_GRACE_S and runner.spans[j][1] > b:
            j -= 1  # it only resumed as the lead did, so the span before it is where it stopped
        if j < 0 or runner.spans[j][1] <= a:
            continue
        end = runner.spans[j][1]
        if end > b:
            working = True
        elif blocker is None or end > finish:
            blocker, finish = i, end
    return blocker, finish, working


def critical_path(waits: Sequence[Span], runners: Sequence[Runner]) -> CriticalPath:
    """Who each stretch of the lead's async wait was spent on.

    A runner counts as running during a wait if one of its spans overlaps it. The blocker is the
    runner that stopped last before the lead resumed, and it gets the wait up to that moment; any
    remainder longer than ``NOTIFY_GRACE_S`` has no blocker. A runner still running when the lead
    resumed is never the blocker. The pieces add up to the wait exactly.
    """
    starts = [[s for s, _ in r.spans] for r in runners]
    pieces: list[tuple[float, float, int]] = []
    for a, b in waits:
        blocker, finish, working = _blame(runners, starts, a, b)
        tail = NoBlocker.WOKEN_EARLY if working else NoBlocker.ALL_DONE
        if blocker is None:
            pieces.append((a, b - a, tail))
        elif b - finish <= NOTIFY_GRACE_S:
            pieces.append((a, b - a, blocker))
        else:
            pieces += [(a, finish - a, blocker), (finish, b - finish, tail)]
    secs: defaultdict[int, float] = defaultdict(float)
    for _, dur, who in pieces:
        secs[who] += dur
    ranked = sorted((i for i in secs if i >= 0), key=lambda i: -secs[i])
    order = {runner_index: n for n, runner_index in enumerate(ranked)}
    return CriticalPath(
        total_s=sum(secs.values()),
        blockers=tuple(
            Blocker(runners[i].label, runners[i].kind, runners[i].sub, secs[i]) for i in ranked
        ),
        all_done_s=secs[NoBlocker.ALL_DONE],
        woken_early_s=secs[NoBlocker.WOKEN_EARLY],
        segs=tuple(BlockedSpan(s, d, order.get(w, w)) for s, d, w in pieces),
    )


def _overlap(left: Sequence[Span], right: Sequence[Span]) -> list[Span]:
    """The parts covered by both of two sorted, non-overlapping span lists."""
    out: list[Span] = []
    i = j = 0
    while i < len(left) and j < len(right):
        start, end = max(left[i][0], right[j][0]), min(left[i][1], right[j][1])
        if end > start:
            out.append((start, end))
        if left[i][1] < right[j][1]:
            i += 1
        else:
            j += 1
    return out


def concurrency(
    running: Iterable[Span], waits: Sequence[Span], away: Sequence[Span]
) -> Concurrency:
    """How many agents were running at once.

    ``running`` is every agent's running spans (the lead's included, one per agent, none
    overlapping within an agent); ``waits`` the lead's async-wait spans; ``away`` the lead's idle
    gaps. The average is over wall time minus the idle gaps in which no agent ran either.
    """
    spans = list(running)
    waits, away = merge_spans(waits), merge_spans(away)
    events = sorted([(s, 1) for s, _ in spans] + [(e, -1) for _, e in spans])
    begin = min([t for t, _ in events] + [s for s, _ in waits] + [s for s, _ in away])
    end = max([t for t, _ in events] + [e for _, e in waits] + [e for _, e in away])
    rows: list[tuple[float, float, int]] = []
    zero: list[Span] = []
    count, prev = 0, begin
    for t, delta in [*events, (end, 0)]:
        if t > prev:
            if count:
                rows.append((prev, t - prev, count))
            else:
                zero.append((prev, t))
            prev = t
        count += delta
    dead = _overlap(merge_spans(zero), waits)
    counted = (end - begin) - sum(e - s for s, e in _overlap(merge_spans(zero), away))
    return Concurrency(
        rows=tuple(rows),
        peak=max((c for _, _, c in rows), default=0),
        average=sum(d * c for _, d, c in rows) / counted if counted else 0.0,
        dead=tuple(dead),
        dead_s=sum(e - s for s, e in dead),
    )


def background_jobs(tr: pr.Transcript, agent_keys: set[str], t0: float) -> list[tuple[str, Span]]:
    """(launch label, (launch, completion) offsets) of each background tool call that is not a
    subagent and has a completion notice. The job is running from its launch to that notice."""
    launches = {t.tool_use_id: (m.last_ts, t) for m in tr.messages.values() for t in m.tools}
    jobs: dict[str, tuple[str, Span]] = {}
    for n in tr.notifications:
        launch = launches.get(n.tool_use_id)
        if launch is None or not launch[1].background or n.task_id in agent_keys:
            continue
        jobs.setdefault(n.tool_use_id, (launch[1].label, (launch[0] - t0, n.ts - t0)))
    return list(jobs.values())


def usage_totals(tr: pr.Transcript) -> UsageTotals:
    """Requests and token counts of one transcript. Requests whose log carries no usage are
    counted but add no tokens (nothing is estimated)."""
    used = [m.usage for m in tr.messages.values() if m.usage is not None]
    models = Counter(m.model for m in tr.messages.values() if m.model)
    return UsageTotals(
        requests=len(tr.messages),
        with_usage=len(used),
        input=sum(u.input for u in used),
        output=sum(u.output for u in used),
        cache_read=sum(u.cache_read for u in used),
        cache_create=sum(u.cache_create for u in used),
        models=tuple(models.most_common()),
    )
