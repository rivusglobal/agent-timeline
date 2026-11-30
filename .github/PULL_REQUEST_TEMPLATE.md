## What and why

## Checklist
- [ ] `python -m unittest discover -s tests -v` passes
- [ ] Any new text on the page goes through `phase_report.redact` and is dropped by `--no-detail`, with a test for both
- [ ] If the numbers changed, the "How these numbers are computed" section in `template.html` changed with them
- [ ] No real session, transcript, path, name or secret in the diff, screenshots or sample data
- [ ] `CHANGELOG.md` updated
