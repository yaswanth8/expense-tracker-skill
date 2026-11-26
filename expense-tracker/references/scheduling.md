# Scheduling a monthly summary

Offer this once, after the user's first monthly summary or when they ask for "a report every month". One recurring job is enough.

## The job prompt

Fill in the dashboard link (or say there is none):

```
Run my monthly expense summary: use the expense-tracker skill to summarize last
month from my Expenses dashboard (<dashboard URL>): total, change from the month
before, categories with budgets, biggest expenses and anything over budget.
Keep it short. Do not change or delete any expense.
```

## Pick a scheduler

Use the first one the session has. Look for the tools with ToolSearch before deciding one is missing.

| Environment | Tool | Notes |
|---|---|---|
| Claude Code on the web / cloud sessions | `create_trigger` (claude-code-remote) | Each run is a fresh session, so the prompt must carry the dashboard URL. |
| Claude Code CLI or desktop | `CronCreate`, or the app's scheduled tasks | Runs while the app or machine is on. |
| Claude.ai / Cowork with scheduled tasks | the scheduled-task tool or the Schedule button | Same prompt. |
| None | tell the user | "Ask me for 'my monthly expense summary' on the 1st." |

## When

The 1st of each month in the morning, user's local time, at a minute other than :00: cron `23 8 1 * *`. A weekly check-in, if they ask: `23 8 * * 1`. Tell them the schedule in their own time zone ("the 1st of each month at 8:23 AM"). If the time zone is unknown and the scheduler needs one, use UTC and say so.
