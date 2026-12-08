# Morning plan

Runs on schedule in the PersonalOS main chat. The time, the sources of work tasks and the schedule creation date are in `vault/now.md`, section "Daily rhythm".

## Steps

1. Read `vault/now.md`, `vault/plan.md`, `vault/queue.md` and the latest entry in `vault/journal/`. If today's journal file already has a "Plan for the day" section, do not make it again: show it and go to step 8.
2. Body state (optional): if a wearable integration is configured in `vault/now.md`, take its one-line summary for today. If it is not connected or fails, skip the step silently.
3. Work tasks that wait for a decision: the sources (state files of project chats) are listed in `vault/now.md`, section "Daily rhythm". Do not read big files whole — look for fresh entries by headings. Read **all** entries after the one already accounted for in the journal, not just the latest one: an item closed between two syncs must not reappear in the plan.
4. Today's events:
   - If the session has calendar tools, look at today's events. If a second Google account is connected (`python3 tools/google/work.py status` answers), add its events: `work.py events --days 1`.
   - Check the "Waiting for a reply" section in `vault/plan.md`: for each line, see whether the answer came (mail, messenger). Put an answer into the plan in one line, do what follows from it if it is zone 1 (a calendar event, a note in `vault/`), and remove the line from the section.
   - Summary of the last 24 hours of incoming mail and messages, if the owner allowed it in `vault/now.md` (section "Connections"): mail — search the inbox without promotions; second Google account — `python3 tools/google/work.py mail --hours 24`; Telegram — `python3 tools/telegram/telegram.py recent --hours 24` (chats never to open are in `skip_chats` of the config and in `vault/now.md`). Only what matters goes into the plan: what waits for the owner's answer or action, money, deadlines, security. Do not save raw dumps.
   - Process `vault/inbox.md` by `routines/inbox.md` (requests from other chats).
   - From the 1st to the 7th of the month, run the morning part of `routines/month-start.md`.
5. Make the plan:
   - no more than three main tasks; each is a concrete action of 30–90 minutes, not a topic;
   - on a red recovery day or after less than six hours of sleep (if known) — one main task and one easy one, and say why;
   - decisions come from the single queue `vault/queue.md`. Before the plan, refresh it: read new `Waiting for owner:` lines in the project state files listed in `vault/now.md` and your own open questions, remove what is closed, keep the numbers. The top three to five items go into the day's plan with their numbers, so the owner can answer "1 yes, 3 no";
   - if yesterday's task was not done — one line and a question: carry over or drop?
   - on Mondays — the "Deferred" section of `vault/queue.md`: one line per item (do, wait, drop); items whose return condition has come go first. Name your own overdue task yourself without waiting to be asked.
6. Write the plan into `vault/journal/YYYY-MM-DD.md`, section "Plan for the day", together with the body-state line. Fix anything outdated in `vault/plan.md`.
7. Answer in the chat: no longer than 120 words, no preamble or lectures; only the plan and, if needed, one question. Everything important goes in the message itself, without links to files.
8. Send a one-line notification to the phone: the three main tasks.
9. Check the schedule — see "Renewal".

## Renewal

Scheduled tasks live only in the current Claude session and expire after a few days (seven at the time of writing). So every morning call CronList:

- if the morning and evening tasks are missing — create both again;
- if five days or more have passed since the creation date written in `vault/now.md` — delete both, create them again and update the date.

Task texts: "PersonalOS morning rhythm: follow the steps in routines/morning.md" and "PersonalOS evening rhythm: follow the steps in routines/evening.md". If `vault/now.md` describes a third task — the reply check every two hours — look after it too: missing or five days old or more — recreate it with the same text (take it from CronList before deleting) and update the date. Times are in `vault/now.md`. After creating, check the actual fire time in the tool's answer; if it drifts from the wanted time by more than ten minutes, move the minute in the schedule.

## Limits

Send nothing to anyone, publish nothing, buy nothing. Do not change files outside the repository. Never write passwords, keys or card numbers into files.
