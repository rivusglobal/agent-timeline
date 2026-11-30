<h1 align="center">agent-timeline</h1>

<p align="center">
  <strong>Speed up your agents 10x through micromanaging.</strong><br>
  <em>Your agent says it was "working" for 40 minutes. Where did the time go?</em>
</p>

<p align="center">
  <strong>A time breakdown for your AI coding agent sessions.</strong><br>
  Point it at a Claude Code, Codex or OpenCode session and it draws an interactive timeline<br>
  of where the time went: coding, tests, polling, git, subagents, or just waiting on you.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20OpenCode-111111?style=flat-square" alt="Works with Claude Code, Codex, OpenCode">
  <img src="https://img.shields.io/badge/dependencies-none-111111?style=flat-square" alt="No dependencies">
  <img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT license">
</p>

<p align="center">
  <a href="https://rivusglobal.github.io/agent-timeline/"><b>▶ Live interactive demo</b></a> &nbsp;·&nbsp;
  <code>/plugin marketplace add rivusglobal/agent-timeline</code> &nbsp;·&nbsp;
  <a href="https://github.com/rivusglobal/agent-timeline">⭐ Star if it saves you a wait</a>
</p>

<p align="center">
  <a href="https://rivusglobal.github.io/agent-timeline/"><img src="docs/assets/demo.gif" width="880" alt="25-second demo. A messy session log collapses into a timeline with a lane per phase, subagents, a parallelism strip and the critical path in red; zoom into a 20-minute human wait; hover an async wait to see which subagent the lead was blocked on; the headline counts up to about 1 hour that could be saved, and the list says what to change."></a>
  <br>
  <sub>25 seconds, from a made-up 6.5-hour session with 9 subagents. <a href="docs/assets/demo.mp4">MP4</a> · <a href="https://rivusglobal.github.io/agent-timeline/">try it live: hover, zoom, pin</a></sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.png">
    <img src="docs/assets/hero-light.png" width="880" alt="A session timeline: a headline saying about 1.05 hours could be saved of 4.2 tracked, KPI cards, one lane per phase, a parallelism strip, one row per subagent with the critical path in red, and a pinned tooltip on the 20-minute human wait.">
  </picture>
</p>

<p align="center">
  <strong>One command. One self-contained HTML file. Zoom, drag, hover, pin.</strong><br>
  The demo is a made-up session (<a href="examples/showcase">examples/showcase</a>): nothing real in it.
</p>

---

## Micromanage: from the picture to an agent that does not stop

Seeing the waste is half of it. The bundled **`micromanage`** skill reads the same numbers (`agent_timeline.py --json`) and turns them into a few standing rules for your agent, each one backed by a measured signal: default and proceed instead of asking when the human wait is large, never idle while a job runs, no sleep-and-poll loops, launch independent subagents in one message, split the task that sets the critical path, always keep something running. It ends every turn with a "do not stop" check, offers the rules for your `CLAUDE.md` or `AGENTS.md` (it asks first), and re-measures a few sessions later so you see what actually changed. "10x" is the ambition; the second timeline is the proof, whatever it says. See [skills/micromanage/SKILL.md](skills/micromanage/SKILL.md).

## What the demo session says

6.5 hours of wall clock, 3.9 hours of agent work, 9 subagents. agent-timeline flags **about 1 hour (25% of tracked time) that could be saved**, biggest first:

| Finding | Why |
|---|---|
| 9 subagents ran 5.3 h in total, about 48 min saveable | one audit subagent ran 1.3 h while four finished early: keep them narrow, stop early |
| 31% of tracked time is the agent idle on background work (~24 min) | the **critical path** names who the lead waited on: *update docs and the changelog* 20 min, *add tests* 12 min, *migrate webhooks* 11 min |
| 3 subagents ran back to back in one chain (~19 min) | they did not depend on each other: launch them in one message |
| 20 minutes waiting for you | batch the questions, let the agent continue past low-risk decisions |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/zoom-dark.png">
    <img src="docs/assets/zoom-light.png" width="880" alt="Zoomed into the 20-minute human wait: the agent finished at one point and nothing ran until the human answered; the next three subagents start one after another.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/critical-path-dark.png">
    <img src="docs/assets/critical-path-light.png" width="880" alt="The critical path table: each blocker, its type, how long the lead was blocked on it and its share of the async wait.">
  </picture>
</p>

A 40-minute session is rarely 40 minutes of work. Some of it is the model thinking, some of it is tests, some of it is the agent polling a job it could have been told about, some of it is subagents running one after another, and a lot of it is waiting for you to type. The transcript has every timestamp. Nobody reads a transcript.

agent-timeline reads it for you and draws it.

## What you get

