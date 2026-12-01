# Changelog

All notable changes to this project. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed
- The project is called micromanage-agents everywhere (formerly agent-timeline); its two skills are `diagnosis` and `micromanage`. The README, front page, plugin and marketplace descriptions, SECURITY, CONTRIBUTING and issue templates use that name.
- The README and the front page lead with "Find the time your agent wasted." The earlier speedup slogan is gone: nothing measured supports a speedup multiplier.
- The README has a Limits section: the sample session is made up, "could be saved" is a heuristic, and which agents and platforms are untested on real logs.
- The script is now `skills/diagnosis/diagnosis.py` (was `agent_timeline.py`), so no file keeps the old name. Update any command or alias that calls the old path, and re-copy `.cursor/commands/diagnosis.md` if you copied it before.
- The demo animation and social preview name micromanage-agents, and the animation's install line now reads `/plugin marketplace add rivusglobal/micromanage-agents`.

## [0.2.0] - 2026-11-30

### Added
- `micromanage` skill: turns the timeline's numbers into orchestration rules (default and proceed, never idle while a job runs, parallel subagents, keep something running) with a "do not stop" end-of-turn check and a re-measure step; `agent_timeline.py --json` prints those numbers.
- Subagent views for Claude Code sessions: a critical path (which subagent or background job the lead waited on), per-subagent phase table, parallelism strip with dead time, and request/token totals per subagent and per agent type.
- Subagents launched by other subagents (`parentAgentId`) and workflow-launched ones (`subagents/**/agent-*.jsonl`) are found; duplicate copies are counted once.
- Tests for the critical path, parallelism, token totals, redaction and the no-detail page.
- CI runs the tests on Python 3.11 to 3.13 on Linux and macOS.
- A new demo: a 25 s animated GIF (and MP4) that tells the story end to end, light and dark stills of the full page, the zoom and the critical path, a 1280x640 social preview, and a live GitHub Pages site (`docs/index.html`). All of it is rebuilt from a made-up 5.7-hour, nine-subagent session (`examples/showcase`, `scripts/make_showcase.py`, `scripts/make_assets.py`).
- `CHANGELOG.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates, and a privacy section in the README.

### Changed
- The report page has a new look: graphite or off-white with one lime accent used for the critical path and the headline, a bundled monospace face (JetBrains Mono, OFL), one large number instead of a row of cards, and neutral lane colours.
- The README leads with the animation and shows every graph as images that render on GitHub, which strips JavaScript. The real-session screenshot and banner are gone, so no number in the repo comes from a real session.
- Wait blocks no longer carry a snippet of the agent's last message or of the prompt that ended the wait. Message text is never stored; labels come from the tool call only.
- Redaction also catches a bare `user:password@host` on any host and an `@` inside the password.
- With no argument, a Claude Code session is picked only from the current directory's project.
- The default output file is created private (0600), never over an existing or symlinked path.
- Supported Python is 3.11 and newer (stated; the code already needed `enum.StrEnum`).

## [0.1.0] - 2026-11-19

### Added
- Zoomable, hoverable timeline of where a Claude Code, Codex CLI or OpenCode session's time went, with a minimap, phase filters, "How to deliver faster" and `--no-detail`, `--card`.
