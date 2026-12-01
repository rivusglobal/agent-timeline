# Contributing to micromanage-agents

Small, focused changes are easiest to merge. Run `python -m unittest discover -s tests -v` before you open a PR; it must pass (Python 3.11 to 3.13, standard library only). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities as described in [SECURITY.md](SECURITY.md), not in a public issue.

## Add an agent

Write `read_<agent>(path) -> phase_report.Transcript` in `skills/diagnosis/adapters.py`: assistant turns (`Message` with first and last timestamp and a `ToolUse` list), `result_ts[tool_call_id]`, and `UserEvent`s. Route tool names through `adapters.normalize`. Register the agent in `find_transcript`, `detect` and `read` in `skills/diagnosis/diagnosis.py`, and add a fixture test with known phase seconds, as `tests/test_subagents.py` does for a made-up session.

## Changing the numbers

`phase_report.py` owns the phase accounting, `subagents.py` the critical path, parallelism and token totals, and `template.html` has a "How these numbers are computed" section. Change them together.

## Privacy

Any new text shown on the page must go through `phase_report.redact` and be dropped by `--no-detail`. A test must show both. Message text (what the agent or the human wrote) is never stored; do not add it back.

## The sample sessions

`examples/sample-session.jsonl` (small, the tests assert its numbers) is made up by `scripts/make_sample.py`; `examples/showcase/` (5.7 hours, nine subagents, the README demo) is made up by `scripts/make_showcase.py`. Both are deterministic. Never put a real session in this repo (no transcripts, pages, screenshots or numbers taken from one).

## Claims

Call the project micromanage-agents (the skills are `diagnosis` and `micromanage`). Make no speedup or before/after claim: the "could be saved" figure is a heuristic estimate, not a measurement. Keep the README's Limits section true.

## Demo media

`docs/demo.html` (also `docs/index.html`, the GitHub Pages site), the WebP stills, `docs/assets/demo.gif` (under 600 KB), `demo.mp4`, `poster.webp` and `social-preview.png` are all produced from the showcase session by `python scripts/make_assets.py` (needs Playwright with Chrome, Pillow, `gifski` and `ffmpeg`). Regenerate them whenever the page changes and keep `demo.gif` under 600 KB and each still under 100 KB. `docs/assets/social-preview.png` (1280x640) is the one to upload as the repository's social preview (Settings, General).
