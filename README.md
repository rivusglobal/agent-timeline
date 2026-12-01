# micromanage-agents

Find the time your agent wasted.

## demo

<a href="https://rivusglobal.github.io/micromanage-agents/"><img src="docs/assets/poster.webp" width="880" height="656" alt="The demo page zoomed into the worst offender: the same command run five times."></a>

[Live demo](https://rivusglobal.github.io/micromanage-agents/) (hover, zoom, pin) · [MP4 of the animation](docs/assets/demo.mp4)

[![A 19 second demo: the headline number, the timeline, a zoom on the worst offender, and the minutes left to fix.](docs/assets/demo.gif)](https://rivusglobal.github.io/micromanage-agents/)

micromanage-agents (formerly agent-timeline) reads the log of a Claude Code, Codex CLI or OpenCode session and draws where the time went. Editing, tests, polling, git, subagents and the time the agent sat waiting for you each get a lane. You get one HTML file you can zoom and hover, plus a ranked list of what to change. It runs on your machine and sends nothing anywhere.

It ships two skills that work as a loop:

- **`diagnosis`** shows where a session's time went: the zoomable page, the ranked findings, the terminal summary.
- **`micromanage`** finds why your sessions stall: it opens the slowest moments in your real transcripts, audits what your `CLAUDE.md`, rules, permissions and hooks already say, and changes your setup only where it is at fault. It then measures again. See [From the numbers to rules](#from-the-numbers-to-rules).

## Limits

- The sample session below is made up: 5.7 hours, nine subagents, and 49 minutes it says could be saved.
- "Could be saved" is a rough heuristic, not a measured speedup.
- It has run on 331 real Claude Code sessions without a crash.
- Codex CLI and Windows are untested on real logs. OpenCode got light testing. Cursor transcripts cannot be drawn.
- "Local only" was checked by reading the imports and the demo page, not with a network monitor.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.webp">
  <img src="docs/assets/hero-light.webp" width="880" height="920" alt="The report for the sample session: 49.2 minutes could be saved out of 3.81 hours tracked, a lane per phase, a parallelism strip and one row per subagent with the critical path in lime.">
</picture>

## Try it

You need Python 3.11 or newer. There is nothing to install.

```bash
git clone https://github.com/rivusglobal/micromanage-agents
cd micromanage-agents
python3 skills/diagnosis/diagnosis.py examples/showcase/5a1c9e02.jsonl --open
```

That opens the sample session described below. To read your own newest session, run the same script from your project folder without the path:

```bash
python3 /path/to/micromanage-agents/skills/diagnosis/diagnosis.py --open
```

In Claude Code you can install it as a plugin instead. Send these as two prompts:

```
/plugin marketplace add rivusglobal/micromanage-agents
```
```
/plugin install micromanage-agents@micromanage-agents
```

Then ask for `/diagnosis`. For Cursor, link the skill folder once and copy the command:

```bash
ln -s "$PWD/skills/diagnosis" ~/.cursor/skills/diagnosis
mkdir -p ~/.cursor/commands && cp .cursor/commands/diagnosis.md ~/.cursor/commands/
```

Cursor can run it, but it cannot be drawn: Cursor's own transcripts have no per-call timestamps.

## The sample session

`examples/showcase` is made up. A lead agent migrates a billing service and farms work out to nine subagents over 5.7 hours. The `diagnosis` skill estimates that 49 minutes of the 3.8 hours it can track could have been saved. The estimate counts overlapping findings once, so the items below do not add up to it.

| Finding | Estimated saving |
|---|---|
| Nine subagents ran 4.6 hours in total; one of them reran the same SDK generation command five times | 41 min |
| The lead sat idle on background work for 1.3 hours | 24 min |
| Four subagents ran one after another that did not depend on each other | 24 min |
| Tests and local commands, run in the foreground | 7 min |

The critical path table shows who the lead was actually waiting on. The SDK subagent held it up for 16 minutes, more than anything else with a name.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/zoom-dark.webp">
  <img src="docs/assets/zoom-light.webp" width="880" height="544" alt="Zoomed into the SDK subagent: five long runs of the same command, the lead's async wait underlined in lime where this subagent was the blocker.">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/critical-path-dark.webp">
  <img src="docs/assets/critical-path-light.webp" width="880" height="313" alt="The critical path table: each blocker, its type, how long the lead was blocked on it and its share of the async wait.">
</picture>

## What the page shows

Each phase has a lane: implementing, local commands, waiting and polling, git and PR, reading, delegation, thinking, context compaction, async wait and human wait. Faded blocks are model time before a call. You can zoom, pan, filter phases and hover any block, even one pixel wide, and click to pin it.

For sessions with subagents there is more. The critical path charges each stretch of async wait to the subagent or background job that finished last. A table lists every subagent's own phases. A strip shows how many agents ran at once and the dead time when none did. Request and token totals are given per subagent and per role.

At the bottom, "How to deliver faster" lists the patterns it found, biggest saving first: lookups issued one at a time, sleep loops, subagents run in a chain. The method is written out at the bottom of every page, and gaps longer than 30 minutes are drawn as idle, shortened on the axis and real in the tooltip.

## From the numbers to rules

The `micromanage` skill does not hand out a standard list of rules. It works in this order:

1. **Measure** many sessions (`diagnosis.py --json`), drop idle time and scheduler-started sessions.
2. **Find the moments.** The JSON lists the longest human waits and polling stretches with a UTC timestamp. The skill opens the transcript there and classifies each wait: avoidable question, permission prompt, legitimate gate, finished and reported, stopped early, foreground wait, serial subagents.
3. **Audit your setup first.** It reads your `CLAUDE.md`, rules, `settings.json` permissions and hooks and asks: is this cause already covered? If so, why did the wait still happen (vague wording, buried, contradicted, needs enforcement)? Does a rule or hook cause the wait?
4. **Change the least.** A permission or hook beats editing a rule, and editing a rule beats adding one. Each finding names the evidence, the file and line that says what today, the exact change and an upper-bound saving. It asks before touching your files, and measures again a week later.

See [skills/micromanage/SKILL.md](skills/micromanage/SKILL.md).

## How it works

The transcript already has a timestamp on every message and tool result, so nothing is instrumented. Each second goes to one phase. Model time before a call goes to that call's phase: a `pytest` run is local commands, `sleep` or a status poll is waiting, `git` and `gh` are git. Silence before your next prompt is human wait, silence before a hook or background result is async wait, and a gap over 30 minutes is idle. Compaction is carved out so no second is counted twice.

## Options

The script is `skills/diagnosis/diagnosis.py`; run it from your project folder.

```bash
python3 diagnosis.py --open                  # newest session of this project
python3 diagnosis.py --agent claude|codex|opencode
python3 diagnosis.py --session <id-prefix>
python3 diagnosis.py path/to/session.jsonl --out timeline.html
python3 diagnosis.py --no-detail --open      # safe to share: phase names and durations only
python3 diagnosis.py --json                  # the numbers only, for the micromanage skill
python3 diagnosis.py --since 90m             # only the last 90 minutes (also 2h, 45s)
python3 diagnosis.py --card card.svg         # 1200x630 share card, numbers only
```

| Agent | Where the log is | Timing |
|---|---|---|
| Claude Code | `~/.claude/projects/*/*.jsonl` | per tool call |
| Codex CLI | `~/.codex/sessions/**/rollout-*.jsonl` | per tool call (checked on hand-built fixtures only) |
| OpenCode | `~/.local/share/opencode/opencode.db` | per assistant message |

On Windows the same paths sit under your user folder (`%USERPROFILE%\.claude\projects`, `%USERPROFILE%\.codex\sessions`, `%USERPROFILE%\.local\share\opencode\opencode.db`). Claude Code names each project folder after the working directory with every character that is not a letter or digit turned into `-` (`C:\Users\me\app` becomes `C--Users-me-app`), and the script looks for that name. Run it as `py -3.13 diagnosis.py`. This is from the agents' documented layout and unit tests of the folder name; it has not been run on a Windows machine yet, so if a path differs for you, pass the log file directly and open an issue.

## Privacy

It reads your agent's own session logs (`~/.claude/projects`, `~/.codex/sessions`, `~/.local/share/opencode/opencode.db`, or the file you give it) and writes one HTML file. It makes no network calls and neither does the page. It never changes the logs.

The page holds timestamps, phase names, tool names, subagent ids, token counts and a short label for each block taken from the tool call: a Bash description or first command line, a file name, a search pattern, a subagent task. Labels are cut to 140 characters and redacted for common secret shapes. Redaction is pattern based, so an unusual secret can get through. The text of your prompts and of the agent's replies is never stored.

Before you share a page, run it with `--no-detail`. That drops every label and subagent description and leaves phase names, durations and counts. A page made without it is as sensitive as your terminal history. The default output file is created private (`0600`) in your temp directory, never over an existing file or through a symlink.

To report a vulnerability or a secret the redaction missed, see [SECURITY.md](SECURITY.md).

## Questions

Does it change my session or send anything? No. It reads the log and writes an HTML file.

Why is a three-hour gap drawn so short? Gaps over 30 minutes are idle and drawn 90 seconds wide so they do not swallow the axis. The tooltip shows the real time.

Can it read Aider sessions? Not yet. Adding an agent takes one function; see [CONTRIBUTING](.github/CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE). The page embeds a subset of JetBrains Mono under the SIL Open Font License ([skills/diagnosis/fonts/OFL.txt](skills/diagnosis/fonts/OFL.txt)). Changes are in the [changelog](CHANGELOG.md).
