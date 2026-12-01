# Security policy

## What this tool touches

micromanage-agents reads your agent's session logs on your own machine (`~/.claude/projects`, `~/.codex/sessions`, `~/.local/share/opencode/opencode.db`, or a path you pass) and writes one HTML file. It makes no network calls, and the page it writes makes none. It never changes the logs. The `micromanage` skill proposes edits to your own `CLAUDE.md`, rules and settings and applies only the ones you accept.

## Reporting a vulnerability

Please report privately through GitHub: **Security** tab of this repository, then **Report a vulnerability** (private vulnerability reporting). Do not open a public issue for something exploitable or for a secret that the redaction missed. Expect an answer within a week.

In scope: a crafted transcript that makes the script run code, write outside the chosen output path, or put markup that runs script into the page; a secret shape that the redaction should catch and does not; anything in `--no-detail` output that still carries text from your session.

## Limits you should know

- Redaction is pattern based and **best effort**. Labels can still contain command lines and file names. Before you share a page, run with `--no-detail`: it leaves phase names and durations only.
- A page made without `--no-detail` should be treated like your terminal history.
- "No network calls" was checked by reading the imports and the demo page, not with a network monitor.
