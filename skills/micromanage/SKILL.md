---
name: micromanage
description: Find out why this user's agent sessions stall, then change the user's own setup (permissions, hooks, CLAUDE.md, rules) where it is actually at fault. Reads the slow moments in real transcripts, audits the current instructions first, and proposes only edits that evidence supports. Use when the user says "micromanage", "speed up my agents", "why does the agent keep stopping", "orchestrate better", "make the agent not stop", or right after a /diagnosis run shows waits, polling or serial subagents.
---

# Micromanage

/diagnosis shows where a session's time went. This skill finds out why, in this user's own sessions, and whether their setup is the cause. It does not hand out a standard list of rules. A generic rule ("don't ask, default and proceed") is worth nothing when the setup already says it, and a rule that exists and still fails is a defect in that rule, not a reason to add another.

Order matters: numbers, then the specific slow moments, then the audit of what the setup already says, then the smallest change. Skip a step and the result is generic.

## 1. Measure, over enough sessions

One session is an anecdote. Take the project's last 10 to 20 sessions (or the last week), run the tool on each and sum:

```bash
python ../diagnosis/agent_timeline.py <session.jsonl> --json --no-detail
```

(Path relative to this skill's folder; in the repository `skills/diagnosis/agent_timeline.py`. Run it in one read-only subagent: it reads whole transcripts and prints a lot.)

Fields: `wall_s`, `phase_s` (seconds per phase), `human_waits` (`count`, `longest_s`, `top`: the five longest with a UTC `at`), `polling_top` (same shape), `subagents`, `critical_path` (`async_wait_s`, `all_done_s`, `woken_early_s`, `blockers`) and `parallelism` (`peak`, `average`, `dead_s`).

- Drop `idle (long gap)`: a session left open is not work. Weight by hours, not by session count.
- Sessions started by a scheduler or bot (inbound messages wake them) wait on a human by design. Report them separately and do not tune them.
- Say the aggregate numbers to the user before going further.

## 2. Find the specific moments

A percentage says there is a problem; it does not say which. For each signal that fired in step 3's table, take the `at` timestamps from `human_waits.top`, `polling_top` and the top `critical_path.blockers`, open that transcript at that time and read the 10 to 20 turns before the wait. Classify each wait with one cause:

| Cause | Meaning |
|---|---|
| avoidable question | the agent asked something with a safe default, or that its instructions already answer |
| permission prompt | a tool or command needed approval and the user had to click |
| gate by design | a legitimate stop: irreversible or outward action, credentials, spend, a human-only merge |
| report, not stop | the agent finished and handed over; this is normal, not waste |
| stopped early | it did the first step and waited for "go on" |
| foreground wait | a long command or job run in the foreground, or a sleep-and-check loop |
| serial subagents | independent subagents started one after another |

Count the causes over the top waits: "6 of the 10 longest waits were permission prompts, 4 for the same two commands" is a finding; "you wait on humans 50% of the time" is not. Do not copy private text into the report; name the cause, the count, the session id and the time.

## 3. Audit the current setup before proposing anything

Read what is already in force, in this order: the user's global `CLAUDE.md`, the project's `CLAUDE.md` / `AGENTS.md`, its `.claude/rules/`, `.claude/settings.json` and `settings.local.json` (permission allow and deny lists, hooks), and any skill or command the sessions in step 2 invoked. For each cause, answer:

1. Does an instruction already cover it? Quote the file and line.
2. If it does and the waits still happened, why? Pick one: the wording is vague, it sits in a long file where the agent loses it, another rule contradicts it, or it needs enforcement rather than advice (a permission entry or a hook).
3. Does a rule or hook cause the wait? A "confirm before X" rule, a hook that blocks, an approval gate that fires on a safe action. Relaxing it beats adding anything.
4. If nothing covers it, it is a candidate for a new rule.

Also note what is wrong with the setup itself: duplicated or conflicting rules, one instruction repeated in three files, long files whose rules the sessions never follow.

Prefer the mechanism that does not depend on the agent remembering, in this order:

1. A setting: a permission allow entry for the read-only commands that prompted, a background-task or notification setting, a hook.
2. Editing, merging or deleting an existing instruction so it is shorter and unambiguous.
3. Adding a new instruction, only where steps 1 and 2 do not apply and nothing in the setup covers the cause.

Signals worth checking when they fire (thresholds are starting points, the transcripts decide):

| Signal | Look for |
|---|---|
| `human wait` over 15% of active time, or one wait over 5 min | the cause counts from step 2 |
| `async wait` over 20% | what the lead did while waiting; a blocker holding over half of `async_wait_s` is the task to split or bound |
| `waiting/polling` over 5% | the command polled and whether a completion notice existed |
| `subagents` above 1 with `parallelism.average` under 1.5 | which of them did not depend on each other |
| `parallelism.dead_s` above 0 | the moment the lead waited with nothing running |
| `all_done_s` large | an idle host or hook, not an agent, held the lead |
| `context compaction` over 3% | noisy output kept in the main context |

## 4. Report: specific findings, ranked

At most five findings, ranked by estimated seconds saved. One row each:

| Signal and number | Evidence | What the setup says now | Change | Est. saving |
|---|---|---|---|---|
| e.g. human wait, 31% | 6 of the top 10 waits, sessions `a1b2`, `c3d4`, around 09:56 UTC | nothing; `settings.json` allows `git log` but not `git status` | add `Bash(git status:*)` to `permissions.allow` | up to 41 min over the sample |

Then say what you did not find: signals that did not fire, and rules that are working (quote them), so the user does not "fix" those. Savings are upper bounds taken from the top waits, not predictions. If the evidence is thin (few waits, mixed causes), say so and propose no change.

## 5. Apply only what the user agrees to

Show each change as a diff against the user's own files and apply only the ones they accept. Keep new text short and give each added line the number and date that justified it. Never edit another person's shared settings without being asked.

## 6. The "do not stop" check

Put this at the end of every turn, and in any instruction you add:

1. Is any job or subagent still running with nothing armed to wake me? If so, arm a notification or a scheduled check now, or say plainly that I am stopping and what the next actor must do.
2. Is there independent work I could start before waiting? Start it.
3. Is my question one with a safe default? Take the default and continue.
4. Did I finish what was asked, or did I stop at the first step? Continue until the goal is met, a real blocker appears or the user says stop.

## 7. Measure again

After a week, repeat steps 1 and 2 on new sessions and compare the same signals and the same cause counts. Keep a change if its number fell, revert it if it did not move, and report both sets of numbers without rounding the result up.
