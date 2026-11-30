<p align="center">
  <img src="https://rivusglobal.github.io/agent-timeline/assets/banner.png" width="880" alt="78 hours of agent time, about 27 of them avoidable: a real week-long session timeline with a lane per phase.">
</p>

<h1 align="center">agent-timeline</h1>

<p align="center">
  <em>Your agent says it was "working" for 40 minutes. Where did the time go?</em>
</p>

<p align="center">
  <strong>A time breakdown for your AI coding agent sessions.</strong><br>
  Point it at a Claude Code, Codex or OpenCode session and it draws an interactive timeline<br>
  of where the time went: coding, tests, polling, git, or just waiting on you.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20OpenCode-111111?style=flat-square" alt="Works with Claude Code, Codex, OpenCode">
  <img src="https://img.shields.io/badge/dependencies-none-111111?style=flat-square" alt="No dependencies">
  <img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT license">
</p>

<p align="center">
  <a href="https://rivusglobal.github.io/agent-timeline/demo.html"><b>Live demo</b></a> &nbsp;·&nbsp;
  <code>/plugin marketplace add rivusglobal/agent-timeline</code> &nbsp;·&nbsp;
  <a href="https://github.com/rivusglobal/agent-timeline">⭐ Star if it saves you a wait</a>
</p>

<p align="center">
  <a href="https://rivusglobal.github.io/agent-timeline/demo.html"><img src="https://rivusglobal.github.io/agent-timeline/assets/hero.png" width="880" alt="A session timeline: lanes per phase (implementing, local commands, waiting/polling, git/PR, human wait, async wait), a minimap, a pinned tooltip on a 20-minute human wait, and a list of what to change to deliver faster."></a>
</p>

<p align="center">
  <strong>One command. One self-contained HTML file. Zoom, drag, hover, pin.</strong><br>
  <a href="https://rivusglobal.github.io/agent-timeline/demo.html">Open the live demo</a> (a made-up session, nothing real in it).
</p>

---

## Demo

```console
$ python agent_timeline.py --open
agent-timeline: reading claude session ~/.claude/projects/.../3f2a91c0.jsonl
/tmp/agent-timeline-x8k2.html          # opens in your browser
```

For a 41-minute session, the page tells you:

| Phase | Time | |
|---|---|---|
| human wait | 20 min | the agent finished, asked a question, and sat until you answered |
| async wait | 14 min | idle on a background test run it could have checked sooner |
| local commands | 2.4 min | the payments test run |
| waiting/polling | 1.2 min | `sleep 55; gh pr checks` |
| git/PR, reading, editing, thinking | ~3 min | everything else |

Then **"How to deliver faster"** lists what to change, biggest saving first, for example: *"Waiting for you is 50% of tracked time. Batch questions into one message and let the agent continue past low-risk decisions."*

**[Try it live in your browser](https://rivusglobal.github.io/agent-timeline/demo.html)**: hover any block, click to pin, scroll to zoom. It is a made-up session, nothing real in it.

A 40-minute session is rarely 40 minutes of work. Some of it is the model thinking, some of it is tests, some of it is the agent polling a job it could have been told about, and a lot of it is waiting for you to type. The transcript has every timestamp. Nobody reads a transcript.

agent-timeline reads it for you and draws it.

<p align="center">
  <img src="https://rivusglobal.github.io/agent-timeline/assets/demo.gif" width="880" alt="Demo: hover a 1px block, a test run, a 20-minute human wait and an async wait, then zoom in and hover the hairlines.">
</p>

## What you get

- **A lane per phase.** Implementing, local commands, waiting/polling, git/PR, reading, delegation, thinking, context compaction, async wait, human wait. Faded = model time before a call.
- **Hover anything.** Even a 1px block: hit-testing is by lane and time with a few pixels of tolerance, so hairline blocks and the gaps between them still answer. Click to pin.
- **Who the lead waited on.** For sessions with subagents: a critical path that charges each stretch of async wait to the subagent or background job that finished last, a per-subagent phase table, a parallelism strip (how many agents ran at once, and the dead time when none did) and request and token totals per subagent and role.
- **Zoom, pan, minimap, phase filters,** and per-window stats for exactly what is on screen.
- **"How to deliver faster."** Known patterns matched against your session, biggest saving first: serial lookups that could be one parallel message, sleep loops, subagents run back to back.
- **Honest numbers.** A built-in "How these numbers are computed" section. Gaps over 30 minutes are drawn as idle, shortened on the axis, real on the tooltip.

<p align="center">
  <img src="https://rivusglobal.github.io/agent-timeline/assets/hover.png" width="880" alt="The same page with the 20-minute human-wait block pinned: Waiting for your next prompt.">
</p>

### A real session: ~27 hours of savings found

One week of a real Claude Code session: 163 h of wall clock, 77.7 h tracked, 412 subagents. agent-timeline flags **~27 h (35%) that could be saved**, and the headline sits right above the timeline so it is the first thing you see. The biggest findings: subagents run one after another instead of in parallel, 78% of tracked time spent idle on background jobs, and slow git/PR calls. Estimates are rough and overlapping findings are counted once.

<p align="center">
  <img src="https://rivusglobal.github.io/agent-timeline/assets/real-session.png" width="880" alt="A real week-long session: the headline reads ~27.02 h could be saved of 77.73 h tracked (35%), above the KPI cards and the zoomable timeline with a lane per phase.">
</p>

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
python agent_timeline.py --open                      # newest session on this machine
python agent_timeline.py --agent claude|codex|opencode
python agent_timeline.py --session <id-prefix>
python agent_timeline.py path/to/session.jsonl --out timeline.html
python agent_timeline.py --no-detail --open          # share-safe: phase names and durations only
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
