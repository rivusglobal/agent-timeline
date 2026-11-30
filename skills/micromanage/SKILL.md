---
name: micromanage
description: Turn an agent-timeline measurement into standing orchestration rules so the agent stops stalling, stops asking avoidable questions and runs independent work in parallel. Use when the user says "micromanage", "speed up my agents", "why does the agent keep stopping", "orchestrate better", "make the agent not stop", or right after an agent-timeline run shows waits, polling or serial subagents.
---

# Micromanage

agent-timeline shows where a session's time went. This skill turns those numbers into a few rules the agent follows from then on, then measures again. The aim is an agent that keeps working: it does not stop to ask what it could decide, does not idle on a job it could watch, and does not run in series what could run in parallel. Speedups differ by workload; only the second measurement says what you got.

## 1. Measure

Run the timeline on the session to learn from (default: the newest session of this project) and read the numbers, not the page:

```bash
python ../agent-timeline/agent_timeline.py --json --no-detail
```

(The path is relative to this skill's folder; in the repository it is `skills/agent-timeline/agent_timeline.py`.)

`--session <id-prefix>` picks another session. The JSON has `wall_s`, `phase_s` (seconds per phase), `human_waits` (`count`, `longest_s`), `subagents`, `critical_path` (`async_wait_s`, `all_done_s`, `woken_early_s`, `blockers`) and `parallelism` (`peak`, `average`, `dead_s`). Tracked time is wall time minus `idle (long gap)`. Say these numbers to the user before changing anything.

## 2. Pick the rules the numbers justify

Add only a rule whose signal fired. A rule that is not backed by a number is noise.

| Signal | Rule to adopt |
|---|---|
| `human wait` over 15% of tracked time, or one wait over 5 min | **Default, then proceed.** Never end a turn with a question that has a safe default: state the default, act on it, list the assumption in the final report. Stop and ask only for an irreversible or outward-facing action, spend, credentials, or a choice that changes the goal. Put several questions in one message. |
| `async wait` over 20% of tracked time | **Never idle while something runs.** Before waiting on a job or subagent, start the next independent piece of work. Wait on a completion notice or one blocking call with a timeout, not on a loop. |
| `waiting/polling` over 5% of active time | **No sleep-and-poll loops.** Run the command in the background and take its completion notice; if no notice exists, one blocking call with a timeout. |
| `subagents` above 1 and `parallelism.average` under 1.5 | **Launch independent subagents in one message.** Group work by dependency; everything in a group starts together. Give each subagent a narrow brief and a stop condition. |
| the top blocker holds over half of `async_wait_s` | **Split or bound the longest task.** It sets the pace: cut it into independent parts or give it a smaller scope and a time limit. |
| `parallelism.dead_s` above 0 | **Keep something running.** Queue the next task before the current one ends; a lead waiting with no agent running is the cheapest time to win back. |
| `all_done_s` is large | An idle host or hook, not a subagent, held the lead. Check the machine, the hook or the notification path. |
| `context compaction` over 3% | Send noisy work (large searches, long logs) to a subagent and keep tool output short. |

## 3. The "do not stop" check

Put this at the end of every turn, and in the rules you adopt:

1. Is any job or subagent still running with nothing armed to wake me? If so, arm a notification or a scheduled check now, or say plainly that I am stopping and what the next actor must do.
2. Is there independent work I could start before waiting? Start it.
3. Is my question one with a safe default? Take the default and continue.
4. Did I finish what was asked, or did I stop at the first step? Continue until the goal is met, a real blocker appears or the user says stop.

## 4. Write the rules down

Propose a short "Orchestration rules" section for the project's `CLAUDE.md` or `AGENTS.md`: the rules that fired, each with the measured number and the date that justified it. Show the text and add it only when the user agrees; it is their instruction file. Keep it under about 15 lines.

## 5. Measure again

After a few sessions run step 1 on a new session and compare the same signals. Keep a rule if its number fell, drop it if it did not move, and report both sets of numbers to the user without rounding the result up.