- **A lane per phase.** Implementing, local commands, waiting/polling, git/PR, reading, delegation, thinking, context compaction, async wait, human wait. Faded = model time before a call.
- **Hover anything.** Even a 1px block: hit-testing is by lane and time with a few pixels of tolerance, so hairline blocks and the gaps between them still answer. Click to pin.
- **Who the lead waited on.** For sessions with subagents: a critical path that charges each stretch of async wait to the subagent or background job that finished last, a per-subagent phase table, a parallelism strip (how many agents ran at once, and the dead time when none did) and request and token totals per subagent and role.
- **Zoom, pan, minimap, phase filters,** and per-window stats for exactly what is on screen.
- **"How to deliver faster."** Known patterns matched against your session, biggest saving first: serial lookups that could be one parallel message, sleep loops, subagents run back to back.
- **Honest numbers.** A built-in "How these numbers are computed" section. Gaps over 30 minutes are drawn as idle, shortened on the axis, real on the tooltip.

## How it works

1. **Read the log.** The transcript already has a timestamp on every message and tool result. Nothing is instrumented and nothing is sent anywhere.
2. **Charge every second to one phase.** Model time before a call goes to that call's phase (a `pytest` run is *local commands*, `sleep` or a status poll is *waiting/polling*, `git`/`gh` is *git/PR*). Silence before your next prompt is *human wait*; silence before a hook or background result is *async wait*; a gap over 30 minutes is *idle*. Compaction is carved out as its own phase, so no second is counted twice.
3. **Draw it.** One self-contained HTML file: lanes, minimap, filters, per-window stats, and a "How to deliver faster" list matched against the numbers. The method is spelled out at the bottom of every page.

## Install

**Claude Code**, as two separate prompts:

```
/plugin marketplace add rivusglobal/agent-timeline
```
```
/plugin install agent-timeline@agent-timeline
```

**Any other agent, or no agent:** it is plain Python 3.11 or newer, standard library only.

```bash
git clone https://github.com/rivusglobal/agent-timeline
python agent-timeline/skills/agent-timeline/agent_timeline.py --open
```

**Cursor:** the skill folder is a standard agent skill, so link it once and Cursor can run it, plus a `/agent-timeline` command:

```bash
ln -s "$PWD/agent-timeline/skills/agent-timeline" ~/.cursor/skills/agent-timeline
mkdir -p ~/.cursor/commands && cp agent-timeline/.cursor/commands/agent-timeline.md ~/.cursor/commands/
```

Inside this repo, `.cursor/rules/agent-timeline.mdc` already tells Cursor when to use it. Cursor reads *other* tools' sessions: its own transcripts carry no per-call timestamps, so they cannot be drawn.

## Use

```bash
python agent_timeline.py --open                      # newest session of this project
python agent_timeline.py --agent claude|codex|opencode
python agent_timeline.py --session <id-prefix>
python agent_timeline.py path/to/session.jsonl --out timeline.html
python agent_timeline.py --no-detail --open          # share-safe: phase names and durations only
python agent_timeline.py --json                     # the numbers only (phases, waits, critical path, parallelism), for the micromanage skill
python agent_timeline.py --card card.svg             # 1200x630 share card: wall clock and who you waited on (numbers only)
```

In Claude Code, `/agent-timeline` does the same and tells you the two or three things the numbers say.

| Agent | Source | Timing |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | per tool call |
| Codex CLI | `~/.codex/sessions/**/rollout-*.jsonl` | per tool call (verified on hand-built fixtures) |
| OpenCode | `~/.local/share/opencode/opencode.db` | per assistant message |

## Privacy

agent-timeline reads your agent's own session logs (`~/.claude/projects`, `~/.codex/sessions`, `~/.local/share/opencode/opencode.db`, or the file you pass) and writes one HTML file. It runs entirely on your machine: no network calls, no telemetry, and the page makes none either. It never modifies the logs.

- **What ends up in the page:** timestamps, phase names, tool names, subagent ids, token counts, and a short label for each block taken from the tool call itself (a Bash description or first command line, a file name, a search pattern, a subagent task). Labels are cut to 140 characters and redacted for common secret shapes. Redaction is pattern based, so it is **best effort**: an unusual secret shape can slip through.
- **What never does:** the text of your prompts or of the agent's replies. It is not stored, not even a snippet.
- **Before you share a page**, run it with `--no-detail`. That drops every label, subagent type and subagent description and leaves phase names, durations and counts only. It is the only guarantee. A page made without it should be treated like your terminal history.
- The default output file is created private (`0600`) in your temp directory, never over an existing file or through a symlink.

To report a vulnerability or a secret the redaction missed, see [SECURITY.md](SECURITY.md).

## FAQ

**Does it change my session or send anything anywhere?**
No. It reads the log and writes an HTML file.

**Why is a 3-hour gap drawn so short?**
Gaps over 30 minutes are `idle (long gap)`, drawn 90 seconds wide so they do not swallow the axis. The tooltip shows the real time.

**Can it read Cursor or Aider sessions?**
Not yet. Cursor's own transcripts carry no per-call timestamps (it can still *run* this, see Install). Aider isn't supported. Adding an agent is one function: see [CONTRIBUTING](.github/CONTRIBUTING.md).

## License

[MIT](LICENSE). See also the [changelog](CHANGELOG.md), [contributing guide](.github/CONTRIBUTING.md), [security policy](SECURITY.md) and [code of conduct](CODE_OF_CONDUCT.md).
