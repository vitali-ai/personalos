# Restore: how to continue in a new chat or with another model

This file is the only thing a new session needs to read after `CLAUDE.md` to bring back every recurring process. Rule: **a recurring process exists only if it is written here.** Started a new process — in the same turn add a line to the registry and a steps file to `routines/`.

## What lives where

| What | Where | Survives a chat change |
|---|---|---|
| Knowledge about life, plans, journal | `vault/` | yes |
| Working rules | `CLAUDE.md` | yes |
| Process steps | `routines/*.md` | yes |
| Scripts | `tools/` | yes |
| Settings (names, chat ids, signature) | `~/.config/personalos/config.json`, `net.env` | yes, on this computer |
| Schedules (CronCreate) | only in the current chat | **no — create again** |
| Background waits and listeners (`telegram.py wait`, `listen`, `bot.py poll`) | only in the current chat | **no — start again** (`routines/telegram-listen.md`) |
| Keys and sessions (Telegram, Google, IMAP, bot) | `~/.config/personalos/` | yes, but only on this computer |
| Gmail, Calendar, Drive connectors | Claude app settings | turn on for the new chat |
| Claude Code auto-memory | Claude Code's own folder | yes, on this computer |

## Registry of recurring processes

<!-- Example times. Write your own here and the actual fire times into vault/now.md. -->

| Process | Schedule (cron) | Task text | Steps |
|---|---|---|---|
| Morning plan | `33 6 * * *` | "PersonalOS morning rhythm: follow the steps in routines/morning.md" | `routines/morning.md` |
| Evening summary | `33 18 * * *` | "PersonalOS evening rhythm: follow the steps in routines/evening.md" | `routines/evening.md` |
| Reply and inbox check (mail, Telegram, `vault/inbox.md`) | `37 7-19/2 * * *` | "PersonalOS reply check: follow the steps in routines/reply-check.md" | `routines/reply-check.md` |
| Telegram listener (owner's inbox group, trigger word in any chat, replies from people) | background process, not cron | — | `routines/telegram-listen.md` |
| Assistant's bot — wait for messages (optional) | background process, not cron | `python3 tools/telegram/bot.py poll` (in the background; when it fires — answer and start it again) | `vault/decisions/` (bot rules) |
| Network monitor (optional) | background process, not cron | `nohup tools/net/monitor.sh &` | `tools/net/monitor.sh` header |

The scheduler may shift firing by up to half an hour; the actual time and the creation date are in `vault/now.md`, section "Daily rhythm". Tasks expire after a few days — renewal is described in `routines/morning.md`.

Processes without their own schedule (inside the morning plan and the evening summary; their calendar is in `vault/now.md` and `vault/plan.md`): weekly reviews, birthday and holiday reminders (`vault/life/dates.md`), the daily summary of important mail and messages, the start-of-month tasks.

## Restore steps

1. Read `CLAUDE.md`, `vault/core.md`, `vault/now.md`, `vault/plan.md`, `vault/queue.md`, the last two files in `vault/journal/`.
2. Ask the owner whether this chat is now the main one. If yes — create the tasks from the registry (CronCreate), check the actual times, update the date in `vault/now.md`. The old chat, if still alive, must be closed, otherwise plans arrive twice.
3. Check the tools: `python3 tools/telegram/telegram.py status`; `python3 tools/google/work.py status`; `python3 tools/mail/imap_mail.py --account <name> folders`; mail search and calendar events through the connectors. What does not work — say in one line what the owner has to do (turn on a connector, sign in again).
4. Check "Waiting for a reply" and the nearest "Dates" in `vault/plan.md` — that is the "place where we stopped".
5. Write into the day's journal: chat changed, what was restored, what was not.

## If the computer changed or the disk is gone

You need a copy of the repository **including `vault/`** and new sign-ins (`telegram.py login`, `work.py setup/auth`, `imap_mail.py setup` — done by the owner), plus a copy of `config.json` and `net.env`. Without a copy of `vault/` outside this computer it cannot be restored: keep an encrypted backup.

## Another model

Everything above is ordinary files and commands; the model needs to read files, run commands and have a scheduler. If it has no CronCreate, use any scheduler with the same task texts.
