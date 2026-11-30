# Contributing

Small, focused changes are easiest to merge. Run `python -m unittest discover -s tests -v` before you open a PR; it must pass (Python 3.11 to 3.13, standard library only). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities as described in [SECURITY.md](SECURITY.md), not in a public issue.

## Add an agent

Write `read_<agent>(path) -> phase_report.Transcript` in `skills/agent-timeline/adapters.py`: assistant turns (`Message` with first and last timestamp and a `ToolUse` list), `result_ts[tool_call_id]`, and `UserEvent`s. Route tool names through `adapters.normalize`. Register the agent in `find_transcript`, `detect` and `read` in `agent_timeline.py`, and add a fixture test with known phase seconds, as `tests/test_subagents.py` does for a made-up session.

## Changing the numbers

`phase_report.py` owns the phase accounting, `subagents.py` the critical path, parallelism and token totals, and `template.html` has a "How these numbers are computed" section. Change them together.

## Privacy

Any new text shown on the page must go through `phase_report.redact` and be dropped by `--no-detail`. A test must show both. Message text (what the agent or the human wrote) is never stored; do not add it back.

## The sample session

`examples/sample-session.jsonl` and `docs/demo.html` are made up by `scripts/make_sample.py`. Never put a real session in this repo (no transcripts or pages). `docs/assets/real-session.png` is a screenshot of a real session that shows aggregate numbers only (no task titles, paths or message text), with the session id blanked out.

## Logo, banner and demo GIF

`assets/banner.png` (1280x640) is rendered from `scripts/banner.html` and is the one to upload as the repo's social preview. `assets/demo.gif`, `hero.png` and `hover.png` are captured from `docs/demo.html` by `scripts/make_assets.py`, so regenerate them if the page changes.
