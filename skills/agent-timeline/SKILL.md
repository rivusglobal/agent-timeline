---
name: agent-timeline
description: One-click zoomable timeline of where an AI coding agent session's time went by phase (implementing, local commands/tests, waiting/polling, git/PR, delegation, async wait, ...). Works for Claude Code, Codex CLI and OpenCode. Use when the user asks for a session timeline, time breakdown, "where did the time go", or runs /agent-timeline. Works in any repo.
---

# Session timeline

Generates a self-contained interactive HTML (wheel zoom, drag pan, minimap, phase filters, per-window stats) from an agent's own session log. The skill renders the page itself (`template.html`); no design tool or Artifact is needed. Hover a block to see what was happening; click to pin it. Each block carries a short label from the tool call itself (a Bash description or first command line, a file name, a search pattern, a subagent task), redacted by pattern (BEST EFFORT: unusual secret shapes can slip through) and truncated to 140 characters. Assistant and user message text is never stored. The page can still show command lines and file names, so pass `--no-detail` before sharing it: it is the only guarantee, leaving phase names and durations only (labels, subagent types and descriptions are dropped).

## Run

```bash
python ~/.claude/skills/agent-timeline/agent_timeline.py --open
```

- No argument: newest session across Codex, OpenCode and Claude Code sessions of the current directory's project only (another project's Claude session is never picked silently; use `--session`). The chosen file is printed to stderr.
- `--agent claude|codex|opencode` limits discovery; `--session <id>` picks one (id prefix; full id for opencode).
- Or pass a path: a `.jsonl` (format detected) or `opencode.db`. `--out FILE` sets the output; default is a fresh private (0600) `agent-timeline-*.html` made with `mkstemp` in the temp dir, never an existing or symlinked path. `--card FILE.svg` also writes a numbers-only share card.

## Subagent views (Claude Code sessions with subagents)

Subagents come from `<session>/subagents/**/agent-*.jsonl` and their `.meta.json` (a `parentAgentId` makes a child of another subagent). The page adds, computed in `subagents.py`:

- **Critical path**: each stretch of the lead's async wait is charged to the subagent or background job that stopped last before the lead resumed. Table by blocker with share of async wait, highlighted on the lanes.
- **Subagent phases**: the same phase classification run on each subagent's own transcript, sortable, with a stacked bar; "include children" adds children's working time, never their waits.
- **Parallelism strip**: agents running at once over time, peak, time-weighted average and dead time (lead waiting, no agent running).
- **Cost and tokens**: requests and input/output/cache tokens per subagent and per agent type, from the transcripts' usage fields. No dollar figures: the logs carry no prices.

A subagent's seconds are also charged to its launcher (delegation or async wait): never add them to the lead's phases.

## After running

**Delegate, do not run inline.** The script reads a whole transcript and prints a lot, which would interrupt the main session's context. Spawn one subagent (Agent tool, `general-purpose`; in Cursor, a subagent/background task) with the run command and these instructions: run it, read the numbers, and reply with only the output path and 2-3 findings (largest active phase, async wait share, polling) in under 80 words. Never paste transcript text into the reply. Relay that reply to the user. If the host has no subagent tool, run it inline.

Publish as a private Artifact only if the user asks to share it.

## Supported agents

| Agent | Source | Timing quality |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | per tool call (use and result timestamps) |
| Codex CLI | `~/.codex/sessions/**/rollout-*.jsonl` | per tool call; verified on hand-built fixtures, no real rollout was available |
| OpenCode | `~/.local/share/opencode/opencode.db` | per assistant message: model time = created to streamed, tool time = streamed to completed (no per-tool times) |
| Cursor | `~/.cursor/projects/*/agent-transcripts` | not supported: transcripts carry no timestamps |
| Aider, others | | not supported yet |

## Add an agent

Write `read_<agent>(path) -> phase_report.Transcript` in `adapters.py`: assistant turns (`Message` with first/last timestamp and `ToolUse` list), `result_ts[tool_call_id]`, and `UserEvent`s. Route tool names through `adapters.normalize` so the shell-command classifier applies. Add the agent to `find_transcript`, `detect` and `read` in `agent_timeline.py`, and add a fixture test with known phase seconds.

## Notes

- Tests and the synthetic sample session live at the repo root (`tests/`, `scripts/make_sample.py`); run `python -m unittest discover -s tests`.
- Context compaction (Claude Code `compact_boundary` record, which carries its duration and token counts) is its own phase. Its time is carved out of the surrounding wait or model time, and the synthetic `isCompactSummary` message is not counted as a human prompt. Other agents' compaction is not detected.
- The page has a "How these numbers are computed" section; keep it in step with the method.
- Intervals over 30 min are `idle (long gap)`, drawn 90 s wide so they do not swallow the axis; the axis and tooltips show real time.
