# Changelog

All notable changes to this project. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.0] - unreleased

### Added
- Subagent views for Claude Code sessions: a critical path (which subagent or background job the lead waited on), per-subagent phase table, parallelism strip with dead time, and request/token totals per subagent and per agent type.
- Subagents launched by other subagents (`parentAgentId`) and workflow-launched ones (`subagents/**/agent-*.jsonl`) are found; duplicate copies are counted once.
- Tests for the critical path, parallelism, token totals, redaction and the no-detail page.
- CI runs the tests on Python 3.11 to 3.13 on Linux and macOS.
- `CHANGELOG.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates, and a privacy section in the README.

### Changed
- Wait blocks no longer carry a snippet of the agent's last message or of the prompt that ended the wait. Message text is never stored; labels come from the tool call only.
- Redaction also catches a bare `user:password@host` on any host and an `@` inside the password.
- With no argument, a Claude Code session is picked only from the current directory's project.
- The default output file is created private (0600), never over an existing or symlinked path.
- Supported Python is 3.11 and newer (stated; the code already needed `enum.StrEnum`).

## [0.1.0] - 2026-11-19

### Added
- Zoomable, hoverable timeline of where a Claude Code, Codex CLI or OpenCode session's time went, with a minimap, phase filters, "How to deliver faster" and `--no-detail`, `--card`.
